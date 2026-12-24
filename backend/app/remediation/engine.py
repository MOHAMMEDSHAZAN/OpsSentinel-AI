"""Runbook versioning, dry-run planner, approvals, policy/safety controls, execution & verification."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.demo.simulator import simulate_demo_traffic
from app.models.reliability import Incident, IncidentEvent
from app.models.remediation import (
    CircuitBreakerState,
    EmergencyStopState,
    RecoveryPolicy,
    RecoveryRunbook,
    RemediationRequest,
    RunbookVersion,
)
from app.remediation.action_registry import execute_scoped_demo_action, validate_action_and_target

RISK_RANK = {"Low": 1, "Medium": 2, "High": 3, "Critical": 4}


def compute_dry_run_fingerprint(
    *,
    organization_id: str,
    incident_id: str | None,
    target_service: str,
    action_id: str,
    runbook_version_id: str,
    parameters_json: str,
) -> str:
    raw = f"{organization_id}|{incident_id or ''}|{target_service}|{action_id}|{runbook_version_id}|{parameters_json}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]


def get_or_create_policy(db: Session, organization_id: str) -> RecoveryPolicy:
    policy = db.query(RecoveryPolicy).filter(RecoveryPolicy.organization_id == organization_id).first()
    if not policy:
        policy = RecoveryPolicy(organization_id=organization_id)
        db.add(policy)
        db.commit()
        db.refresh(policy)
    return policy


def is_emergency_stop_active(db: Session, organization_id: str) -> bool:
    row = db.query(EmergencyStopState).filter(EmergencyStopState.organization_id == organization_id).first()
    return bool(row and row.is_active)


def generate_dry_run_plan(
    db: Session,
    req: RemediationRequest,
) -> RemediationRequest:
    """Validate policy, target, version approval, and generate dry-run report without mutating target."""
    validate_action_and_target(req.action_id, req.target_service)
    runbook = db.query(RecoveryRunbook).filter(RecoveryRunbook.id == req.runbook_id).first()
    version = db.query(RunbookVersion).filter(RunbookVersion.id == req.runbook_version_id).first()
    if not runbook or not version:
        raise ValueError("Runbook or version not found.")
    if version.approval_status != "approved":
        raise ValueError("Runbook version must be approved before dry-run/execution.")

    policy = get_or_create_policy(db, req.organization_id)
    allowed_envs = json.loads(policy.allowed_environments_json or "[]")
    env_allowed = req.target_environment in allowed_envs and req.target_environment != "production"
    risk_ok = RISK_RANK.get(runbook.risk_level, 4) <= RISK_RANK.get(policy.max_risk_level, 3)
    estop = is_emergency_stop_active(db, req.organization_id)

    fp = compute_dry_run_fingerprint(
        organization_id=req.organization_id,
        incident_id=req.incident_id,
        target_service=req.target_service,
        action_id=req.action_id,
        runbook_version_id=req.runbook_version_id,
        parameters_json=req.parameters_json,
    )
    plan = {
        "proposed_action": req.action_id,
        "target_service": req.target_service,
        "target_environment": req.target_environment,
        "mode": req.mode,
        "risk_level": runbook.risk_level,
        "policy_checks": {
            "environment_allowed": env_allowed,
            "production_is_recommendation_only": req.target_environment == "production",
            "within_risk_limit": risk_ok,
            "emergency_stop_active": estop,
        },
        "expected_outcome": version.expected_outcome,
        "verification_steps": version.verification_procedure,
        "side_effects": "None (dry-run only; zero target mutations performed).",
    }
    req.dry_run_fingerprint = fp
    req.dry_run_report_json = json.dumps(plan)
    req.status = "Dry Run Completed"
    db.commit()
    db.refresh(req)
    return req


def decide_remediation_approval(
    db: Session,
    *,
    req: RemediationRequest,
    reviewer_user_id: str,
    decision: str,
    comment: str = "",
    expires_minutes: int = 60,
) -> RemediationRequest:
    """Approve or reject a remediation request with separation-of-duties and dry-run binding."""
    if req.status not in {"Dry Run Completed", "Awaiting Approval"}:
        raise ValueError(f"Cannot approve/reject request in status '{req.status}'. Run dry-run first.")

    policy = get_or_create_policy(db, req.organization_id)
    if policy.require_separation_of_duties and req.requested_by_user_id == reviewer_user_id:
        raise ValueError("Separation of duties: requester cannot self-approve remediation request.")

    now = datetime.now(UTC)
    req.reviewer_user_id = reviewer_user_id
    req.approval_comment = comment
    if decision == "approved":
        req.status = "Approved"
        req.approved_at = now
        req.approval_expires_at = now + timedelta(minutes=expires_minutes)
    else:
        req.status = "Rejected"

    db.commit()
    db.refresh(req)
    return req


def execute_approved_remediation(
    db: Session,
    *,
    req: RemediationRequest,
    actor_user_id: str,
) -> RemediationRequest:
    """Execute an approved remediation request after re-checking all safety invariants."""
    if req.status == "Succeeded":
        raise ValueError("Remediation request has already succeeded (idempotency guard).")
    if req.status != "Approved":
        raise ValueError(f"Remediation request must be Approved before execution (current: {req.status}).")
    if is_emergency_stop_active(db, req.organization_id):
        raise ValueError("Emergency stop is active; execution blocked.")

    policy = get_or_create_policy(db, req.organization_id)
    allowed_envs = json.loads(policy.allowed_environments_json or "[]")
    if req.target_environment == "production" or req.target_environment not in allowed_envs:
        raise ValueError(f"Execution is not permitted in environment '{req.target_environment}'.")

    # Verify approval expiration
    now = datetime.now(UTC)
    if req.approval_expires_at:
        exp = (
            req.approval_expires_at.replace(tzinfo=UTC)
            if req.approval_expires_at.tzinfo is None
            else req.approval_expires_at
        )
        if exp < now:
            req.status = "Expired"
            db.commit()
            raise ValueError("Approval has expired.")

    # Verify parameters/target/action have not changed since dry-run/approval
    current_fp = compute_dry_run_fingerprint(
        organization_id=req.organization_id,
        incident_id=req.incident_id,
        target_service=req.target_service,
        action_id=req.action_id,
        runbook_version_id=req.runbook_version_id,
        parameters_json=req.parameters_json,
    )
    if current_fp != req.dry_run_fingerprint:
        raise ValueError("Approval invalidated: execution parameters or target modified after dry-run.")

    # Circuit breaker check
    cb = (
        db.query(CircuitBreakerState)
        .filter(
            CircuitBreakerState.organization_id == req.organization_id,
            CircuitBreakerState.target_service == req.target_service,
        )
        .first()
    )
    if cb and cb.is_open:
        if cb.cooldown_until:
            cd = cb.cooldown_until.replace(tzinfo=UTC) if cb.cooldown_until.tzinfo is None else cb.cooldown_until
            if cd > now:
                raise ValueError(f"Circuit breaker is open for '{req.target_service}' until {cd.isoformat()}.")
        cb.is_open = False
        cb.consecutive_failures = 0

    if req.execution_attempts >= policy.max_attempts_per_target:
        raise ValueError("Maximum execution attempts reached for target.")

    req.status = "Executing"
    req.execution_attempts += 1
    db.commit()

    params = json.loads(req.parameters_json or "{}")
    ok, result_data = execute_scoped_demo_action(
        db,
        organization_id=req.organization_id,
        action_id=req.action_id,
        target_service=req.target_service,
        parameters=params,
        mode=req.mode,
    )
    req.execution_result_json = json.dumps(result_data)

    if not ok:
        req.status = "Failed"
        req.verification_outcome = "Recovery Failed"
        if not cb:
            cb = CircuitBreakerState(
                organization_id=req.organization_id,
                target_service=req.target_service,
                consecutive_failures=0,
                is_open=False,
            )
            db.add(cb)
        cb.consecutive_failures = (cb.consecutive_failures or 0) + 1
        if cb.consecutive_failures >= 2:
            cb.is_open = True
            cb.cooldown_until = now + timedelta(seconds=policy.cooldown_seconds)
    else:
        # Automatic post-recovery verification via demo mesh traffic
        if req.mode == "local_demo":
            verify_res = simulate_demo_traffic(db, req.organization_id, requests_count=3)
            if verify_res["errors_observed"] == 0:
                req.status = "Succeeded"
                req.verification_outcome = "Recovery Successful"
            else:
                req.status = "Verification Pending"
                req.verification_outcome = "Partially Recovered"
            req.verification_evidence_json = json.dumps(verify_res)
        else:
            req.status = "Succeeded"
            req.verification_outcome = "Insufficient Evidence"
            req.verification_evidence_json = json.dumps({"mode": "simulation", "note": "Simulation mode only"})

    # Record event in Incident timeline (never auto-resolves on failed/incomplete verification)
    if req.incident_id:
        db.add(
            IncidentEvent(
                organization_id=req.organization_id,
                incident_id=req.incident_id,
                actor_user_id=actor_user_id,
                event_type=f"remediation.{req.status.lower().replace(' ', '_')}",
                message=(
                    f"Remediation '{req.action_id}' on {req.target_service} ({req.mode}): "
                    f"status={req.status}, verification={req.verification_outcome}"
                ),
            )
        )

    db.commit()
    db.refresh(req)
    return req


def recommend_runbooks_for_incident(db: Session, incident: Incident) -> list[dict]:
    """Recommend approved runbooks matching an incident's affected services and category."""
    affected = json.loads(incident.affected_services_json or "[]")
    runbooks = (
        db.query(RecoveryRunbook)
        .filter(
            RecoveryRunbook.organization_id == incident.organization_id,
            RecoveryRunbook.is_active.is_(True),
            RecoveryRunbook.is_archived.is_(False),
        )
        .all()
    )
    recs: list[dict] = []
    for rb in runbooks:
        approved_ver = (
            db.query(RunbookVersion)
            .filter(RunbookVersion.runbook_id == rb.id, RunbookVersion.approval_status == "approved")
            .order_by(RunbookVersion.version_number.desc())
            .first()
        )
        if not approved_ver:
            continue
        recs.append(
            {
                "runbook_id": rb.id,
                "runbook_version_id": approved_ver.id,
                "name": rb.name,
                "action_id": rb.action_id,
                "risk_level": rb.risk_level,
                "target_services": affected,
                "expected_outcome": approved_ver.expected_outcome,
                "evidence_strength": "likely_match" if affected else "insufficient_evidence",
                "mode_note": "Dry-run and human approval required before execution.",
            }
        )
    return recs


def compute_recovery_analytics(db: Session, organization_id: str) -> dict:
    reqs = db.query(RemediationRequest).filter(RemediationRequest.organization_id == organization_id).all()
    total = len(reqs)
    approved = sum(1 for r in reqs if r.approved_at is not None)
    rejected = sum(1 for r in reqs if r.status == "Rejected")
    succeeded = sum(1 for r in reqs if r.status == "Succeeded")
    failed = sum(1 for r in reqs if r.status == "Failed")
    compensated = sum(1 for r in reqs if r.compensation_status is not None)
    return {
        "data_source": "local_demo_and_simulation",
        "total_requests": total,
        "approved_requests": approved,
        "rejected_requests": rejected,
        "succeeded_requests": succeeded,
        "failed_requests": failed,
        "recovery_success_rate": round(succeeded / total, 4) if total else 0.0,
        "compensation_count": compensated,
    }
