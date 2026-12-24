"""Allowlisted, typed remediation action registry restricted to authorized local demo services."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.demo.simulator import DEMO_SERVICES, fault_registry, simulate_demo_traffic
from app.models.deployment import Deployment, FeatureFlag


@dataclass(frozen=True)
class ActionDefinition:
    action_id: str
    description: str
    risk_level: str
    reversible: bool
    max_duration_seconds: int
    compensation_action: str | None


ACTION_REGISTRY: dict[str, ActionDefinition] = {
    "reset_demo_fault": ActionDefinition(
        action_id="reset_demo_fault",
        description="Reset an active injected fault on an authorized local demo service.",
        risk_level="Low",
        reversible=False,
        max_duration_seconds=10,
        compensation_action=None,
    ),
    "verify_demo_health": ActionDefinition(
        action_id="verify_demo_health",
        description="Execute a controlled health verification traffic check across local demo services.",
        risk_level="Low",
        reversible=False,
        max_duration_seconds=15,
        compensation_action=None,
    ),
    "restore_demo_version": ActionDefinition(
        action_id="restore_demo_version",
        description="Restore a local demo service deployment to its previous known-good version.",
        risk_level="Medium",
        reversible=True,
        max_duration_seconds=20,
        compensation_action="restore_demo_version",
    ),
    "restore_demo_flag": ActionDefinition(
        action_id="restore_demo_flag",
        description="Disable or restore a feature flag in the local demo environment.",
        risk_level="Low",
        reversible=True,
        max_duration_seconds=10,
        compensation_action="restore_demo_flag",
    ),
    "restore_demo_config": ActionDefinition(
        action_id="restore_demo_config",
        description="Restore a known-good demo configuration snapshot (local simulation).",
        risk_level="Medium",
        reversible=True,
        max_duration_seconds=15,
        compensation_action="restore_demo_config",
    ),
    "retry_demo_job": ActionDefinition(
        action_id="retry_demo_job",
        description="Retry a failed background job in the local demonstration simulator.",
        risk_level="Low",
        reversible=False,
        max_duration_seconds=15,
        compensation_action=None,
    ),
    "simulate_failed_recovery": ActionDefinition(
        action_id="simulate_failed_recovery",
        description="Controlled failing action for testing circuit breakers and failure handling.",
        risk_level="Low",
        reversible=False,
        max_duration_seconds=5,
        compensation_action=None,
    ),
}


def validate_action_and_target(action_id: str, target_service: str) -> ActionDefinition:
    """Enforce allowlist on both action_id and local demo target_service."""
    if action_id not in ACTION_REGISTRY:
        raise ValueError(f"Action '{action_id}' is not in the approved remediation allowlist.")
    if target_service not in DEMO_SERVICES:
        raise ValueError(
            f"Target '{target_service}' is not an authorized local demo service ({', '.join(DEMO_SERVICES)})."
        )
    return ACTION_REGISTRY[action_id]


def execute_scoped_demo_action(
    db: Session,
    *,
    organization_id: str,
    action_id: str,
    target_service: str,
    parameters: dict,
    mode: str,
) -> tuple[bool, dict]:
    """Execute an allowlisted action strictly in simulation or local demo mode."""
    validate_action_and_target(action_id, target_service)

    if mode == "simulation":
        return True, {
            "mode": "simulation",
            "action_id": action_id,
            "target_service": target_service,
            "message": f"Simulated '{action_id}' on '{target_service}' without mutating target state.",
        }

    if action_id == "reset_demo_fault":
        cleared = fault_registry.clear_fault(target_service)
        return True, {"cleared_fault": cleared, "target_service": target_service}

    if action_id == "verify_demo_health":
        res = simulate_demo_traffic(db, organization_id, requests_count=3)
        ok = res["errors_observed"] == 0
        return ok, res

    if action_id == "restore_demo_version":
        dep = (
            db.query(Deployment)
            .filter(Deployment.organization_id == organization_id, Deployment.service_name == target_service)
            .order_by(Deployment.created_at.desc())
            .first()
        )
        if not dep:
            return False, {"error": f"No deployment record found for {target_service}."}
        prev = dep.previous_version or "v1.0.0"
        old = dep.release_version
        dep.release_version = prev
        dep.previous_version = old
        dep.status = "Rolled Back"
        db.commit()
        return True, {"restored_version": prev, "previous_release": old}

    if action_id == "restore_demo_flag":
        flag_key = parameters.get("flag_key")
        flag = (
            db.query(FeatureFlag)
            .filter(FeatureFlag.organization_id == organization_id, FeatureFlag.key == flag_key)
            .first()
        )
        if not flag:
            return False, {"error": f"Feature flag '{flag_key}' not found."}
        prev_enabled = flag.is_enabled
        flag.is_enabled = bool(parameters.get("is_enabled", False))
        db.commit()
        return True, {"flag_key": flag_key, "previous_enabled": prev_enabled, "new_enabled": flag.is_enabled}

    if action_id in {"restore_demo_config", "retry_demo_job"}:
        return True, {"action_id": action_id, "target_service": target_service, "status": "completed_local_demo"}

    if action_id == "simulate_failed_recovery":
        return False, {"error": "Controlled recovery failure triggered for safety verification."}

    return False, {"error": "Unsupported action."}
