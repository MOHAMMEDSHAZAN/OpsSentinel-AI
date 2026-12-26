"""Unified operational incident timeline aggregating multi-source UTC events."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.core.redaction import redact_sensitive_text
from app.models.deployment import Deployment
from app.models.devsecops import SecurityFinding
from app.models.integration import DeploymentAnomalyCorrelation
from app.models.observability import LogEntry, TraceSpan
from app.models.reliability import AnomalyRecord, Incident, IncidentEvent
from app.models.remediation import RemediationRequest


def _utc_iso(dt: datetime) -> str:
    d = dt if dt.tzinfo else dt.replace(tzinfo=UTC)
    return d.astimezone(UTC).isoformat()


def build_unified_timeline(
    db: Session,
    organization_id: str,
    *,
    incident_id: str | None = None,
    service_name: str | None = None,
    severity: str | None = None,
    source: str | None = None,
    search: str | None = None,
    hours: int = 24,
    limit: int = 120,
) -> list[dict]:
    """Build a deduplicated, UTC-normalized operational timeline."""
    since = datetime.now(UTC) - timedelta(hours=hours)
    target_service = service_name
    if incident_id:
        inc = db.query(Incident).filter(Incident.id == incident_id, Incident.organization_id == organization_id).first()
        if inc and not target_service:
            affected = json.loads(inc.affected_services_json or "[]")
            if affected:
                target_service = affected[0]

    events: list[dict] = []
    seen_keys: set[str] = set()

    def _add(
        *,
        event_id: str,
        timestamp: datetime,
        ev_source: str,
        ev_severity: str,
        ev_service: str,
        title: str,
        detail: str,
        fact_type: str,
        confidence: float,
        evidence_link: str,
    ) -> None:
        dedup_key = f"{ev_source}:{ev_service}:{title}:{_utc_iso(timestamp)[:16]}"
        if dedup_key in seen_keys:
            return
        seen_keys.add(dedup_key)
        if service_name and ev_service != service_name:
            return
        if severity and ev_severity.lower() != severity.lower():
            return
        if source and ev_source.lower() != source.lower():
            return
        if search:
            q = search.lower()
            if q not in title.lower() and q not in detail.lower() and q not in ev_service.lower():
                return
        events.append(
            {
                "id": event_id,
                "timestamp_utc": _utc_iso(timestamp),
                "source": ev_source,
                "severity": ev_severity,
                "service_name": ev_service,
                "title": title,
                "detail": redact_sensitive_text(detail),
                "fact_type": fact_type,
                "correlation_confidence": round(confidence, 3),
                "evidence_link": evidence_link,
            }
        )

    # 1. Metric anomalies (observed facts)
    anom_q = db.query(AnomalyRecord).filter(
        AnomalyRecord.organization_id == organization_id, AnomalyRecord.detected_at >= since
    )
    if target_service:
        anom_q = anom_q.filter(AnomalyRecord.service_name == target_service)
    for a in anom_q.limit(40).all():
        _add(
            event_id=f"anom-{a.id}",
            timestamp=a.detected_at,
            ev_source="anomaly_detector",
            ev_severity=a.severity,
            ev_service=a.service_name,
            title=f"Anomaly on {a.metric_name} ({a.model_version})",
            detail=(
                f"Observed {a.observed_value:.2f} vs baseline {a.expected_baseline:.2f} "
                f"(score {a.anomaly_score:.2f})"
            ),
            fact_type="observed_fact",
            confidence=min(0.99, float(a.anomaly_score)),
            evidence_link=f"/anomalies?service={a.service_name}",
        )

    # 2. High-severity logs (observed facts)
    log_q = db.query(LogEntry).filter(
        LogEntry.organization_id == organization_id,
        LogEntry.created_at >= since,
        LogEntry.level.in_(["ERROR", "CRITICAL"]),
    )
    if target_service:
        log_q = log_q.filter(LogEntry.service_name == target_service)
    for log_row in log_q.limit(40).all():
        _add(
            event_id=f"log-{log_row.id}",
            timestamp=log_row.created_at,
            ev_source="centralized_logs",
            ev_severity=log_row.level.lower(),
            ev_service=log_row.service_name,
            title=f"{log_row.level} log event",
            detail=log_row.message[:240],
            fact_type="observed_fact",
            confidence=1.0,
            evidence_link=f"/logs?service={log_row.service_name}",
        )

    # 3. Failing / slow trace spans (observed facts)
    span_q = db.query(TraceSpan).filter(
        TraceSpan.organization_id == organization_id, TraceSpan.started_at >= since
    )
    if target_service:
        span_q = span_q.filter(TraceSpan.service_name == target_service)
    for sp in span_q.limit(80).all():
        if sp.status_code >= 500 or sp.duration_ms >= 500.0:
            _add(
                event_id=f"span-{sp.id}",
                timestamp=sp.started_at,
                ev_source="distributed_traces",
                ev_severity="critical" if sp.status_code >= 500 else "medium",
                ev_service=sp.service_name,
                title=f"Trace span {sp.operation_name} (HTTP {sp.status_code})",
                detail=f"Duration {sp.duration_ms:.1f}ms, trace_id={sp.trace_id}",
                fact_type="observed_fact",
                confidence=1.0,
                evidence_link=f"/traces?trace_id={sp.trace_id}",
            )

    # 4. GitHub deployments & correlations
    for dep in (
        db.query(Deployment)
        .filter(Deployment.organization_id == organization_id, Deployment.created_at >= since)
        .limit(20)
        .all()
    ):
        _add(
            event_id=f"dep-{dep.id}",
            timestamp=dep.deployed_at or dep.created_at,
            ev_source="github_deployment",
            ev_severity="info",
            ev_service=dep.service_name or target_service or "platform",
            title=f"Deployment {dep.commit_sha[:8]} ({dep.environment})",
            detail=f"Branch {dep.branch}, status={dep.status}, release={dep.release_version}",
            fact_type="observed_fact",
            confidence=1.0,
            evidence_link="/deployments",
        )

    for corr in (
        db.query(DeploymentAnomalyCorrelation)
        .filter(
            DeploymentAnomalyCorrelation.organization_id == organization_id,
            DeploymentAnomalyCorrelation.created_at >= since,
        )
        .limit(20)
        .all()
    ):
        _add(
            event_id=f"corr-{corr.id}",
            timestamp=corr.created_at,
            ev_source="deployment_correlation",
            ev_severity="high",
            ev_service=corr.service_name,
            title="Post-deployment temporal correlation",
            detail=corr.evidence_summary,
            fact_type="inferred_relationship",
            confidence=corr.correlation_score,
            evidence_link="/deployments",
        )

    # 5. Security findings & remediation actions
    for sec in (
        db.query(SecurityFinding)
        .filter(SecurityFinding.organization_id == organization_id, SecurityFinding.first_seen_at >= since)
        .limit(20)
        .all()
    ):
        _add(
            event_id=f"sec-{sec.id}",
            timestamp=sec.first_seen_at,
            ev_source="devsecops",
            ev_severity=sec.severity,
            ev_service=target_service or "repository",
            title=f"Security finding: {sec.title}",
            detail=f"Category={sec.category}, status={sec.status}",
            fact_type="observed_fact",
            confidence=1.0,
            evidence_link="/security",
        )

    for rem in (
        db.query(RemediationRequest)
        .filter(RemediationRequest.organization_id == organization_id, RemediationRequest.created_at >= since)
        .limit(20)
        .all()
    ):
        _add(
            event_id=f"rem-{rem.id}",
            timestamp=rem.created_at,
            ev_source="remediation",
            ev_severity="info",
            ev_service=rem.target_service,
            title=f"Remediation {rem.action_id} ({rem.status})",
            detail=f"Mode={rem.mode}, env={rem.target_environment}",
            fact_type="recommended_action" if rem.status in {"Draft", "Dry Run Completed"} else "observed_fact",
            confidence=1.0,
            evidence_link="/remediation",
        )

    if incident_id:
        for ev in (
            db.query(IncidentEvent)
            .filter(IncidentEvent.incident_id == incident_id, IncidentEvent.organization_id == organization_id)
            .limit(30)
            .all()
        ):
            _add(
                event_id=f"inc-{ev.id}",
                timestamp=ev.created_at,
                ev_source="incident_lifecycle",
                ev_severity="info",
                ev_service=target_service or "incident",
                title=f"Incident {ev.event_type}",
                detail=ev.description,
                fact_type="observed_fact",
                confidence=1.0,
                evidence_link="/incidents",
            )

    events.sort(key=lambda e: e["timestamp_utc"], reverse=True)
    return events[:limit]
