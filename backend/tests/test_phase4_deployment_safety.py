"""Phase 4 tests: GitHub webhooks, risk engine, validation, approvals, canary, flags, correlation, DORA."""

import hashlib
import hmac
import json
from datetime import UTC, datetime, timedelta


def _sign(secret: str, body: bytes) -> str:
    return "sha256=" + hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()


def _register(client, email: str, name: str = "Release Eng") -> dict:
    res = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": name, "password": "StrongPassword123!"},
    )
    assert res.status_code == 201
    return res.json()


def test_github_integration_signed_webhooks_dedup_and_isolation(client):
    alice = _register(client, "ghalice@opssentinel.dev", "Alice Admin")
    bob = _register(client, "ghbob@opssentinel.dev", "Bob Outsider")
    headers_a = {"Authorization": f"Bearer {alice['access_token']}"}
    headers_b = {"Authorization": f"Bearer {bob['access_token']}"}

    org_a = client.post(
        "/api/v1/organizations", headers=headers_a, json={"name": "GitHub Org", "slug": "gh-org"}
    ).json()
    org_id = org_a["id"]
    secret = "super-webhook-secret-2026"

    integ = client.post(
        f"/api/v1/organizations/{org_id}/delivery/github/integrations",
        headers=headers_a,
        json={
            "installation_name": "OpsSentinel GitHub",
            "account_login": "MOHAMMEDSHAZAN",
            "auth_mode": "local_demo",
            "webhook_secret": secret,
        },
    )
    assert integ.status_code == 201
    assert "webhook_secret" not in integ.json()

    repo = client.post(
        f"/api/v1/organizations/{org_id}/delivery/github/repositories",
        headers=headers_a,
        json={"integration_id": integ.json()["id"], "full_name": "MOHAMMEDSHAZAN/OpsSentinel-AI"},
    )
    assert repo.status_code == 201

    # Cross-tenant read blocked
    assert (
        client.get(f"/api/v1/organizations/{org_id}/delivery/github/repositories", headers=headers_b).status_code == 403
    )

    # Signed workflow_run webhook
    payload = json.dumps(
        {
            "repository": {"full_name": "MOHAMMEDSHAZAN/OpsSentinel-AI"},
            "workflow_run": {
                "id": 9001,
                "name": "CI Build & Test",
                "head_branch": "main",
                "head_sha": "abc1234def5678",
                "status": "completed",
                "conclusion": "success",
            },
        }
    ).encode("utf-8")

    # Invalid signature rejected
    bad_sig = client.post(
        f"/api/v1/organizations/{org_id}/delivery/webhooks/github",
        content=payload,
        headers={
            "X-GitHub-Event": "workflow_run",
            "X-GitHub-Delivery": "deliv-1",
            "X-Hub-Signature-256": "sha256=deadbeef",
        },
    )
    assert bad_sig.status_code == 401

    # Valid signature processed
    ok = client.post(
        f"/api/v1/organizations/{org_id}/delivery/webhooks/github",
        content=payload,
        headers={
            "X-GitHub-Event": "workflow_run",
            "X-GitHub-Delivery": "deliv-2",
            "X-Hub-Signature-256": _sign(secret, payload),
        },
    )
    assert ok.status_code == 200
    assert ok.json()["outcome"] == "processed"

    # Duplicate delivery ignored (no duplicate workflow_run created)
    dup = client.post(
        f"/api/v1/organizations/{org_id}/delivery/webhooks/github",
        content=payload,
        headers={
            "X-GitHub-Event": "workflow_run",
            "X-GitHub-Delivery": "deliv-2",
            "X-Hub-Signature-256": _sign(secret, payload),
        },
    )
    assert dup.status_code == 200
    assert dup.json()["outcome"] == "duplicate_ignored"

    wfs = client.get(f"/api/v1/organizations/{org_id}/delivery/workflows", headers=headers_a)
    assert wfs.status_code == 200
    assert len(wfs.json()) == 1

    # Unauthorized repo rejected
    unauth_payload = json.dumps({"repository": {"full_name": "evil/unconnected-repo"}}).encode("utf-8")
    unauth = client.post(
        f"/api/v1/organizations/{org_id}/delivery/webhooks/github",
        content=unauth_payload,
        headers={
            "X-GitHub-Event": "push",
            "X-GitHub-Delivery": "deliv-3",
            "X-Hub-Signature-256": _sign(secret, unauth_payload),
        },
    )
    assert unauth.status_code == 403


def test_deployment_validation_risk_approvals_canary_flags_and_dora(client):
    alice = _register(client, "depalice@opssentinel.dev", "Alice Admin")
    sre = _register(client, "depsre@opssentinel.dev", "Sam SRE")
    headers_a = {"Authorization": f"Bearer {alice['access_token']}"}
    headers_sre = {"Authorization": f"Bearer {sre['access_token']}"}

    org = client.post(
        "/api/v1/organizations", headers=headers_a, json={"name": "Release Org", "slug": "rel-org"}
    ).json()
    org_id = org["id"]

    # Add Sam as SRE
    client.post(
        f"/api/v1/organizations/{org_id}/members",
        headers=headers_a,
        json={"email": "depsre@opssentinel.dev", "role_name": "sre"},
    )

    integ = client.post(
        f"/api/v1/organizations/{org_id}/delivery/github/integrations",
        headers=headers_a,
        json={"installation_name": "GH", "account_login": "MOHAMMEDSHAZAN", "webhook_secret": "secret-12345"},
    ).json()
    repo = client.post(
        f"/api/v1/organizations/{org_id}/delivery/github/repositories",
        headers=headers_a,
        json={"integration_id": integ["id"], "full_name": "MOHAMMEDSHAZAN/OpsSentinel-AI"},
    ).json()

    # Scenario: Failed CI check blocks deployment
    client.post(
        f"/api/v1/organizations/{org_id}/delivery/workflows",
        headers=headers_a,
        json={
            "repository_id": repo["id"],
            "workflow_name": "Unit Tests",
            "commit_sha": "badsha123",
            "conclusion": "failure",
        },
    )
    bad_dep = client.post(
        f"/api/v1/organizations/{org_id}/delivery/deployments",
        headers=headers_a,
        json={
            "repository_id": repo["id"],
            "service_name": "order-service",
            "commit_sha": "badsha123",
            "release_version": "v1.1.0",
            "environment": "staging",
        },
    ).json()
    val_fail = client.post(
        f"/api/v1/organizations/{org_id}/delivery/deployments/{bad_dep['id']}/validate",
        headers=headers_a,
    )
    assert val_fail.status_code == 200
    assert val_fail.json()["outcome"] == "Failed"
    assert val_fail.json()["status"] == "Checks Failed"

    # Scenario: Production release requires approval + separation of duties
    client.post(
        f"/api/v1/organizations/{org_id}/delivery/workflows",
        headers=headers_a,
        json={
            "repository_id": repo["id"],
            "workflow_name": "Unit Tests",
            "commit_sha": "goodsha999",
            "conclusion": "success",
        },
    )
    prod_dep = client.post(
        f"/api/v1/organizations/{org_id}/delivery/deployments",
        headers=headers_a,
        json={
            "repository_id": repo["id"],
            "service_name": "mock-payment-service",
            "commit_sha": "goodsha999",
            "release_version": "v2.0.0",
            "previous_version": "v1.9.0",
            "environment": "production",
            "has_db_migration": True,
            "commit_created_at": (datetime.now(UTC) - timedelta(minutes=15)).isoformat(),
        },
    ).json()

    val_prod = client.post(
        f"/api/v1/organizations/{org_id}/delivery/deployments/{prod_dep['id']}/validate",
        headers=headers_a,
    )
    assert val_prod.status_code == 200
    assert val_prod.json()["outcome"] == "Manual Review Required"

    # Request approval as Alice
    req_app = client.post(
        f"/api/v1/organizations/{org_id}/delivery/deployments/{prod_dep['id']}/approval-request",
        headers=headers_a,
    )
    assert req_app.status_code == 200

    # Alice cannot self-approve production release (separation of duties)
    self_app = client.post(
        f"/api/v1/organizations/{org_id}/delivery/deployments/{prod_dep['id']}/approve",
        headers=headers_a,
        json={"decision": "approved", "comment": "Self approving"},
    )
    assert self_app.status_code == 400

    # Sam SRE approves production release
    sre_app = client.post(
        f"/api/v1/organizations/{org_id}/delivery/deployments/{prod_dep['id']}/approve",
        headers=headers_sre,
        json={"decision": "approved", "comment": "Verified CI & risk"},
    )
    assert sre_app.status_code == 200
    assert sre_app.json()["status"] == "approved"

    # Canary progressive rollout: healthy step -> 10%
    c1 = client.post(
        f"/api/v1/organizations/{org_id}/delivery/deployments/{prod_dep['id']}/canary",
        headers=headers_a,
        json={"candidate_error_rate": 0.005, "candidate_latency_ms": 40.0},
    )
    assert c1.status_code == 200
    assert c1.json()["current_traffic_percent"] == 10
    assert c1.json()["rollback_recommended"] is False

    # Canary degradation -> stops & recommends rollback
    c2 = client.post(
        f"/api/v1/organizations/{org_id}/delivery/deployments/{prod_dep['id']}/canary",
        headers=headers_a,
        json={"candidate_error_rate": 0.25, "candidate_latency_ms": 600.0},
    )
    assert c2.status_code == 200
    assert c2.json()["status"] == "rolled_back"
    assert c2.json()["rollback_recommended"] is True

    # Rollback recommendation includes migration warning
    rb = client.get(
        f"/api/v1/organizations/{org_id}/delivery/deployments/{prod_dep['id']}/rollback-recommendation",
        headers=headers_a,
    )
    assert rb.status_code == 200
    assert rb.json()["recommended_rollback_target"] == "v1.9.0"
    assert "DB migration present" in rb.json()["migration_risk"]

    # Post-deployment health check
    hv = client.post(
        f"/api/v1/organizations/{org_id}/delivery/deployments/{prod_dep['id']}/health-verify",
        headers=headers_a,
    )
    assert hv.status_code == 200
    assert hv.json()["outcome"] == "Insufficient Evidence"

    # Deployment-to-incident correlation
    inc = client.post(
        f"/api/v1/organizations/{org_id}/reliability/incidents",
        headers=headers_a,
        json={"title": "Payment degradation", "severity": "P1", "affected_services": ["mock-payment-service"]},
    ).json()
    corr = client.get(
        f"/api/v1/organizations/{org_id}/delivery/incidents/{inc['id']}/deployment-correlation",
        headers=headers_a,
    )
    assert corr.status_code == 200
    assert corr.json()[0]["deployment_id"] == prod_dep["id"]

    # Feature flags CRUD + update audit
    flag = client.post(
        f"/api/v1/organizations/{org_id}/delivery/feature-flags",
        headers=headers_a,
        json={"key": "canary_checkout_v2", "environment": "production", "is_enabled": True, "rollout_percent": 10},
    )
    assert flag.status_code == 201
    upd = client.patch(
        f"/api/v1/organizations/{org_id}/delivery/feature-flags/{flag.json()['id']}",
        headers=headers_sre,
        json={"rollout_percent": 0, "is_enabled": False},
    )
    assert upd.status_code == 200
    assert upd.json()["is_enabled"] is False

    # DORA analytics
    dora = client.get(f"/api/v1/organizations/{org_id}/delivery/dora", headers=headers_a)
    assert dora.status_code == 200
    assert dora.json()["total_deployments"] == 2
    assert dora.json()["change_failure_rate"] > 0.0
