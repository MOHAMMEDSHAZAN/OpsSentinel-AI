"""Phase 7 Enterprise APIs: FinOps, SLO/SLA, Notifications, AI Copilot, and Reporting."""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.api.deps import OrgContext, require_org_permission
from app.core.rbac import Permission
from app.core.ssrf import SSRFValidationError
from app.db.session import get_db
from app.enterprise.adapters import inspect_readonly_integrations
from app.enterprise.assistant_and_reports import (
    answer_grounded_question,
    build_executive_summary,
    export_summary_csv,
    export_summary_pdf_bytes,
)
from app.enterprise.finops import (
    evaluate_budgets,
    forecast_monthly_cost,
    generate_cost_optimization_recommendations,
    ingest_billing_csv,
)
from app.enterprise.notifications import create_notification_channel, emit_notification
from app.enterprise.slo import evaluate_sla, evaluate_slo
from app.models.enterprise import (
    AssistantConversation,
    AssistantMessage,
    BillingRecord,
    CloudBudget,
    CloudResource,
    NotificationChannel,
    NotificationEvent,
    ReportSchedule,
    ServiceLevelAgreement,
    ServiceLevelObjective,
)
from app.schemas.enterprise import (
    AssistantAskRequest,
    BillingCsvImportRequest,
    BillingRecordResponse,
    CloudBudgetCreateRequest,
    CloudResourceCreateRequest,
    CloudResourceResponse,
    NotificationChannelCreateRequest,
    NotificationEmitRequest,
    ReportScheduleCreateRequest,
    SlaCreateRequest,
    SloCreateRequest,
)

router = APIRouter(prefix="/organizations/{org_id}/enterprise", tags=["Enterprise FinOps, SLO, AI & Reports"])


@router.post("/finops/resources", response_model=CloudResourceResponse, status_code=status.HTTP_201_CREATED)
def create_cloud_resource(
    payload: CloudResourceCreateRequest,
    ctx: OrgContext = Depends(require_org_permission(Permission.SERVICES_WRITE)),
    db: Session = Depends(get_db),
):
    res = CloudResource(organization_id=ctx.organization.id, **payload.model_dump())
    db.add(res)
    db.commit()
    db.refresh(res)
    return res


@router.get("/finops/resources", response_model=list[CloudResourceResponse])
def list_cloud_resources(
    ctx: OrgContext = Depends(require_org_permission(Permission.SERVICES_READ)),
    db: Session = Depends(get_db),
):
    return (
        db.query(CloudResource)
        .filter(CloudResource.organization_id == ctx.organization.id)
        .order_by(CloudResource.created_at.desc())
        .all()
    )


@router.post(
    "/finops/billing/import-csv", response_model=list[BillingRecordResponse], status_code=status.HTTP_201_CREATED
)
def import_billing_csv(
    payload: BillingCsvImportRequest,
    ctx: OrgContext = Depends(require_org_permission(Permission.SERVICES_WRITE)),
    db: Session = Depends(get_db),
):
    try:
        return ingest_billing_csv(
            db,
            organization_id=ctx.organization.id,
            csv_content=payload.csv_content,
            cost_source=payload.cost_source,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("/finops/billing", response_model=list[BillingRecordResponse])
def list_billing_records(
    ctx: OrgContext = Depends(require_org_permission(Permission.SERVICES_READ)),
    db: Session = Depends(get_db),
):
    return (
        db.query(BillingRecord)
        .filter(BillingRecord.organization_id == ctx.organization.id)
        .order_by(BillingRecord.recorded_at.desc())
        .limit(200)
        .all()
    )


@router.get("/finops/recommendations")
def get_cost_recommendations(
    ctx: OrgContext = Depends(require_org_permission(Permission.SERVICES_READ)),
    db: Session = Depends(get_db),
):
    return generate_cost_optimization_recommendations(db, ctx.organization.id)


@router.get("/finops/forecast")
def get_cost_forecast(
    ctx: OrgContext = Depends(require_org_permission(Permission.SERVICES_READ)),
    db: Session = Depends(get_db),
):
    from app.core.cache import enterprise_cache

    return enterprise_cache.get_or_set(
        ctx.organization.id,
        "finops",
        "forecast",
        lambda: forecast_monthly_cost(db, ctx.organization.id),
        ttl_seconds=30,
    )


@router.post("/finops/budgets", status_code=status.HTTP_201_CREATED)
def create_budget(
    payload: CloudBudgetCreateRequest,
    ctx: OrgContext = Depends(require_org_permission(Permission.ORG_MANAGE)),
    db: Session = Depends(get_db),
):
    b = CloudBudget(
        organization_id=ctx.organization.id,
        name=payload.name.strip(),
        service_name=payload.service_name,
        monthly_limit_cents=payload.monthly_limit_cents,
    )
    db.add(b)
    db.commit()
    db.refresh(b)
    return b


@router.get("/finops/budgets")
def list_budget_status(
    ctx: OrgContext = Depends(require_org_permission(Permission.SERVICES_READ)),
    db: Session = Depends(get_db),
):
    return evaluate_budgets(db, ctx.organization.id)


@router.post("/slos", status_code=status.HTTP_201_CREATED)
def create_slo(
    payload: SloCreateRequest,
    ctx: OrgContext = Depends(require_org_permission(Permission.MONITORING_WRITE)),
    db: Session = Depends(get_db),
):
    from app.core.cache import enterprise_cache

    slo = ServiceLevelObjective(organization_id=ctx.organization.id, **payload.model_dump())
    db.add(slo)
    db.commit()
    db.refresh(slo)
    enterprise_cache.invalidate_org(ctx.organization.id, "slo")
    return evaluate_slo(db, slo)


@router.get("/slos")
def list_slos(
    ctx: OrgContext = Depends(require_org_permission(Permission.MONITORING_READ)),
    db: Session = Depends(get_db),
):
    from app.core.cache import enterprise_cache

    return enterprise_cache.get_or_set(
        ctx.organization.id,
        "slo",
        "list",
        lambda: [
            evaluate_slo(db, s)
            for s in db.query(ServiceLevelObjective)
            .filter(ServiceLevelObjective.organization_id == ctx.organization.id)
            .all()
        ],
        ttl_seconds=20,
    )


@router.post("/slas", status_code=status.HTTP_201_CREATED)
def create_sla(
    payload: SlaCreateRequest,
    ctx: OrgContext = Depends(require_org_permission(Permission.ORG_MANAGE)),
    db: Session = Depends(get_db),
):
    sla = ServiceLevelAgreement(organization_id=ctx.organization.id, **payload.model_dump())
    db.add(sla)
    db.commit()
    db.refresh(sla)
    return evaluate_sla(db, sla)


@router.get("/slas")
def list_slas(
    ctx: OrgContext = Depends(require_org_permission(Permission.MONITORING_READ)),
    db: Session = Depends(get_db),
):
    slas = db.query(ServiceLevelAgreement).filter(ServiceLevelAgreement.organization_id == ctx.organization.id).all()
    return [evaluate_sla(db, s) for s in slas]


@router.post("/notifications/channels", status_code=status.HTTP_201_CREATED)
def add_notification_channel(
    payload: NotificationChannelCreateRequest,
    ctx: OrgContext = Depends(require_org_permission(Permission.ORG_MANAGE)),
    db: Session = Depends(get_db),
):
    from app.core.config import get_settings

    if get_settings().is_public_demo and payload.channel_type.lower() == "webhook":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Outbound webhook channels are disabled in public demo mode.",
        )
    try:
        return create_notification_channel(
            db,
            organization_id=ctx.organization.id,
            name=payload.name,
            channel_type=payload.channel_type,
            destination=payload.destination,
        )
    except SSRFValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("/notifications/channels")
def list_notification_channels(
    ctx: OrgContext = Depends(require_org_permission(Permission.MONITORING_READ)),
    db: Session = Depends(get_db),
):
    return db.query(NotificationChannel).filter(NotificationChannel.organization_id == ctx.organization.id).all()


@router.post("/notifications/emit", status_code=status.HTTP_201_CREATED)
def emit_org_notification(
    payload: NotificationEmitRequest,
    ctx: OrgContext = Depends(require_org_permission(Permission.MONITORING_WRITE)),
    db: Session = Depends(get_db),
):
    return emit_notification(
        db,
        organization_id=ctx.organization.id,
        category=payload.category,
        severity=payload.severity,
        title=payload.title,
        message=payload.message,
    )


@router.get("/notifications")
def list_notifications(
    ctx: OrgContext = Depends(require_org_permission(Permission.MONITORING_READ)),
    db: Session = Depends(get_db),
):
    return (
        db.query(NotificationEvent)
        .filter(NotificationEvent.organization_id == ctx.organization.id)
        .order_by(NotificationEvent.last_seen_at.desc())
        .limit(100)
        .all()
    )


@router.post("/assistant/ask")
def ask_copilot(
    payload: AssistantAskRequest,
    ctx: OrgContext = Depends(require_org_permission(Permission.SERVICES_READ)),
    db: Session = Depends(get_db),
):
    try:
        conv, msg = answer_grounded_question(
            db,
            organization_id=ctx.organization.id,
            user_id=ctx.user.id,
            question=payload.question,
            conversation_id=payload.conversation_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    return {
        "conversation_id": conv.id,
        "message_id": msg.id,
        "provider": msg.provider,
        "answer": msg.content,
        "evidence": json.loads(msg.evidence_json),
    }


@router.get("/assistant/conversations")
def list_conversations(
    ctx: OrgContext = Depends(require_org_permission(Permission.SERVICES_READ)),
    db: Session = Depends(get_db),
):
    return (
        db.query(AssistantConversation)
        .filter(AssistantConversation.organization_id == ctx.organization.id)
        .order_by(AssistantConversation.created_at.desc())
        .limit(30)
        .all()
    )


@router.get("/assistant/conversations/{conversation_id}/messages")
def list_conversation_messages(
    conversation_id: str,
    ctx: OrgContext = Depends(require_org_permission(Permission.SERVICES_READ)),
    db: Session = Depends(get_db),
):
    return (
        db.query(AssistantMessage)
        .filter(
            AssistantMessage.conversation_id == conversation_id,
            AssistantMessage.organization_id == ctx.organization.id,
        )
        .order_by(AssistantMessage.created_at.asc())
        .all()
    )


@router.get("/reports/executive-summary")
def get_executive_summary(
    ctx: OrgContext = Depends(require_org_permission(Permission.SERVICES_READ)),
    db: Session = Depends(get_db),
):
    return build_executive_summary(db, ctx.organization.id)


@router.get("/reports/export.csv")
def export_executive_csv(
    ctx: OrgContext = Depends(require_org_permission(Permission.SERVICES_READ)),
    db: Session = Depends(get_db),
):
    summary = build_executive_summary(db, ctx.organization.id)
    csv_text = export_summary_csv(summary)
    return Response(
        content=csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="opssentinel-executive-report.csv"'},
    )


@router.get("/reports/export.pdf")
def export_executive_pdf(
    ctx: OrgContext = Depends(require_org_permission(Permission.SERVICES_READ)),
    db: Session = Depends(get_db),
):
    summary = build_executive_summary(db, ctx.organization.id)
    pdf_bytes = export_summary_pdf_bytes(f"OpsSentinel AI Executive Report ({ctx.organization.name})", summary)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="opssentinel-executive-report.pdf"'},
    )


@router.post("/reports/schedules", status_code=status.HTTP_201_CREATED)
def create_report_schedule(
    payload: ReportScheduleCreateRequest,
    ctx: OrgContext = Depends(require_org_permission(Permission.ORG_MANAGE)),
    db: Session = Depends(get_db),
):
    sched = ReportSchedule(
        organization_id=ctx.organization.id,
        report_type=payload.report_type,
        frequency=payload.frequency,
        timezone=payload.timezone,
        recipients_json=json.dumps(payload.recipients),
    )
    db.add(sched)
    db.commit()
    db.refresh(sched)
    return sched


@router.get("/reports/schedules")
def list_report_schedules(
    ctx: OrgContext = Depends(require_org_permission(Permission.SERVICES_READ)),
    db: Session = Depends(get_db),
):
    return db.query(ReportSchedule).filter(ReportSchedule.organization_id == ctx.organization.id).all()


@router.get("/integrations/status")
def list_readonly_integration_status(
    _: OrgContext = Depends(require_org_permission(Permission.SERVICES_READ)),
):
    """Report status of optional read-only external billing and Prometheus remote-read adapters."""
    return inspect_readonly_integrations()
