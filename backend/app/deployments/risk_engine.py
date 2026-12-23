"""Deployment lifecycle state machine, explainable risk engine, validation, and approvals."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.models.deployment import (
    Deployment,
    DeploymentApproval,
    DeploymentRiskAssessment,
    WorkflowRunRecord,
)
from app.models.reliability import AnomalyRecord, Incident

VALID_DEPLOYMENT_TRANSITIONS: dict[str, set[str]] = {
    "Requested": {"Validating", "Cancelled"},
    "Validating": {"Checks Failed", "Awaiting Approval", "Approved", "Deploying", "Cancelled"},
    "Checks Failed": {"Validating", "Cancelled"},
    "Awaiting Approval": {"Approved", "Cancelled"},
    "Approved": {"Deploying", "Cancelled"},
    "Deploying": {"Monitoring", "Failed", "Rollback Recommended"},
    "Monitoring": {"Succeeded", "Failed", "Rollback Recommended"},
    "Rollback Recommended": {"Rolled Back", "Failed"},
    "Failed": {"Rolled Back"},
    "Succeeded": {"Rollback Recommended"},
    "Rolled Back": set(),
    "Cancelled": set(),
}


def validate_deployment_transition(current: str, nxt: str) -> None:
    if current == nxt:
        return
    allowed = VALID_DEPLOYMENT_TRANSITIONS.get(current, set())
    if nxt not in allowed:
        raise ValueError(f"Invalid deployment state transition: '{current}' -> '{nxt}'.")


def _classify_risk_level(score: float) -> str:
    """Configurable policy thresholds (not calibrated probabilities)."""
    if score >= 75:
        return "Critical"
    if score >= 50:
        return "High"
    if score >= 25:
        return "Moderate"
    return "Low"


def assess_deployment_risk(
    db: Session,
    deployment: Deployment,
) -> DeploymentRiskAssessment:
    """Compute an explainable 0-100 deployment risk score with explicit missing-signal tracking."""
    org_id = deployment.organization_id
    factors: list[dict] = []
    missing_signals: list[str] = []
    score = 0.0

    # 1. CI/CD workflow runs for commit_sha
    checks = (
        db.query(WorkflowRunRecord)
        .filter(
            WorkflowRunRecord.organization_id == org_id,
            WorkflowRunRecord.commit_sha == deployment.commit_sha,
        )
        .all()
    )
    if not checks:
        score += 15.0
        missing_signals.append("ci_workflow_checks")
        factors.append(
            {"factor": "missing_ci_checks", "weight": 15.0, "evidence": "No CI workflow runs recorded for commit."}
        )
    else:
        failed = [c for c in checks if c.conclusion in {"failure", "cancelled", "timed_out"}]
        if failed:
            score += 35.0
            factors.append(
                {
                    "factor": "failed_ci_checks",
                    "weight": 35.0,
                    "evidence": f"{len(failed)} failed CI check(s): {', '.join(c.workflow_name for c in failed)}",
                }
            )

    # 2. Active unresolved P1/P2 incidents
    open_incidents = (
        db.query(Incident)
        .filter(
            Incident.organization_id == org_id,
            Incident.status.in_(["Detected", "Acknowledged", "Investigating", "Mitigating"]),
            Incident.severity.in_(["P1", "P2"]),
        )
        .all()
    )
    if open_incidents:
        score += 25.0
        factors.append(
            {
                "factor": "active_critical_incidents",
                "weight": 25.0,
                "evidence": f"{len(open_incidents)} unresolved P1/P2 incident(s) in organization.",
            }
        )

    # 3. Open anomalies on target service
    open_anomalies = (
        db.query(AnomalyRecord)
        .filter(
            AnomalyRecord.organization_id == org_id,
            AnomalyRecord.service_name == deployment.service_name,
            AnomalyRecord.status == "open",
        )
        .all()
    )
    if open_anomalies:
        score += 15.0
        factors.append(
            {
                "factor": "service_instability_anomalies",
                "weight": 15.0,
                "evidence": f"{len(open_anomalies)} open anomaly record(s) on {deployment.service_name}.",
            }
        )

    # 4. Recent failed deployments on same service
    recent_failed = (
        db.query(Deployment)
        .filter(
            Deployment.organization_id == org_id,
            Deployment.service_name == deployment.service_name,
            Deployment.status.in_(["Failed", "Rollback Recommended", "Rolled Back"]),
        )
        .count()
    )
    if recent_failed > 0:
        score += 15.0
        factors.append(
            {
                "factor": "recent_deployment_failures",
                "weight": 15.0,
                "evidence": f"{recent_failed} recent failed/rolled-back deployment(s) on {deployment.service_name}.",
            }
        )

    # 5. Database migration & configuration changes
    if deployment.has_db_migration:
        score += 15.0
        factors.append(
            {"factor": "database_migration", "weight": 15.0, "evidence": "Deployment includes DB schema migration."}
        )
    if deployment.has_config_change:
        score += 10.0
        factors.append(
            {"factor": "configuration_change", "weight": 10.0, "evidence": "Deployment modifies service configuration."}
        )

    # 6. Production environment multiplier
    if deployment.environment == "production":
        score += 10.0
        factors.append(
            {"factor": "production_environment", "weight": 10.0, "evidence": "Target environment is production."}
        )

    final_score = min(100.0, round(score, 2))
    risk_level = _classify_risk_level(final_score)
    rec = (
        "Block release or require senior SRE approval"
        if risk_level in {"High", "Critical"}
        else "Proceed with standard monitoring"
    )

    deployment.risk_score = final_score
    deployment.risk_level = risk_level

    assessment = DeploymentRiskAssessment(
        organization_id=org_id,
        deployment_id=deployment.id,
        policy_version="policy_v1",
        overall_score=final_score,
        risk_level=risk_level,
        factors_json=json.dumps(factors),
        missing_signals_json=json.dumps(missing_signals),
        recommended_action=rec,
    )
    db.add(assessment)
    db.commit()
    db.refresh(assessment)
    return assessment


def validate_pre_deployment(db: Session, deployment: Deployment) -> tuple[str, list[str]]:
    """Run pre-deployment validation checks and update deployment status."""
    reasons: list[str] = []
    checks = (
        db.query(WorkflowRunRecord)
        .filter(
            WorkflowRunRecord.organization_id == deployment.organization_id,
            WorkflowRunRecord.commit_sha == deployment.commit_sha,
        )
        .all()
    )
    failed_checks = [c for c in checks if c.conclusion in {"failure", "cancelled", "timed_out"}]
    if failed_checks:
        reasons.append(f"Failed CI checks: {', '.join(c.workflow_name for c in failed_checks)}")
        deployment.validation_outcome = "Failed"
        deployment.status = "Checks Failed"
        db.commit()
        return "Failed", reasons

    assessment = assess_deployment_risk(db, deployment)
    if deployment.environment == "production" or assessment.risk_level in {"High", "Critical"}:
        reasons.append(f"Risk level '{assessment.risk_level}' or production target requires human approval.")
        deployment.validation_outcome = "Manual Review Required"
        deployment.status = "Awaiting Approval"
        db.commit()
        return "Manual Review Required", reasons

    if not checks:
        reasons.append("No CI checks recorded; proceeding with warning in non-production.")
        deployment.validation_outcome = "Warning"
        deployment.status = "Approved"
        db.commit()
        return "Warning", reasons

    deployment.validation_outcome = "Passed"
    deployment.status = "Approved"
    db.commit()
    return "Passed", ["All required CI checks passed and risk is within policy."]


def request_and_decide_approval(
    db: Session,
    *,
    deployment: Deployment,
    reviewer_user_id: str,
    decision: str,
    comment: str = "",
) -> DeploymentApproval:
    """Create or decide a deployment approval, enforcing separation of duties and commit SHA binding."""
    # Prevent self-approval if reviewer matches deployment author/requester when restricted
    existing = (
        db.query(DeploymentApproval)
        .filter(
            DeploymentApproval.deployment_id == deployment.id,
            DeploymentApproval.status == "pending",
        )
        .order_by(DeploymentApproval.created_at.desc())
        .first()
    )
    now = datetime.now(UTC)
    if existing:
        if existing.commit_sha != deployment.commit_sha:
            existing.status = "stale"
            db.commit()
            raise ValueError("Approval invalidated because deployment commit_sha changed.")
        exp = existing.expires_at.replace(tzinfo=UTC) if existing.expires_at.tzinfo is None else existing.expires_at
        if exp < now:
            existing.status = "expired"
            db.commit()
            raise ValueError("Approval request has expired.")
        if (
            existing.requested_by_user_id
            and existing.requested_by_user_id == reviewer_user_id
            and deployment.environment == "production"
        ):
            raise ValueError("Separation of duties: requester cannot self-approve production releases.")
        existing.reviewer_user_id = reviewer_user_id
        existing.status = decision
        existing.comment = comment
        existing.decided_at = now
        approval = existing
    else:
        approval = DeploymentApproval(
            organization_id=deployment.organization_id,
            deployment_id=deployment.id,
            commit_sha=deployment.commit_sha,
            reviewer_user_id=reviewer_user_id,
            status=decision,
            comment=comment,
            expires_at=now + timedelta(hours=24),
            decided_at=now,
        )
        db.add(approval)

    if decision == "approved":
        deployment.status = "Approved"
    elif decision == "rejected":
        deployment.status = "Cancelled"

    db.commit()
    db.refresh(approval)
    return approval
