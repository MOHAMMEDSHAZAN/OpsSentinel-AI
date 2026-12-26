"""Multi-tenant isolation and RBAC privilege escalation prevention tests."""


def _register_user(client, email: str, name: str) -> dict:
    res = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": name, "password": "SecurePassword123!"},
    )
    assert res.status_code == 201
    return res.json()


def test_ten_roles_seeded_and_listed(client):
    alice = _register_user(client, "roles@opssentinel.dev", "Role Checker")
    res = client.get(
        "/api/v1/organizations/roles",
        headers={"Authorization": f"Bearer {alice['access_token']}"},
    )
    assert res.status_code == 200
    role_names = {r["name"] for r in res.json()}
    assert len(role_names) == 10
    assert {"super_admin", "org_admin", "sre", "read_only_auditor"}.issubset(role_names)


def test_tenant_isolation_and_rbac_enforcement(client):
    alice = _register_user(client, "alice@tenant1.dev", "Alice Admin")
    bob = _register_user(client, "bob@tenant2.dev", "Bob Outsider")
    auditor = _register_user(client, "auditor@tenant1.dev", "Carol Auditor")

    # Alice creates Org A
    org_a = client.post(
        "/api/v1/organizations",
        headers={"Authorization": f"Bearer {alice['access_token']}"},
        json={"name": "Acme Corp", "slug": "acme-corp", "description": "Tenant A"},
    )
    assert org_a.status_code == 201
    org_a_id = org_a.json()["id"]

    # Bob creates Org B
    org_b = client.post(
        "/api/v1/organizations",
        headers={"Authorization": f"Bearer {bob['access_token']}"},
        json={"name": "Beta LLC", "slug": "beta-llc", "description": "Tenant B"},
    )
    assert org_b.status_code == 201
    org_b_id = org_b.json()["id"]

    # Alice registers a service in Org A
    svc = client.post(
        f"/api/v1/organizations/{org_a_id}/services",
        headers={"Authorization": f"Bearer {alice['access_token']}"},
        json={"name": "auth-api", "service_type": "backend", "environment": "production"},
    )
    assert svc.status_code == 201

    # Bob CANNOT access Org A services or audit logs (strict tenant isolation)
    bob_read_a = client.get(
        f"/api/v1/organizations/{org_a_id}/services",
        headers={"Authorization": f"Bearer {bob['access_token']}"},
    )
    assert bob_read_a.status_code == 403

    bob_audit_a = client.get(
        f"/api/v1/organizations/{org_a_id}/audit-logs",
        headers={"Authorization": f"Bearer {bob['access_token']}"},
    )
    assert bob_audit_a.status_code == 403

    # Alice adds Carol as read_only_auditor to Org A
    add_auditor = client.post(
        f"/api/v1/organizations/{org_a_id}/members",
        headers={"Authorization": f"Bearer {alice['access_token']}"},
        json={"email": "auditor@tenant1.dev", "role_name": "read_only_auditor"},
    )
    assert add_auditor.status_code == 201

    # Carol can read services and audit logs in Org A
    carol_services = client.get(
        f"/api/v1/organizations/{org_a_id}/services",
        headers={"Authorization": f"Bearer {auditor['access_token']}"},
    )
    assert carol_services.status_code == 200
    assert len(carol_services.json()) == 1

    carol_audit = client.get(
        f"/api/v1/organizations/{org_a_id}/audit-logs",
        headers={"Authorization": f"Bearer {auditor['access_token']}"},
    )
    assert carol_audit.status_code == 200
    assert len(carol_audit.json()) >= 2

    # Carol CANNOT create a service or add members (RBAC enforcement)
    carol_create_svc = client.post(
        f"/api/v1/organizations/{org_a_id}/services",
        headers={"Authorization": f"Bearer {auditor['access_token']}"},
        json={"name": "unauthorized-svc"},
    )
    assert carol_create_svc.status_code == 403

    carol_escalate = client.post(
        f"/api/v1/organizations/{org_a_id}/members",
        headers={"Authorization": f"Bearer {auditor['access_token']}"},
        json={"email": "bob@tenant2.dev", "role_name": "org_admin"},
    )
    assert carol_escalate.status_code == 403

    # Alice cannot assign super_admin
    alice_super = client.post(
        f"/api/v1/organizations/{org_a_id}/members",
        headers={"Authorization": f"Bearer {alice['access_token']}"},
        json={"email": "bob@tenant2.dev", "role_name": "super_admin"},
    )
    assert alice_super.status_code == 403
    assert org_b_id != org_a_id
