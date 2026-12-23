"""Canary simulation, post-deployment health, deployment-incident correlation, rollback, and DORA metrics."""

from __future__ import annotations

import json
import random
from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.models.deployment import CanaryExperiment, Deployment, DeploymentApproval
from app.models.observability import MetricPoint
from app.models.reliability import AnomalyRecord, Incident


def run_canary_step(
    db: Session,
    *,
    deployment: Deployment,
    canary: CanaryExperiment | None,
    candidate_error_rate: float = 0.01,
    candidate_latency_ms: float = 45.0,
    min_requests: int = 20,
) -> CanaryExperiment:
    """Progress or halt a local canary rollout simulation comparing stable vs candidate telemetry."""
    stages = [5, 10, 25, 50, 100]
    if canary is None:
        canary = CanaryExperiment(
            organization_id=deployment.organization_id,
            deployment_id=deployment.id,
            service_name=deployment.service_name,
            stable_version=deployment.previous_version or "v1.0.0",
            candidate_version=deployment.release_version,
            current_traffic_percent=5,
            stages_json=json.dumps(stages),
            status="running",
        )
        db.add(canary)
        db.flush()

    stable_latency = round(random.uniform(28.0, 42.0), 2)
    stable_err = 0.005
    cand_latency = round(candidate_latency_ms, 2)
    cand_err = round(candidate_error_rate, 4)

    canary.stable_metrics_json = json.dumps(
        {"requests": min_requests, "avg_latency_ms": stable_latency, "error_rate": stable_err}
    )
    canary.candidate_metrics_json = json.dumps(
        {"requests": min_requests, "avg_latency_ms": cand_latency, "error_rate": cand_err}
    )

    if cand_err > 0.05 or cand_latency > stable_latency * 3.0:
        canary.status = "rolled_back"
        canary.rollback_recommended = True
        canary.reason = (
            f"Candidate degradation detected (error_rate={cand_err}, "
            f"latency={cand_latency}ms vs stable {stable_latency}ms). "
            "Progression halted."
        )
        deployment.status = "Rollback Recommended"
        deployment.health_outcome = "Unhealthy"
    else:
        current_idx = stages.index(canary.current_traffic_percent) if canary.current_traffic_percent in stages else 0
        if current_idx + 1 < len(stages):
            canary.current_traffic_percent = stages[current_idx + 1]
            canary.status = "running"
            canary.reason = f"Canary healthy at {canary.current_traffic_percent}% traffic (local demo)."
            deployment.status = "Monitoring"
            deployment.health_outcome = "Healthy"
        else:
            canary.status = "completed"
            canary.reason = "Canary progressive rollout completed at 100% (local demo)."
            deployment.status = "Succeeded"
            deployment.health_outcome = "Healthy"
            deployment.completed_at = datetime.now(UTC)

    db.commit()
    db.refresh(canary)
    return canary


def verify_post_deployment_health(db: Session, deployment: Deployment) -> dict:
    """Compare pre- vs post-deployment metrics and active anomalies."""
    pivot = deployment.deployed_at or deployment.created_at
    if pivot.tzinfo is None:
        pivot = pivot.replace(tzinfo=UTC)

    pre_metrics = (
        db.query(MetricPoint)
        .filter(
            MetricPoint.organization_id == deployment.organization_id,
            MetricPoint.service_name == deployment.service_name,
            MetricPoint.metric_name == "api_latency_ms",
            MetricPoint.recorded_at < pivot,
            MetricPoint.recorded_at >= pivot - timedelta(minutes=30),
        )
        .all()
    )
    post_metrics = (
        db.query(MetricPoint)
        .filter(
            MetricPoint.organization_id == deployment.organization_id,
            MetricPoint.service_name == deployment.service_name,
            MetricPoint.metric_name == "api_latency_ms",
            MetricPoint.recorded_at >= pivot,
        )
        .all()
    )
    post_anomalies = (
        db.query(AnomalyRecord)
        .filter(
            AnomalyRecord.organization_id == deployment.organization_id,
            AnomalyRecord.service_name == deployment.service_name,
            AnomalyRecord.detected_at >= pivot,
        )
        .all()
    )

    if len(post_metrics) < 2:
        outcome = "Insufficient Evidence"
    elif any(a.severity == "P1" for a in post_anomalies):
        outcome = "Unhealthy"
    elif post_anomalies:
        outcome = "Degraded"
    else:
        outcome = "Healthy"

    pre_avg = round(sum(m.value for m in pre_metrics) / len(pre_metrics), 2) if pre_metrics else None
    post_avg = round(sum(m.value for m in post_metrics) / len(post_metrics), 2) if post_metrics else None

    deployment.health_outcome = outcome
    db.commit()
    return {
        "deployment_id": deployment.id,
        "service_name": deployment.service_name,
        "outcome": outcome,
        "pre_avg_latency_ms": pre_avg,
        "post_avg_latency_ms": post_avg,
        "post_anomalies_count": len(post_anomalies),
    }


def correlate_deployments_to_incident(db: Session, incident: Incident) -> list[dict]:
    """Rank recent deployments as potential contributing causes (distinguishing correlation vs causation)."""
    affected = set(json.loads(incident.affected_services_json or "[]"))
    det = incident.detected_at.replace(tzinfo=UTC) if incident.detected_at.tzinfo is None else incident.detected_at
    window_start = det - timedelta(minutes=60)

    recent_deps = (
        db.query(Deployment)
        .filter(
            Deployment.organization_id == incident.organization_id,
            Deployment.created_at >= window_start,
            Deployment.created_at <= det + timedelta(minutes=5),
        )
        .order_by(Deployment.created_at.desc())
        .all()
    )

    ranked: list[dict] = []
    for dep in recent_deps:
        service_match = dep.service_name in affected
        score = 0.0
        evidence: list[str] = []
        alternatives: list[str] = []

        if service_match:
            score += 0.65
            evidence.append(f"Deployment targeted affected service '{dep.service_name}'.")
        else:
            alternatives.append(f"Deployment targeted '{dep.service_name}', not directly in affected services.")

        if dep.health_outcome in {"Unhealthy", "Degraded"}:
            score += 0.25
            evidence.append(f"Post-deployment health outcome was '{dep.health_outcome}'.")
        if dep.has_config_change or dep.has_db_migration:
            score += 0.1
            evidence.append("Deployment included configuration or schema changes.")

        ranked.append(
            {
                "deployment_id": dep.id,
                "service_name": dep.service_name,
                "commit_sha": dep.commit_sha,
                "release_version": dep.release_version,
                "correlation_score": round(min(1.0, score), 3),
                "evidence_strength": "temporal_and_service_association" if service_match else "weak_temporal_only",
                "supporting_evidence": evidence,
                "alternative_causes": alternatives or ["Check downstream dependencies and infrastructure saturation."],
            }
        )

    ranked.sort(key=lambda r: r["correlation_score"], reverse=True)
    return ranked


def build_rollback_recommendation(deployment: Deployment) -> dict:
    """Generate a safe, read-only rollback recommendation."""
    target_version = deployment.previous_version or "last-known-good"
    migration_warning = (
        "DB migration present: do NOT auto-revert schema; verify backward compatibility first."
        if deployment.has_db_migration
        else "No DB migration flagged."
    )
    return {
        "deployment_id": deployment.id,
        "service_name": deployment.service_name,
        "current_version": deployment.release_version,
        "recommended_rollback_target": target_version,
        "health_outcome": deployment.health_outcome,
        "migration_risk": migration_warning,
        "requires_approval": deployment.environment == "production",
        "mode": "read_only_recommendation",
        "verification_procedure": f"Verify /health and error_rate < 1% on {deployment.service_name} after rollback.",
    }


def compute_dora_metrics(
    db: Session,
    organization_id: str,
    *,
    source_filter: str | None = None,
    environment: str | None = None,
    days: int = 30,
) -> dict:
    """Compute DORA & release analytics from actual deployment records, separating simulation vs GitHub."""
    since = datetime.now(UTC) - timedelta(days=days)
    q = db.query(Deployment).filter(
        Deployment.organization_id == organization_id,
        Deployment.created_at >= since,
    )
    if source_filter:
        q = q.filter(Deployment.source == source_filter)
    if environment:
        q = q.filter(Deployment.environment == environment)
    deps = q.all()

    total = len(deps)
    succeeded = sum(1 for d in deps if d.status == "Succeeded")
    failed = sum(1 for d in deps if d.status in {"Failed", "Rollback Recommended", "Rolled Back"})
    val_failed = sum(1 for d in deps if d.validation_outcome == "Failed")

    lead_times: list[float] = []
    recovery_times: list[float] = []
    risk_dist = {"Low": 0, "Moderate": 0, "High": 0, "Critical": 0}

    for d in deps:
        if d.risk_level in risk_dist:
            risk_dist[d.risk_level] += 1
        if d.commit_created_at and d.deployed_at:
            c_at = (
                d.commit_created_at.replace(tzinfo=UTC) if d.commit_created_at.tzinfo is None else d.commit_created_at
            )
            d_at = d.deployed_at.replace(tzinfo=UTC) if d.deployed_at.tzinfo is None else d.deployed_at
            lead_times.append(max(0.0, (d_at - c_at).total_seconds()))
        if d.status in {"Rolled Back", "Succeeded"} and d.deployed_at and d.completed_at:
            d_at = d.deployed_at.replace(tzinfo=UTC) if d.deployed_at.tzinfo is None else d.deployed_at
            f_at = d.completed_at.replace(tzinfo=UTC) if d.completed_at.tzinfo is None else d.completed_at
            recovery_times.append(max(0.0, (f_at - d_at).total_seconds()))

    approvals = (
        db.query(DeploymentApproval)
        .filter(
            DeploymentApproval.organization_id == organization_id,
            DeploymentApproval.decided_at.isnot(None),
            DeploymentApproval.created_at >= since,
        )
        .all()
    )
    wait_times = [
        max(
            0.0,
            (
                (a.decided_at.replace(tzinfo=UTC) if a.decided_at.tzinfo is None else a.decided_at)
                - (a.created_at.replace(tzinfo=UTC) if a.created_at.tzinfo is None else a.created_at)
            ).total_seconds(),
        )
        for a in approvals
        if a.decided_at
    ]

    return {
        "data_source": source_filter or "all_sources_combined",
        "window_days": days,
        "total_deployments": total,
        "deployment_frequency_per_day": round(total / max(1, days), 3),
        "deployment_success_rate": round(succeeded / total, 4) if total else 0.0,
        "change_failure_rate": round(failed / total, 4) if total else 0.0,
        "validation_failure_rate": round(val_failed / total, 4) if total else 0.0,
        "avg_change_lead_time_seconds": round(sum(lead_times) / len(lead_times), 2) if lead_times else None,
        "avg_recovery_time_seconds": round(sum(recovery_times) / len(recovery_times), 2) if recovery_times else None,
        "avg_approval_wait_seconds": round(sum(wait_times) / len(wait_times), 2) if wait_times else None,
        "risk_distribution": risk_dist,
    }
