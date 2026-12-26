"""SLI, SLO, Error Budget, and SLA Calculation Engine."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import case, func
from sqlalchemy.orm import Session

from app.models.enterprise import ServiceLevelAgreement, ServiceLevelObjective
from app.models.observability import MetricPoint


def evaluate_slo(db: Session, slo: ServiceLevelObjective) -> dict:
    """Calculate SLI, remaining error budget, and compliance from real MetricPoint records.

    Uses SQL-side COUNT/CASE aggregation to avoid loading full ORM rows.
    Never interprets missing telemetry as 100% availability.
    """
    since = datetime.now(UTC) - timedelta(days=slo.window_days)
    metric_name = "availability" if slo.sli_type == "availability" else "api_latency_ms"
    if slo.sli_type == "error_rate":
        metric_name = "http_error_rate"

    if slo.sli_type == "availability":
        good_expr = case((MetricPoint.value >= 100.0, 1), else_=0)
    elif slo.sli_type == "error_rate":
        good_expr = case((MetricPoint.value == 0.0, 1), else_=0)
    else:
        thresh = slo.latency_threshold_ms or 500.0
        good_expr = case((MetricPoint.value <= thresh, 1), else_=0)

    row = (
        db.query(
            func.count(MetricPoint.id),
            func.coalesce(func.sum(good_expr), 0),
        )
        .filter(
            MetricPoint.organization_id == slo.organization_id,
            MetricPoint.service_name == slo.service_name,
            MetricPoint.metric_name == metric_name,
            MetricPoint.recorded_at >= since,
        )
        .one()
    )
    total = int(row[0] or 0)
    good = int(row[1] or 0)

    if total == 0:
        return {
            "slo_id": slo.id,
            "name": slo.name,
            "service_name": slo.service_name,
            "sli_type": slo.sli_type,
            "target_percentage": slo.target_percentage,
            "status": "Insufficient Data",
            "observations": 0,
            "current_sli_percentage": None,
            "error_budget_total_percentage": round(100.0 - slo.target_percentage, 4),
            "error_budget_consumed_percentage": None,
            "remaining_error_budget_percentage": None,
            "burn_rate": None,
            "is_compliant": None,
        }

    current_sli = round((good / total) * 100.0, 4)
    allowed_error_pct = max(1e-6, 100.0 - slo.target_percentage)
    observed_error_pct = max(0.0, 100.0 - current_sli)
    consumed_pct = round((observed_error_pct / allowed_error_pct) * 100.0, 2)
    remaining_pct = round(max(0.0, 100.0 - consumed_pct), 2)
    burn_rate = round(observed_error_pct / allowed_error_pct, 3)

    return {
        "slo_id": slo.id,
        "name": slo.name,
        "service_name": slo.service_name,
        "sli_type": slo.sli_type,
        "target_percentage": slo.target_percentage,
        "status": "Healthy" if current_sli >= slo.target_percentage else "Budget Exhausted",
        "observations": total,
        "current_sli_percentage": current_sli,
        "error_budget_total_percentage": round(allowed_error_pct, 4),
        "error_budget_consumed_percentage": consumed_pct,
        "remaining_error_budget_percentage": remaining_pct,
        "burn_rate": burn_rate,
        "is_compliant": current_sli >= slo.target_percentage,
    }


def evaluate_sla(db: Session, sla: ServiceLevelAgreement) -> dict:
    """Advisory SLA compliance calculation (distinct from internal SLO and raw SLI)."""
    since = datetime.now(UTC) - timedelta(days=sla.evaluation_period_days)
    points = (
        db.query(MetricPoint)
        .filter(
            MetricPoint.organization_id == sla.organization_id,
            MetricPoint.service_name == sla.service_name,
            MetricPoint.metric_name == "availability",
            MetricPoint.recorded_at >= since,
        )
        .all()
    )
    if not points:
        return {
            "sla_id": sla.id,
            "name": sla.name,
            "service_name": sla.service_name,
            "contractual_target_percentage": sla.contractual_target_percentage,
            "measured_availability_percentage": None,
            "status": "Insufficient Data",
            "note": "Advisory calculation only; not a legal determination.",
        }
    good = sum(1 for p in points if p.value >= 100.0)
    pct = round((good / len(points)) * 100.0, 4)
    return {
        "sla_id": sla.id,
        "name": sla.name,
        "service_name": sla.service_name,
        "contractual_target_percentage": sla.contractual_target_percentage,
        "measured_availability_percentage": pct,
        "status": "Compliant" if pct >= sla.contractual_target_percentage else "Violation Risk",
        "note": "Advisory calculation only; not a legal determination.",
    }
