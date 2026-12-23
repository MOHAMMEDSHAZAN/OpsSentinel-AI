"""Phase 1 hardening tests: auth edge cases, SSRF, RBAC, tenant isolation, and audit permissions."""

from datetime import UTC, datetime, timedelta

import jwt

from app.core.config import get_settings
from app.core.ssrf import SSRFValidationError, validate_monitoring_url


def _register(client, email: str, name: str = "Test User") -> dict:
    res = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": name, "password": "StrongPassword123!"},
    )
    assert res.status_code == 201
    return res.json()


def test_password_change_revokes_existing_refresh_tokens(client):
    tokens = _register(client, "pwchange@opssentinel.dev", "PW User")
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    # Wrong current password rejected
    bad = client.post(
        "/api/v1/auth/change-password",
        headers=headers,
        json={"current_password": "WrongPassword!", "new_password": "NewStrongPassword123!"},
    )
    assert bad.status_code == 400

    # Valid password change succeeds
    ok = client.post(
        "/api/v1/auth/change-password",
        headers=headers,
        json={"current_password": "StrongPassword123!", "new_password": "NewStrongPassword123!"},
    )
    assert ok.status_code == 204

    # Previous refresh token is now revoked
    refresh_old = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert refresh_old.status_code == 401

    # Old password fails login, new password succeeds
    fail_login = client.post(
        "/api/v1/auth/login",
        json={"email": "pwchange@opssentinel.dev", "password": "StrongPassword123!"},
    )
    assert fail_login.status_code == 401

    ok_login = client.post(
        "/api/v1/auth/login",
        json={"email": "pwchange@opssentinel.dev", "password": "NewStrongPassword123!"},
    )
    assert ok_login.status_code == 200


def test_invalid_and_expired_tokens_rejected(client):
    tokens = _register(client, "tokencheck@opssentinel.dev", "Token User")

    # Missing auth header
    assert client.get("/api/v1/auth/me").status_code == 401

    # Malformed token
    assert client.get(
        "/api/v1/auth/me", headers={"Authorization": "Bearer not-a-jwt"}
    ).status_code == 401

    # Refresh token cannot be used as access token
    assert client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {tokens['refresh_token']}"}
    ).status_code == 401

    # Access token cannot be used on /refresh
    assert client.post(
        "/api/v1/auth/refresh", json={"refresh_token": tokens["access_token"]}
    ).status_code == 401

    # Expired access token rejected
    settings = get_settings()
    expired = jwt.encode(
        {
            "sub": tokens["user"]["id"],
            "type": "access",
            "exp": datetime.now(UTC) - timedelta(minutes=5),
        },
        settings.SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )
    assert client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {expired}"}
    ).status_code == 401


def test_ssrf_validation_comprehensive():
    blocked_urls = [
        "file:///etc/passwd",
        "ftp://example.com/resource",
        "http://169.254.169.254/latest/meta-data/",
        "http://metadata.google.internal/computeMetadata/v1/",
        "http://127.0.0.1:8000/api/v1/health",
        "http://10.0.0.5/internal",
        "http://192.168.1.1/admin",
        "http://[::1]:8000/",
        "https://db.internal/status",
        "https://service.local/health",
    ]
    for url in blocked_urls:
        try:
            validate_monitoring_url(url, is_demo_target=False)
            raise AssertionError(f"Expected SSRFValidationError for {url}")
        except SSRFValidationError:
            pass

    # Demo target rejects non-allowlisted hosts
    try:
        validate_monitoring_url("http://169.254.169.254/latest", is_demo_target=True)
        raise AssertionError("Expected SSRFValidationError for metadata in demo mode")
    except SSRFValidationError:
        pass

    assert validate_monitoring_url("http://localhost:8000/api/v1/health", is_demo_target=True)


def test_cross_tenant_service_reference_and_audit_permissions(client):
    admin_a = _register(client, "admina@opssentinel.dev", "Admin A")
    admin_b = _register(client, "adminb@opssentinel.dev", "Admin B")
    dev_a = _register(client, "deva@opssentinel.dev", "Dev A")

    headers_a = {"Authorization": f"Bearer {admin_a['access_token']}"}
    headers_b = {"Authorization": f"Bearer {admin_b['access_token']}"}
    headers_dev = {"Authorization": f"Bearer {dev_a['access_token']}"}

    org_a = client.post(
        "/api/v1/organizations", headers=headers_a, json={"name": "Org A", "slug": "org-a-hardening"}
    ).json()
    org_b = client.post(
        "/api/v1/organizations", headers=headers_b, json={"name": "Org B", "slug": "org-b-hardening"}
    ).json()

    svc_b = client.post(
        f"/api/v1/organizations/{org_b['id']}/services",
        headers=headers_b,
        json={"name": "secret-b-service"},
    ).json()

    # Admin A cannot attach Org B's service to a monitoring target in Org A
    cross = client.post(
        f"/api/v1/organizations/{org_a['id']}/monitoring-targets",
        headers=headers_a,
        json={
            "service_id": svc_b["id"],
            "name": "Cross Tenant Probe",
            "target_url": "http://localhost:8000/api/v1/health",
            "is_demo_target": True,
        },
    )
    assert cross.status_code == 404

    # Add Dev A as software_developer in Org A
    member_res = client.post(
        f"/api/v1/organizations/{org_a['id']}/members",
        headers=headers_a,
        json={"email": "deva@opssentinel.dev", "role_name": "software_developer"},
    )
    assert member_res.status_code == 201
    member_id = member_res.json()["id"]

    # Developer cannot view audit logs or manage members
    assert client.get(f"/api/v1/organizations/{org_a['id']}/audit-logs", headers=headers_dev).status_code == 403
    assert (
        client.post(
            f"/api/v1/organizations/{org_a['id']}/services",
            headers=headers_dev,
            json={"name": "dev-blocked-svc"},
        ).status_code
        == 403
    )

    # Deactivate member and verify access is revoked
    deact = client.patch(
        f"/api/v1/organizations/{org_a['id']}/members/{member_id}",
        headers=headers_a,
        json={"is_active": False},
    )
    assert deact.status_code == 200
    assert client.get(f"/api/v1/organizations/{org_a['id']}/services", headers=headers_dev).status_code == 403
