"""Telemetry retention service to prevent unbounded database growth."""

from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.models.observability import LogEntry, MetricPoint, TraceSpan
from app.models.service import HealthCheckResult


def prune_organization_telemetry(
    db: Session,
    organization_id: str,
    retention_days: int = 30,
) -> dict[str, int]:
    """Delete telemetry rows older than retention_days for a single organization."""
    cutoff = datetime.now(UTC) - timedelta(days=retention_days)

    metrics_deleted = (
        db.query(MetricPoint)
        .filter(MetricPoint.organization_id == organization_id, MetricPoint.recorded_at < cutoff)
        .delete(synchronize_session=False)
    )
    logs_deleted = (
        db.query(LogEntry)
        .filter(LogEntry.organization_id == organization_id, LogEntry.created_at < cutoff)
        .delete(synchronize_session=False)
    )
    spans_deleted = (
        db.query(TraceSpan)
        .filter(TraceSpan.organization_id == organization_id, TraceSpan.started_at < cutoff)
        .delete(synchronize_session=False)
    )
    checks_deleted = (
        db.query(HealthCheckResult)
        .filter(HealthCheckResult.organization_id == organization_id, HealthCheckResult.checked_at < cutoff)
        .delete(synchronize_session=False)
    )
    db.commit()
    return {
        "metrics_deleted": int(metrics_deleted),
        "logs_deleted": int(logs_deleted),
        "spans_deleted": int(spans_deleted),
        "health_checks_deleted": int(checks_deleted),
    }


def prune_expired_demo_orgs(db: Session, retention_hours: int = 24) -> int:
    """Delete expired ephemeral public-demo organizations older than retention_hours."""
    from app.models.organization import Organization

    cutoff = datetime.now(UTC) - timedelta(hours=retention_hours)
    expired = (
        db.query(Organization)
        .filter(Organization.slug.like("public-demo-%"), Organization.created_at < cutoff)
        .all()
    )
    count = len(expired)
    for org in expired:
        db.delete(org)
    if count:
        db.commit()
    return count
