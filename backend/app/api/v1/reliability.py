"""Phase 3 AI Reliability API endpoints: ML, Anomalies, Alerts, Incidents, RCA, Knowledge Base, Analytics."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta

import numpy as np
import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import OrgContext, require_org_permission
from app.core.rbac import Permission
from app.db.session import get_db
from app.demo.simulator import fault_registry, simulate_demo_traffic
from app.incidents.correlation import (
    compute_incident_analytics,
    correlate_anomalies_into_alerts_and_incidents,
    validate_incident_transition,
)
from app.incidents.rca import generate_root_cause_report, search_similar_incidents
from app.ml.detector import compute_early_warnings, run_anomaly_detection
from app.ml.pipeline import serialize_feature_names, train_and_evaluate_models
from app.models.observability import MetricPoint
from app.models.reliability import (
    AlertRecord,
    AlertRule,
    AnomalyModelVersion,
    AnomalyRecord,
    Incident,
    IncidentComment,
    IncidentEvent,
    IncidentKnowledgeEntry,
    RootCauseReport,
)
from app.schemas.reliability import (
    AlertResponse,
    AlertRuleCreateRequest,
    AlertRuleResponse,
    AnomalyDetectRequest,
    AnomalyResponse,
    EarlyWarningResponse,
    IncidentCommentCreateRequest,
    IncidentCommentResponse,
    IncidentCreateRequest,
    IncidentEventResponse,
    IncidentResponse,
    IncidentUpdateRequest,
    KnowledgeEntryCreateRequest,
    KnowledgeEntryResponse,
    ModelTrainRequest,
    ModelVersionResponse,
    RootCauseReportResponse,
)

router = APIRouter(prefix="/organizations/{org_id}/reliability", tags=["AI Reliability & RCA"])


def _build_training_dataframe(
    db: Session,
    organization_id: str,
    metric_name: str,
    service_name: str | None,
) -> pd.DataFrame:
    """Build labeled training data from stored telemetry, or controlled demo baseline if insufficient."""
    q = db.query(MetricPoint).filter(
        MetricPoint.organization_id == organization_id,
        MetricPoint.metric_name == metric_name,
    )
    if service_name:
        q = q.filter(MetricPoint.service_name == service_name)
    rows = q.order_by(MetricPoint.recorded_at.asc()).all()

    if len(rows) >= 30:
        vals = np.array([r.value for r in rows], dtype=float)
        med = float(np.median(vals))
        mad = float(np.median(np.abs(vals - med))) + 1e-6
        labels = [1 if abs(r.value - med) / (1.4826 * mad) > 3.2 else 0 for r in rows]
        return pd.DataFrame(
            [
                {"recorded_at": r.recorded_at, "value": r.value, "label": lbl}
                for r, lbl in zip(rows, labels, strict=True)
            ]
        )

    # Controlled benchmark dataset (60 chronological points: normal baseline + injected fault window)
    rng = np.random.default_rng(42)
    base_time = datetime.now(UTC) - timedelta(minutes=60)
    records = []
    for i in range(60):
        is_fault = (22 <= i <= 26) or (46 <= i <= 52)
        val = float(rng.normal(420.0, 45.0)) if is_fault else float(rng.normal(32.0, 6.0))
        records.append(
            {
                "recorded_at": base_time + timedelta(minutes=i),
                "value": max(1.0, round(val, 2)),
                "label": 1 if is_fault else 0,
            }
        )
    return pd.DataFrame(records)


@router.post("/ml/train", response_model=list[ModelVersionResponse])
def train_ml_models(
    payload: ModelTrainRequest,
    ctx: OrgContext = Depends(require_org_permission(Permission.MONITORING_WRITE)),
    db: Session = Depends(get_db),
):
    """Train & evaluate anomaly detection baselines and ML models on chronological splits."""
    df = _build_training_dataframe(db, ctx.organization.id, payload.metric_name, payload.service_name)
    evals, artifacts = train_and_evaluate_models(
        df,
        organization_id=ctx.organization.id,
        version=payload.version,
        contamination=payload.contamination,
    )

    saved: list[AnomalyModelVersion] = []
    for ev in evals:
        row = AnomalyModelVersion(
            organization_id=ctx.organization.id,
            model_name=ev.model_name,
            version=payload.version,
            artifact_path=artifacts.get(ev.model_name),
            feature_names_json=serialize_feature_names(),
            training_samples=ev.training_samples,
            precision=ev.precision,
            recall=ev.recall,
            f1_score=ev.f1_score,
            pr_auc=ev.pr_auc,
            false_positive_rate=ev.false_positive_rate,
            detection_latency_ms=ev.detection_latency_ms,
            is_active=True,
        )
        db.add(row)
        saved.append(row)

    db.commit()
    for s in saved:
        db.refresh(s)
    return saved


@router.get("/ml/models", response_model=list[ModelVersionResponse])
def list_ml_models(
    ctx: OrgContext = Depends(require_org_permission(Permission.MONITORING_READ)),
    db: Session = Depends(get_db),
):
    """List trained model versions and evaluation metrics."""
    return (
        db.query(AnomalyModelVersion)
        .filter(AnomalyModelVersion.organization_id == ctx.organization.id)
        .order_by(AnomalyModelVersion.created_at.desc())
        .all()
    )


@router.post("/anomalies/detect")
def detect_anomalies(
    payload: AnomalyDetectRequest,
    ctx: OrgContext = Depends(require_org_permission(Permission.MONITORING_CHECK)),
    db: Session = Depends(get_db),
):
    """Run anomaly detection on organization telemetry and optionally correlate into incidents."""
    anomalies = run_anomaly_detection(
        db,
        ctx.organization.id,
        min_observations=payload.min_observations,
        cooldown_seconds=payload.cooldown_seconds,
        z_threshold=payload.z_threshold,
    )
    alerts = []
    incidents = []
    if payload.auto_correlate and anomalies:
        alerts, incidents = correlate_anomalies_into_alerts_and_incidents(db, ctx.organization.id, anomalies)

    return {
        "anomalies_detected": len(anomalies),
        "alerts_processed": len(alerts),
        "incidents_affected": len(incidents),
        "anomalies": [AnomalyResponse.model_validate(a) for a in anomalies],
        "incidents": [IncidentResponse.model_validate(i) for i in incidents],
    }


@router.get("/anomalies", response_model=list[AnomalyResponse])
def list_anomalies(
    service_name: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=100, ge=1, le=500),
    ctx: OrgContext = Depends(require_org_permission(Permission.MONITORING_READ)),
    db: Session = Depends(get_db),
):
    """List detected anomalies for the organization."""
    q = db.query(AnomalyRecord).filter(AnomalyRecord.organization_id == ctx.organization.id)
    if service_name:
        q = q.filter(AnomalyRecord.service_name == service_name.strip())
    if status_filter:
        q = q.filter(AnomalyRecord.status == status_filter.strip())
    return q.order_by(AnomalyRecord.detected_at.desc()).limit(limit).all()


@router.get("/early-warnings", response_model=list[EarlyWarningResponse])
def get_early_warnings(
    ctx: OrgContext = Depends(require_org_permission(Permission.MONITORING_READ)),
    db: Session = Depends(get_db),
):
    """Identify gradual metric trends representing potential developing failure risks."""
    warnings = compute_early_warnings(db, ctx.organization.id)
    return [EarlyWarningResponse(**w.__dict__) for w in warnings]


@router.post("/alert-rules", response_model=AlertRuleResponse, status_code=status.HTTP_201_CREATED)
def create_alert_rule(
    payload: AlertRuleCreateRequest,
    ctx: OrgContext = Depends(require_org_permission(Permission.MONITORING_WRITE)),
    db: Session = Depends(get_db),
):
    rule = AlertRule(
        organization_id=ctx.organization.id,
        name=payload.name.strip(),
        service_name=payload.service_name.strip(),
        metric_name=payload.metric_name.strip(),
        threshold=payload.threshold,
        comparison=payload.comparison,
        severity=payload.severity.value,
        cooldown_seconds=payload.cooldown_seconds,
    )
    db.add(rule)
    db.commit()
    db.refresh(rule)
    return rule


@router.get("/alert-rules", response_model=list[AlertRuleResponse])
def list_alert_rules(
    ctx: OrgContext = Depends(require_org_permission(Permission.MONITORING_READ)),
    db: Session = Depends(get_db),
):
    return (
        db.query(AlertRule)
        .filter(AlertRule.organization_id == ctx.organization.id)
        .order_by(AlertRule.created_at.desc())
        .all()
    )


@router.get("/alerts", response_model=list[AlertResponse])
def list_alerts(
    ctx: OrgContext = Depends(require_org_permission(Permission.INCIDENTS_READ)),
    db: Session = Depends(get_db),
):
    return (
        db.query(AlertRecord)
        .filter(AlertRecord.organization_id == ctx.organization.id)
        .order_by(AlertRecord.last_seen_at.desc())
        .limit(100)
        .all()
    )


@router.post("/alerts/{alert_id}/acknowledge", response_model=AlertResponse)
def acknowledge_alert(
    alert_id: str,
    ctx: OrgContext = Depends(require_org_permission(Permission.INCIDENTS_WRITE)),
    db: Session = Depends(get_db),
):
    alert = (
        db.query(AlertRecord)
        .filter(AlertRecord.id == alert_id, AlertRecord.organization_id == ctx.organization.id)
        .first()
    )
    if not alert:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found.")
    alert.status = "acknowledged"
    alert.acknowledged_at = datetime.now(UTC)
    db.commit()
    db.refresh(alert)
    return alert


@router.post("/incidents", response_model=IncidentResponse, status_code=status.HTTP_201_CREATED)
def create_incident(
    payload: IncidentCreateRequest,
    ctx: OrgContext = Depends(require_org_permission(Permission.INCIDENTS_WRITE)),
    db: Session = Depends(get_db),
):
    inc = Incident(
        organization_id=ctx.organization.id,
        title=payload.title.strip(),
        description=payload.description.strip(),
        severity=payload.severity.value,
        status="Detected",
        affected_services_json=json.dumps(payload.affected_services),
    )
    db.add(inc)
    db.flush()
    db.add(
        IncidentEvent(
            organization_id=ctx.organization.id,
            incident_id=inc.id,
            actor_user_id=ctx.user.id,
            event_type="incident.created",
            message=f"Incident created manually by {ctx.user.email}",
        )
    )
    db.commit()
    db.refresh(inc)
    return inc


@router.get("/incidents", response_model=list[IncidentResponse])
def list_incidents(
    status_filter: str | None = Query(default=None, alias="status"),
    severity: str | None = Query(default=None),
    ctx: OrgContext = Depends(require_org_permission(Permission.INCIDENTS_READ)),
    db: Session = Depends(get_db),
):
    q = db.query(Incident).filter(Incident.organization_id == ctx.organization.id)
    if status_filter:
        q = q.filter(Incident.status == status_filter)
    if severity:
        q = q.filter(Incident.severity == severity)
    return q.order_by(Incident.detected_at.desc()).limit(100).all()


@router.get("/incidents/{incident_id}", response_model=IncidentResponse)
def get_incident(
    incident_id: str,
    ctx: OrgContext = Depends(require_org_permission(Permission.INCIDENTS_READ)),
    db: Session = Depends(get_db),
):
    inc = db.query(Incident).filter(Incident.id == incident_id, Incident.organization_id == ctx.organization.id).first()
    if not inc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found.")
    return inc


@router.patch("/incidents/{incident_id}", response_model=IncidentResponse)
def update_incident(
    incident_id: str,
    payload: IncidentUpdateRequest,
    ctx: OrgContext = Depends(require_org_permission(Permission.INCIDENTS_WRITE)),
    db: Session = Depends(get_db),
):
    inc = db.query(Incident).filter(Incident.id == incident_id, Incident.organization_id == ctx.organization.id).first()
    if not inc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found.")

    now = datetime.now(UTC)
    if payload.status is not None:
        try:
            validate_incident_transition(inc.status, payload.status.value)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
        old_status = inc.status
        inc.status = payload.status.value
        if inc.status == "Acknowledged" and not inc.acknowledged_at:
            inc.acknowledged_at = now
        if inc.status in {"Resolved", "Closed"} and not inc.resolved_at:
            inc.resolved_at = now
        db.add(
            IncidentEvent(
                organization_id=ctx.organization.id,
                incident_id=inc.id,
                actor_user_id=ctx.user.id,
                event_type="incident.status_changed",
                message=f"Status changed: {old_status} -> {inc.status}",
            )
        )

    if payload.severity is not None:
        inc.severity = payload.severity.value
    if payload.assigned_to_user_id is not None:
        inc.assigned_to_user_id = payload.assigned_to_user_id
        db.add(
            IncidentEvent(
                organization_id=ctx.organization.id,
                incident_id=inc.id,
                actor_user_id=ctx.user.id,
                event_type="incident.assigned",
                message=f"Assigned to user {payload.assigned_to_user_id}",
            )
        )
    if payload.resolution_notes is not None:
        inc.resolution_notes = payload.resolution_notes

    db.commit()
    db.refresh(inc)
    return inc


@router.post(
    "/incidents/{incident_id}/comments", response_model=IncidentCommentResponse, status_code=status.HTTP_201_CREATED
)
def add_incident_comment(
    incident_id: str,
    payload: IncidentCommentCreateRequest,
    ctx: OrgContext = Depends(require_org_permission(Permission.INCIDENTS_WRITE)),
    db: Session = Depends(get_db),
):
    inc = db.query(Incident).filter(Incident.id == incident_id, Incident.organization_id == ctx.organization.id).first()
    if not inc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found.")
    comment = IncidentComment(
        organization_id=ctx.organization.id,
        incident_id=inc.id,
        author_user_id=ctx.user.id,
        body=payload.body.strip(),
    )
    db.add(comment)
    db.commit()
    db.refresh(comment)
    return comment


@router.get("/incidents/{incident_id}/timeline", response_model=list[IncidentEventResponse])
def get_incident_timeline(
    incident_id: str,
    ctx: OrgContext = Depends(require_org_permission(Permission.INCIDENTS_READ)),
    db: Session = Depends(get_db),
):
    return (
        db.query(IncidentEvent)
        .filter(IncidentEvent.incident_id == incident_id, IncidentEvent.organization_id == ctx.organization.id)
        .order_by(IncidentEvent.created_at.asc())
        .all()
    )


@router.post("/incidents/{incident_id}/rca", response_model=RootCauseReportResponse)
def run_incident_rca(
    incident_id: str,
    ctx: OrgContext = Depends(require_org_permission(Permission.INCIDENTS_WRITE)),
    db: Session = Depends(get_db),
):
    """Run Hybrid Root Cause Analysis for an incident."""
    inc = db.query(Incident).filter(Incident.id == incident_id, Incident.organization_id == ctx.organization.id).first()
    if not inc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found.")
    return generate_root_cause_report(db, ctx.organization.id, inc)


@router.get("/incidents/{incident_id}/rca", response_model=list[RootCauseReportResponse])
def list_incident_rca(
    incident_id: str,
    ctx: OrgContext = Depends(require_org_permission(Permission.INCIDENTS_READ)),
    db: Session = Depends(get_db),
):
    return (
        db.query(RootCauseReport)
        .filter(RootCauseReport.incident_id == incident_id, RootCauseReport.organization_id == ctx.organization.id)
        .order_by(RootCauseReport.generated_at.desc())
        .all()
    )


@router.post("/knowledge-base", response_model=KnowledgeEntryResponse, status_code=status.HTTP_201_CREATED)
def add_knowledge_entry(
    payload: KnowledgeEntryCreateRequest,
    ctx: OrgContext = Depends(require_org_permission(Permission.INCIDENTS_WRITE)),
    db: Session = Depends(get_db),
):
    entry = IncidentKnowledgeEntry(
        organization_id=ctx.organization.id,
        source_incident_id=payload.source_incident_id,
        title=payload.title.strip(),
        service_name=payload.service_name.strip(),
        error_pattern=payload.error_pattern.strip(),
        confirmed_root_cause=payload.confirmed_root_cause.strip(),
        resolution_procedure=payload.resolution_procedure.strip(),
        recovery_outcome=payload.recovery_outcome.strip(),
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry


@router.get("/knowledge-base", response_model=list[KnowledgeEntryResponse])
def list_knowledge_entries(
    ctx: OrgContext = Depends(require_org_permission(Permission.INCIDENTS_READ)),
    db: Session = Depends(get_db),
):
    return (
        db.query(IncidentKnowledgeEntry)
        .filter(IncidentKnowledgeEntry.organization_id == ctx.organization.id)
        .order_by(IncidentKnowledgeEntry.created_at.desc())
        .all()
    )


@router.get("/knowledge-base/search")
def search_knowledge_base(
    q: str = Query(min_length=2),
    ctx: OrgContext = Depends(require_org_permission(Permission.INCIDENTS_READ)),
    db: Session = Depends(get_db),
):
    """Search historical incidents using TF-IDF + cosine similarity."""
    return search_similar_incidents(db, ctx.organization.id, q, top_k=5)


@router.get("/analytics")
def get_reliability_analytics(
    days: int = Query(default=30, ge=1, le=365),
    ctx: OrgContext = Depends(require_org_permission(Permission.INCIDENTS_READ)),
    db: Session = Depends(get_db),
):
    """Return real MTTD, MTTA, MTTR, severity distribution, and alert deduplication rate."""
    return compute_incident_analytics(db, ctx.organization.id, days=days)


@router.post("/experiments/run")
def run_controlled_experiment_suite(
    ctx: OrgContext = Depends(require_org_permission(Permission.MONITORING_CHECK)),
    db: Session = Depends(get_db),
):
    """Run controlled fault scenarios on local demo services and measure RCA Top-1/Top-3 accuracy."""
    scenarios = [
        ("mock-payment-service", "unavailable"),
        ("order-service", "db_failure"),
        ("user-service", "latency"),
        ("product-service", "http_error"),
    ]
    results = []
    top1_hits = 0
    top3_hits = 0

    for idx, (target_svc, ftype) in enumerate(scenarios, start=1):
        fault_registry.clear_all()
        # Baseline normal traffic
        simulate_demo_traffic(db, ctx.organization.id, requests_count=5)
        onset = datetime.now(UTC)
        fault_registry.set_fault(target_svc, ftype, latency_ms=700.0, error_rate=1.0, ttl_seconds=60)
        simulate_demo_traffic(db, ctx.organization.id, requests_count=4)
        fault_registry.clear_all()

        anomalies = run_anomaly_detection(
            db, ctx.organization.id, min_observations=3, cooldown_seconds=0, z_threshold=2.0
        )
        _, incidents = correlate_anomalies_into_alerts_and_incidents(
            db, ctx.organization.id, anomalies, correlation_window_minutes=1, fault_onset_at=onset
        )
        inc = incidents[0] if incidents else None
        top_candidates: list[str] = []
        if inc:
            report = generate_root_cause_report(db, ctx.organization.id, inc)
            cands = json.loads(report.candidates_json)
            top_candidates = [c["service_name"] for c in cands[:3]]
            if top_candidates and top_candidates[0] == target_svc:
                top1_hits += 1
            if target_svc in top_candidates:
                top3_hits += 1

        results.append(
            {
                "scenario": idx,
                "ground_truth_service": target_svc,
                "fault_type": ftype,
                "top_candidates": top_candidates,
                "top1_match": bool(top_candidates and top_candidates[0] == target_svc),
            }
        )

    total = len(scenarios)
    return {
        "scenarios_run": total,
        "top1_accuracy": round(top1_hits / total, 4),
        "top3_accuracy": round(top3_hits / total, 4),
        "details": results,
    }
