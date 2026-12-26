"""Evidence-based temporal correlation between GitHub deployments and post-deploy anomalies."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.models.deployment import Deployment
from app.models.integration import DeploymentAnomalyCorrelation
from app.models.reliability import AnomalyRecord, Incident


def _as_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


def compute_deployment_anomaly_correlations(
    db: Session,
    organization_id: str,
    *,
    window_minutes: int = 60,
) -> list[DeploymentAnomalyCorrelation]:
    """Correlate recent deployments with subsequent anomalies/incidents (temporal correlation only)."""
    since = datetime.now(UTC) - timedelta(hours=24)
    deployments = (
        db.query(Deployment)
        .filter(Deployment.organization_id == organization_id, Deployment.created_at >= since)
        .order_by(Deployment.created_at.desc())
        .limit(50)
        .all()
    )
    anomalies = (
        db.query(AnomalyRecord)
        .filter(AnomalyRecord.organization_id == organization_id, AnomalyRecord.detected_at >= since)
        .all()
    )
    incidents = (
        db.query(Incident)
        .filter(Incident.organization_id == organization_id, Incident.detected_at >= since)
        .all()
    )

    created: list[DeploymentAnomalyCorrelation] = []
    for dep in deployments:
        dep_time = _as_utc(dep.deployed_at or dep.created_at)
        matching_anomalies = [
            a
            for a in anomalies
            if dep_time <= _as_utc(a.detected_at) <= dep_time + timedelta(minutes=window_minutes)
            and (a.service_name == dep.service_name or not dep.service_name)
        ]
        if not matching_anomalies:
            continue

        earliest = min(matching_anomalies, key=lambda a: _as_utc(a.detected_at))
        minutes_after = round((_as_utc(earliest.detected_at) - dep_time).total_seconds() / 60.0, 2)
        related_inc = next(
            (
                i
                for i in incidents
                if earliest.service_name in (i.affected_services_json or "")
                and _as_utc(i.detected_at) >= dep_time
            ),
            None,
        )
        score = round(max(0.15, 1.0 - (minutes_after / max(window_minutes, 1)) * 0.7), 3)

        existing = (
            db.query(DeploymentAnomalyCorrelation)
            .filter(
                DeploymentAnomalyCorrelation.organization_id == organization_id,
                DeploymentAnomalyCorrelation.deployment_id == dep.id,
                DeploymentAnomalyCorrelation.service_name == earliest.service_name,
            )
            .first()
        )
        if existing:
            continue

        summary = (
            f"Temporal correlation (not proven causation): {len(matching_anomalies)} anomaly(ies) "
            f"observed on {earliest.service_name} {minutes_after}m after deployment {dep.commit_sha[:8]} "
            f"({dep.environment})."
        )
        corr = DeploymentAnomalyCorrelation(
            organization_id=organization_id,
            deployment_id=dep.id,
            incident_id=related_inc.id if related_inc else None,
            service_name=earliest.service_name,
            correlation_score=score,
            minutes_after_deploy=minutes_after,
            evidence_summary=summary,
            is_temporal_correlation_only=True,
        )
        db.add(corr)
        created.append(corr)

    if created:
        db.commit()
    return (
        db.query(DeploymentAnomalyCorrelation)
        .filter(DeploymentAnomalyCorrelation.organization_id == organization_id)
        .order_by(DeploymentAnomalyCorrelation.created_at.desc())
        .limit(50)
        .all()
    )
