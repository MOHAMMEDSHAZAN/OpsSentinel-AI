"""Phase 6 Safe Remediation, Runbooks, Dry-Run, Approvals, Verification, and Safety Controls API."""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import OrgContext, require_org_permission
from app.core.rbac import Permission
from app.db.session import get_db
from app.models.reliability import Incident
from app.models.remediation import (
    CircuitBreakerState,
    EmergencyStopState,
    RecoveryRunbook,
    RemediationRequest,
    RunbookVersion,
)
from app.remediation.action_registry import ACTION_REGISTRY
from app.remediation.engine import (
    compute_recovery_analytics,
    decide_remediation_approval,
    execute_approved_remediation,
    generate_dry_run_plan,
    get_or_create_policy,
    recommend_runbooks_for_incident,
)
from app.schemas.remediation import (
    EmergencyStopRequest,
    RecoveryPolicyUpdateRequest,
    RemediationDecisionRequest,
    RemediationRequestCreate,
    RemediationRequestResponse,
    RunbookCreateRequest,
    RunbookResponse,
    RunbookVersionCreateRequest,
    RunbookVersionResponse,
)
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/organizations/{org_id}/remediation", tags=["Safe Remediation & Runbooks"])


@router.get("/actions")
def list_approved_actions(_: OrgContext = Depends(require_org_permission(Permission.SERVICES_READ))):
    """List the allowlisted, typed remediation actions."""
    return [a.__dict__ for a in ACTION_REGISTRY.values()]


@router.post("/runbooks", response_model=RunbookResponse, status_code=status.HTTP_201_CREATED)
def create_runbook(
    payload: RunbookCreateRequest,
    ctx: OrgContext = Depends(require_org_permission(Permission.SERVICES_WRITE)),
    db: Session = Depends(get_db),
):
    if payload.action_id not in ACTION_REGISTRY:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Action '{payload.action_id}' is not in the approved remediation allowlist.",
        )
    rb = RecoveryRunbook(
        organization_id=ctx.organization.id,
        name=payload.name.strip(),
        description=payload.description.strip(),
        incident_category=payload.incident_category.strip(),
        supported_service_type=payload.supported_service_type.strip(),
        action_id=payload.action_id,
        risk_level=payload.risk_level,
        created_by_user_id=ctx.user.id,
    )
    db.add(rb)
    db.flush()

    ver = RunbookVersion(
        organization_id=ctx.organization.id,
        runbook_id=rb.id,
        version_number=1,
        expected_outcome=payload.expected_outcome.strip(),
        verification_procedure=payload.verification_procedure.strip(),
        timeout_seconds=payload.timeout_seconds,
        approval_status="draft",
        is_immutable=False,
        author_user_id=ctx.user.id,
    )
    db.add(ver)
    db.commit()
    db.refresh(rb)
    return rb


@router.get("/runbooks", response_model=list[RunbookResponse])
def list_runbooks(
    ctx: OrgContext = Depends(require_org_permission(Permission.SERVICES_READ)),
    db: Session = Depends(get_db),
):
    return (
        db.query(RecoveryRunbook)
        .filter(RecoveryRunbook.organization_id == ctx.organization.id)
        .order_by(RecoveryRunbook.created_at.desc())
        .all()
    )


@router.get("/runbooks/{runbook_id}/versions", response_model=list[RunbookVersionResponse])
def list_runbook_versions(
    runbook_id: str,
    ctx: OrgContext = Depends(require_org_permission(Permission.SERVICES_READ)),
    db: Session = Depends(get_db),
):
    return (
        db.query(RunbookVersion)
        .filter(RunbookVersion.runbook_id == runbook_id, RunbookVersion.organization_id == ctx.organization.id)
        .order_by(RunbookVersion.version_number.desc())
        .all()
    )


@router.post(
    "/runbooks/{runbook_id}/versions", response_model=RunbookVersionResponse, status_code=status.HTTP_201_CREATED
)
def create_runbook_version(
    runbook_id: str,
    payload: RunbookVersionCreateRequest,
    ctx: OrgContext = Depends(require_org_permission(Permission.SERVICES_WRITE)),
    db: Session = Depends(get_db),
):
    rb = (
        db.query(RecoveryRunbook)
        .filter(RecoveryRunbook.id == runbook_id, RecoveryRunbook.organization_id == ctx.organization.id)
        .first()
    )
    if not rb:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Runbook not found.")
    latest = (
        db.query(RunbookVersion)
        .filter(RunbookVersion.runbook_id == rb.id)
        .order_by(RunbookVersion.version_number.desc())
        .first()
    )
    next_num = (latest.version_number + 1) if latest else 1
    ver = RunbookVersion(
        organization_id=ctx.organization.id,
        runbook_id=rb.id,
        version_number=next_num,
        expected_outcome=payload.expected_outcome.strip(),
        verification_procedure=payload.verification_procedure.strip(),
        timeout_seconds=payload.timeout_seconds,
        approval_status="draft",
        is_immutable=False,
        author_user_id=ctx.user.id,
    )
    db.add(ver)
    db.commit()
    db.refresh(ver)
    return ver


@router.post("/runbooks/versions/{version_id}/approve", response_model=RunbookVersionResponse)
def approve_runbook_version(
    version_id: str,
    ctx: OrgContext = Depends(require_org_permission(Permission.REMEDIATION_APPROVE)),
    db: Session = Depends(get_db),
):
    ver = (
        db.query(RunbookVersion)
        .filter(RunbookVersion.id == version_id, RunbookVersion.organization_id == ctx.organization.id)
        .first()
    )
    if not ver:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Runbook version not found.")
    if ver.is_immutable:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Approved runbook version is immutable.")
    ver.approval_status = "approved"
    ver.is_immutable = True
    ver.approved_by_user_id = ctx.user.id
    db.commit()
    db.refresh(ver)
    return ver


@router.get("/incidents/{incident_id}/recommendations")
def get_incident_recommendations(
    incident_id: str,
    ctx: OrgContext = Depends(require_org_permission(Permission.INCIDENTS_READ)),
    db: Session = Depends(get_db),
):
    inc = db.query(Incident).filter(Incident.id == incident_id, Incident.organization_id == ctx.organization.id).first()
    if not inc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found.")
    return recommend_runbooks_for_incident(db, inc)


@router.post("/requests", response_model=RemediationRequestResponse, status_code=status.HTTP_201_CREATED)
def create_remediation_request(
    payload: RemediationRequestCreate,
    ctx: OrgContext = Depends(require_org_permission(Permission.INCIDENTS_WRITE)),
    db: Session = Depends(get_db),
):
    from app.core.config import get_settings

    if get_settings().is_public_demo and (
        payload.mode not in {"simulation", "local_demo"} or payload.target_environment != "demo"
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Public demo mode only permits simulation or local_demo remediation on demo targets.",
        )
    rb = (
        db.query(RecoveryRunbook)
        .filter(RecoveryRunbook.id == payload.runbook_id, RecoveryRunbook.organization_id == ctx.organization.id)
        .first()
    )
    ver = (
        db.query(RunbookVersion)
        .filter(RunbookVersion.id == payload.runbook_version_id, RunbookVersion.organization_id == ctx.organization.id)
        .first()
    )
    if not rb or not ver:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Runbook or version not found.")

    req = RemediationRequest(
        organization_id=ctx.organization.id,
        incident_id=payload.incident_id,
        runbook_id=rb.id,
        runbook_version_id=ver.id,
        action_id=rb.action_id,
        target_service=payload.target_service.strip(),
        target_environment=payload.target_environment,
        parameters_json=payload.parameters_json,
        mode=payload.mode,
        status="Draft",
        requested_by_user_id=ctx.user.id,
    )
    db.add(req)
    db.commit()
    db.refresh(req)
    return req


@router.get("/requests", response_model=list[RemediationRequestResponse])
def list_remediation_requests(
    ctx: OrgContext = Depends(require_org_permission(Permission.INCIDENTS_READ)),
    db: Session = Depends(get_db),
):
    return (
        db.query(RemediationRequest)
        .filter(RemediationRequest.organization_id == ctx.organization.id)
        .order_by(RemediationRequest.created_at.desc())
        .limit(100)
        .all()
    )


@router.post("/requests/{request_id}/dry-run", response_model=RemediationRequestResponse)
def run_dry_run(
    request_id: str,
    ctx: OrgContext = Depends(require_org_permission(Permission.INCIDENTS_WRITE)),
    db: Session = Depends(get_db),
):
    req = (
        db.query(RemediationRequest)
        .filter(RemediationRequest.id == request_id, RemediationRequest.organization_id == ctx.organization.id)
        .first()
    )
    if not req:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Remediation request not found.")
    from app.core.config import get_settings

    if get_settings().is_public_demo and (
        req.mode not in {"simulation", "local_demo"} or req.target_environment != "demo"
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Public demo mode only permits simulation or local_demo remediation on demo targets.",
        )
    try:
        return generate_dry_run_plan(db, req)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/requests/{request_id}/approve", response_model=RemediationRequestResponse)
def approve_remediation_request(
    request_id: str,
    payload: RemediationDecisionRequest,
    ctx: OrgContext = Depends(require_org_permission(Permission.REMEDIATION_APPROVE)),
    db: Session = Depends(get_db),
):
    req = (
        db.query(RemediationRequest)
        .filter(RemediationRequest.id == request_id, RemediationRequest.organization_id == ctx.organization.id)
        .first()
    )
    if not req:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Remediation request not found.")
    from app.core.config import get_settings

    if get_settings().is_public_demo and (
        req.mode not in {"simulation", "local_demo"} or req.target_environment != "demo"
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Public demo mode only permits simulation or local_demo remediation on demo targets.",
        )
    try:
        updated = decide_remediation_approval(
            db,
            req=req,
            reviewer_user_id=ctx.user.id,
            decision=payload.decision,
            comment=payload.comment,
            expires_minutes=payload.expires_minutes,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    record_audit_log(
        db,
        action=f"remediation.{payload.decision}",
        resource_type="remediation_request",
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        resource_id=req.id,
        details=f"{req.action_id} on {req.target_service} ({payload.decision})",
    )
    return updated


@router.post("/requests/{request_id}/execute", response_model=RemediationRequestResponse)
def execute_remediation_request(
    request_id: str,
    ctx: OrgContext = Depends(require_org_permission(Permission.REMEDIATION_APPROVE)),
    db: Session = Depends(get_db),
):
    req = (
        db.query(RemediationRequest)
        .filter(RemediationRequest.id == request_id, RemediationRequest.organization_id == ctx.organization.id)
        .first()
    )
    if not req:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Remediation request not found.")
    from app.core.config import get_settings

    if get_settings().is_public_demo and (
        req.mode not in {"simulation", "local_demo"} or req.target_environment != "demo"
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Public demo mode only permits simulation or local_demo remediation on demo targets.",
        )
    try:
        updated = execute_approved_remediation(db, req=req, actor_user_id=ctx.user.id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    record_audit_log(
        db,
        action="remediation.executed",
        resource_type="remediation_request",
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        resource_id=req.id,
        details=f"{req.action_id} on {req.target_service} -> {updated.status}",
    )
    return updated


@router.post("/requests/{request_id}/compensate", response_model=RemediationRequestResponse)
def compensate_remediation(
    request_id: str,
    ctx: OrgContext = Depends(require_org_permission(Permission.REMEDIATION_APPROVE)),
    db: Session = Depends(get_db),
):
    req = (
        db.query(RemediationRequest)
        .filter(RemediationRequest.id == request_id, RemediationRequest.organization_id == ctx.organization.id)
        .first()
    )
    if not req:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Remediation request not found.")
    action_def = ACTION_REGISTRY.get(req.action_id)
    if not action_def or not action_def.reversible:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Action is not safely reversible; manual investigation required.",
        )
    req.compensation_status = "Compensated (Local Demo)"
    db.commit()
    db.refresh(req)
    return req


@router.get("/policy")
def get_recovery_policy(
    ctx: OrgContext = Depends(require_org_permission(Permission.SERVICES_READ)),
    db: Session = Depends(get_db),
):
    return get_or_create_policy(db, ctx.organization.id)


@router.put("/policy")
def update_recovery_policy(
    payload: RecoveryPolicyUpdateRequest,
    ctx: OrgContext = Depends(require_org_permission(Permission.ORG_MANAGE)),
    db: Session = Depends(get_db),
):
    policy = get_or_create_policy(db, ctx.organization.id)
    policy.allowed_environments_json = json.dumps([e for e in payload.allowed_environments if e != "production"])
    policy.max_risk_level = payload.max_risk_level
    policy.require_separation_of_duties = payload.require_separation_of_duties
    policy.max_attempts_per_target = payload.max_attempts_per_target
    policy.cooldown_seconds = payload.cooldown_seconds
    db.commit()
    db.refresh(policy)
    return policy


@router.post("/emergency-stop")
def toggle_emergency_stop(
    payload: EmergencyStopRequest,
    ctx: OrgContext = Depends(require_org_permission(Permission.REMEDIATION_APPROVE)),
    db: Session = Depends(get_db),
):
    row = db.query(EmergencyStopState).filter(EmergencyStopState.organization_id == ctx.organization.id).first()
    if not row:
        row = EmergencyStopState(organization_id=ctx.organization.id)
        db.add(row)
    row.is_active = payload.is_active
    row.reason = payload.reason.strip()
    row.activated_by_user_id = ctx.user.id
    db.commit()
    db.refresh(row)
    record_audit_log(
        db,
        action="remediation.emergency_stop",
        resource_type="emergency_stop",
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        details=f"Emergency stop set to {row.is_active}: {row.reason}",
    )
    return row


@router.get("/safety-status")
def get_safety_status(
    ctx: OrgContext = Depends(require_org_permission(Permission.SERVICES_READ)),
    db: Session = Depends(get_db),
):
    estop = db.query(EmergencyStopState).filter(EmergencyStopState.organization_id == ctx.organization.id).first()
    breakers = db.query(CircuitBreakerState).filter(CircuitBreakerState.organization_id == ctx.organization.id).all()
    return {
        "emergency_stop_active": bool(estop and estop.is_active),
        "emergency_stop_reason": estop.reason if estop else "",
        "circuit_breakers": [
            {
                "target_service": b.target_service,
                "consecutive_failures": b.consecutive_failures,
                "is_open": b.is_open,
            }
            for b in breakers
        ],
    }


@router.get("/analytics")
def get_recovery_analytics(
    ctx: OrgContext = Depends(require_org_permission(Permission.INCIDENTS_READ)),
    db: Session = Depends(get_db),
):
    return compute_recovery_analytics(db, ctx.organization.id)
