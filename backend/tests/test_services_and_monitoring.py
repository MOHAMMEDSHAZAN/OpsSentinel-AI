"""Service registry, SSRF protection, and monitoring target tests."""


def _setup_org(client):
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": "sre@opssentinel.dev", "full_name": "Sam SRE", "password": "SecurePassword123!"},
    )
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    org = client.post(
        "/api/v1/organizations",
        headers=headers,
        json={"name": "Ops Org", "slug": "ops-org"},
    ).json()
    svc = client.post(
        f"/api/v1/organizations/{org['id']}/services",
        headers=headers,
        json={"name": "payment-api", "service_type": "backend", "environment": "staging"},
    ).json()
    return headers, org["id"], svc["id"]


def test_ssrf_blocks_metadata_and_private_external_targets(client):
    headers, org_id, svc_id = _setup_org(client)

    # Cloud metadata IP blocked
    meta = client.post(
        f"/api/v1/organizations/{org_id}/monitoring-targets",
        headers=headers,
        json={
            "service_id": svc_id,
            "name": "Metadata Probe",
            "target_url": "http://169.254.169.254/latest/meta-data/",
            "is_demo_target": False,
        },
    )
    assert meta.status_code == 400

    # Localhost blocked for non-demo target
    local_ext = client.post(
        f"/api/v1/organizations/{org_id}/monitoring-targets",
        headers=headers,
        json={
            "service_id": svc_id,
            "name": "Localhost External",
            "target_url": "http://127.0.0.1:8000/api/v1/health",
            "is_demo_target": False,
        },
    )
    assert local_ext.status_code == 400

    # Explicit demo target on approved localhost IS allowed
    demo = client.post(
        f"/api/v1/organizations/{org_id}/monitoring-targets",
        headers=headers,
        json={
            "service_id": svc_id,
            "name": "Demo Gateway Health",
            "target_url": "http://localhost:8000/api/v1/health",
            "is_demo_target": True,
        },
    )
    assert demo.status_code == 201
    target_id = demo.json()["id"]

    # Pause & resume toggle
    paused = client.post(
        f"/api/v1/organizations/{org_id}/monitoring-targets/{target_id}/pause",
        headers=headers,
    )
    assert paused.status_code == 200
    assert paused.json()["is_paused"] is True
