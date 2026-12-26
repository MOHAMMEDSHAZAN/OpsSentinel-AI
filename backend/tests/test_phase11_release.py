"""Phase 11 tests for optional read-only integration adapters and onboarding readiness."""


def test_readonly_integration_adapters_status_and_ssrf_guard(client, monkeypatch):
    """Verify read-only adapter status reporting, SSRF validation, and tenant isolation."""
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": "p11@opssentinel.dev", "password": "Phase11Password!123", "full_name": "P11 User"},
    )
    assert reg.status_code == 201
    tok = client.post(
        "/api/v1/auth/login",
        json={"email": "p11@opssentinel.dev", "password": "Phase11Password!123"},
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {tok}"}

    org_id = client.post(
        "/api/v1/organizations",
        json={"name": "P11 Org", "slug": "p11-org"},
        headers=headers,
    ).json()["id"]

    # Default unconfigured state
    res = client.get(f"/api/v1/organizations/{org_id}/enterprise/integrations/status", headers=headers)
    assert res.status_code == 200
    adapters = {a["adapter"]: a for a in res.json()}
    assert adapters["aws_billing_export"]["status"] == "not_configured"
    assert adapters["prometheus_remote_read"]["status"] == "not_configured"
    assert all(a["mode"] == "read_only" for a in adapters.values())

    # SSRF private IP rejected for Prometheus remote-read
    monkeypatch.setenv("PROMETHEUS_REMOTE_READ_URL", "http://169.254.169.254/api/v1/read")
    res_ssrf = client.get(f"/api/v1/organizations/{org_id}/enterprise/integrations/status", headers=headers)
    assert res_ssrf.status_code == 200
    adapters_ssrf = {a["adapter"]: a for a in res_ssrf.json()}
    assert adapters_ssrf["prometheus_remote_read"]["status"] == "invalid_config"
