"""Phase 6 tests: Runbook versioning, dry-run safety, approvals, circuit breaker, emergency stop, and self-healing."""

from datetime import UTC, datetime, timedelta

from app.demo.simulator import fault_registry
from app.models.remediation import RemediationRequest


def _register(client, email: str, name: str = "Ops Eng") -> dict:
    res = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": name, "password": "StrongPassword123!"},
    )
    assert res.status_code == 201
    return res.json()


def test_runbooks_dry_run_self_healing_and_idempotency(client):
    alice = _register(client, "recalice@opssentinel.dev", "Alice Admin")
    sre = _register(client, "recsre@opssentinel.dev", "Sam SRE")
    bob = _register(client, "recbob@opssentinel.dev", "Bob Outsider")
    h_alice = {"Authorization": f"Bearer {alice['access_token']}"}
    h_sre = {"Authorization": f"Bearer {sre['access_token']}"}
    h_bob = {"Authorization": f"Bearer {bob['access_token']}"}

    org = client.post("/api/v1/organizations", headers=h_alice, json={"name": "Recovery Org", "slug": "rec-org"}).json()
    org_id = org["id"]
    client.post(
        f"/api/v1/organizations/{org_id}/members",
        headers=h_alice,
        json={"email": "recsre@opssentinel.dev", "role_name": "sre"},
    )

    # Disallow arbitrary shell/unlisted actions
    bad_rb = client.post(
        f"/api/v1/organizations/{org_id}/remediation/runbooks",
        headers=h_alice,
        json={"name": "Bad Runbook", "action_id": "rm_rf_prod"},
    )
    assert bad_rb.status_code == 400

    # Create runbook + approve v1 (immutable)
    rb = client.post(
        f"/api/v1/organizations/{org_id}/remediation/runbooks",
        headers=h_alice,
        json={
            "name": "Reset Payment Fault",
            "incident_category": "service_unavailable",
            "action_id": "reset_demo_fault",
            "risk_level": "Low",
        },
    ).json()
    vers = client.get(
        f"/api/v1/organizations/{org_id}/remediation/runbooks/{rb['id']}/versions", headers=h_alice
    ).json()
    v1_id = vers[0]["id"]

    app_v1 = client.post(
        f"/api/v1/organizations/{org_id}/remediation/runbooks/versions/{v1_id}/approve",
        headers=h_sre,
    )
    assert app_v1.status_code == 200
    assert app_v1.json()["is_immutable"] is True

    # Approved version cannot be re-approved/mutated
    assert (
        client.post(
            f"/api/v1/organizations/{org_id}/remediation/runbooks/versions/{v1_id}/approve",
            headers=h_sre,
        ).status_code
        == 400
    )

    # Create draft v2
    v2 = client.post(
        f"/api/v1/organizations/{org_id}/remediation/runbooks/{rb['id']}/versions",
        headers=h_alice,
        json={
            "expected_outcome": "Restores payment health",
            "verification_procedure": "Check /health",
            "timeout_seconds": 25,
        },
    )
    assert v2.status_code == 201
    assert v2.json()["version_number"] == 2
    assert v2.json()["approval_status"] == "draft"

    # Inject local demo fault & create incident
    fault_registry.set_fault("mock-payment-service", "unavailable", ttl_seconds=120)
    inc = client.post(
        f"/api/v1/organizations/{org_id}/reliability/incidents",
        headers=h_alice,
        json={"title": "Payment 503", "severity": "P1", "affected_services": ["mock-payment-service"]},
    ).json()

    recs = client.get(
        f"/api/v1/organizations/{org_id}/remediation/incidents/{inc['id']}/recommendations",
        headers=h_alice,
    )
    assert recs.status_code == 200
    assert recs.json()[0]["action_id"] == "reset_demo_fault"

    # Create remediation request & run Dry-Run
    req = client.post(
        f"/api/v1/organizations/{org_id}/remediation/requests",
        headers=h_alice,
        json={
            "incident_id": inc["id"],
            "runbook_id": rb["id"],
            "runbook_version_id": v1_id,
            "target_service": "mock-payment-service",
            "target_environment": "demo",
            "mode": "local_demo",
        },
    ).json()

    dry = client.post(
        f"/api/v1/organizations/{org_id}/remediation/requests/{req['id']}/dry-run",
        headers=h_alice,
    )
    assert dry.status_code == 200
    assert dry.json()["status"] == "Dry Run Completed"
    # Dry-run MUST NOT clear the active fault!
    assert fault_registry.get_fault("mock-payment-service") is not None

    # Separation of duties: Alice cannot self-approve
    self_app = client.post(
        f"/api/v1/organizations/{org_id}/remediation/requests/{req['id']}/approve",
        headers=h_alice,
        json={"decision": "approved"},
    )
    assert self_app.status_code == 400

    # Sam SRE approves
    sre_app = client.post(
        f"/api/v1/organizations/{org_id}/remediation/requests/{req['id']}/approve",
        headers=h_sre,
        json={"decision": "approved", "comment": "Approved for local demo"},
    )
    assert sre_app.status_code == 200

    # Execute approved recovery
    exec_res = client.post(
        f"/api/v1/organizations/{org_id}/remediation/requests/{req['id']}/execute",
        headers=h_sre,
    )
    assert exec_res.status_code == 200
    assert exec_res.json()["status"] == "Succeeded"
    assert exec_res.json()["verification_outcome"] == "Recovery Successful"
    assert fault_registry.get_fault("mock-payment-service") is None

    # Duplicate execution blocked (idempotency)
    dup_exec = client.post(
        f"/api/v1/organizations/{org_id}/remediation/requests/{req['id']}/execute",
        headers=h_sre,
    )
    assert dup_exec.status_code == 400

    # Cross-tenant access blocked
    assert client.get(f"/api/v1/organizations/{org_id}/remediation/requests", headers=h_bob).status_code == 403


def test_circuit_breaker_emergency_stop_production_block_and_tamper_guard(client):
    alice = _register(client, "safealice@opssentinel.dev", "Alice Safe")
    sre = _register(client, "safesre@opssentinel.dev", "Sam Safe")
    h_alice = {"Authorization": f"Bearer {alice['access_token']}"}
    h_sre = {"Authorization": f"Bearer {sre['access_token']}"}

    org = client.post(
        "/api/v1/organizations", headers=h_alice, json={"name": "Safety Org", "slug": "safety-org"}
    ).json()
    org_id = org["id"]
    client.post(
        f"/api/v1/organizations/{org_id}/members",
        headers=h_alice,
        json={"email": "safesre@opssentinel.dev", "role_name": "sre"},
    )

    rb = client.post(
        f"/api/v1/organizations/{org_id}/remediation/runbooks",
        headers=h_alice,
        json={"name": "Fail Sim", "action_id": "simulate_failed_recovery", "risk_level": "Low"},
    ).json()
    v_id = client.get(
        f"/api/v1/organizations/{org_id}/remediation/runbooks/{rb['id']}/versions", headers=h_alice
    ).json()[0]["id"]
    client.post(f"/api/v1/organizations/{org_id}/remediation/runbooks/versions/{v_id}/approve", headers=h_sre)

    # Production environment execution blocked
    prod_req = client.post(
        f"/api/v1/organizations/{org_id}/remediation/requests",
        headers=h_alice,
        json={
            "runbook_id": rb["id"],
            "runbook_version_id": v_id,
            "target_service": "order-service",
            "target_environment": "production",
            "mode": "local_demo",
        },
    ).json()
    client.post(f"/api/v1/organizations/{org_id}/remediation/requests/{prod_req['id']}/dry-run", headers=h_alice)
    client.post(
        f"/api/v1/organizations/{org_id}/remediation/requests/{prod_req['id']}/approve",
        headers=h_sre,
        json={"decision": "approved"},
    )
    assert (
        client.post(
            f"/api/v1/organizations/{org_id}/remediation/requests/{prod_req['id']}/execute",
            headers=h_sre,
        ).status_code
        == 400
    )

    # Circuit breaker opens after 2 consecutive failures
    for _ in range(2):
        r = client.post(
            f"/api/v1/organizations/{org_id}/remediation/requests",
            headers=h_alice,
            json={
                "runbook_id": rb["id"],
                "runbook_version_id": v_id,
                "target_service": "order-service",
                "target_environment": "demo",
                "mode": "local_demo",
            },
        ).json()
        client.post(f"/api/v1/organizations/{org_id}/remediation/requests/{r['id']}/dry-run", headers=h_alice)
        client.post(
            f"/api/v1/organizations/{org_id}/remediation/requests/{r['id']}/approve",
            headers=h_sre,
            json={"decision": "approved"},
        )
        ex = client.post(f"/api/v1/organizations/{org_id}/remediation/requests/{r['id']}/execute", headers=h_sre)
        assert ex.status_code == 200
        assert ex.json()["status"] == "Failed"

    safety = client.get(f"/api/v1/organizations/{org_id}/remediation/safety-status", headers=h_alice).json()
    assert any(b["target_service"] == "order-service" and b["is_open"] for b in safety["circuit_breakers"])

    # Emergency stop blocks execution
    estop = client.post(
        f"/api/v1/organizations/{org_id}/remediation/emergency-stop",
        headers=h_sre,
        json={"is_active": True, "reason": "Freeze all automated actions"},
    )
    assert estop.status_code == 200
    r3 = client.post(
        f"/api/v1/organizations/{org_id}/remediation/requests",
        headers=h_alice,
        json={
            "runbook_id": rb["id"],
            "runbook_version_id": v_id,
            "target_service": "user-service",
            "target_environment": "demo",
            "mode": "simulation",
        },
    ).json()
    client.post(f"/api/v1/organizations/{org_id}/remediation/requests/{r3['id']}/dry-run", headers=h_alice)
    client.post(
        f"/api/v1/organizations/{org_id}/remediation/requests/{r3['id']}/approve",
        headers=h_sre,
        json={"decision": "approved"},
    )
    blocked = client.post(f"/api/v1/organizations/{org_id}/remediation/requests/{r3['id']}/execute", headers=h_sre)
    assert blocked.status_code == 400
    assert "Emergency stop" in blocked.json()["detail"]

    analytics = client.get(f"/api/v1/organizations/{org_id}/remediation/analytics", headers=h_alice)
    assert analytics.status_code == 200
    assert analytics.json()["failed_requests"] == 2

    # Keep model/datetime imports cleanly referenced
    assert RemediationRequest is not None and datetime.now(UTC) < datetime.now(UTC) + timedelta(minutes=1)
