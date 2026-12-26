"""Authentication, token rotation, logout, and password change tests."""


def test_health_and_readiness(client):
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"

    ready = client.get("/api/v1/ready")
    assert ready.status_code == 200
    assert ready.json()["database"] == "connected"


def test_register_login_refresh_and_logout_flow(client):
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "alice@opssentinel.dev",
            "full_name": "Alice SRE",
            "password": "StrongPassword123!",
        },
    )
    assert reg.status_code == 201
    tokens = reg.json()
    assert "access_token" in tokens
    assert "refresh_token" in tokens
    assert tokens["user"]["email"] == "alice@opssentinel.dev"

    # Duplicate email rejected
    dup = client.post(
        "/api/v1/auth/register",
        json={
            "email": "alice@opssentinel.dev",
            "full_name": "Alice Duplicate",
            "password": "StrongPassword123!",
        },
    )
    assert dup.status_code == 409

    # Login
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "alice@opssentinel.dev", "password": "StrongPassword123!"},
    )
    assert login.status_code == 200
    login_tokens = login.json()

    # Profile
    me = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {login_tokens['access_token']}"},
    )
    assert me.status_code == 200
    assert me.json()["full_name"] == "Alice SRE"

    # Refresh token rotation
    refreshed = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": login_tokens["refresh_token"]},
    )
    assert refreshed.status_code == 200
    new_tokens = refreshed.json()
    assert new_tokens["refresh_token"] != login_tokens["refresh_token"]

    # Reusing rotated refresh token must fail
    reuse = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": login_tokens["refresh_token"]},
    )
    assert reuse.status_code == 401

    # Logout revokes new refresh token
    logout = client.post(
        "/api/v1/auth/logout",
        headers={"Authorization": f"Bearer {new_tokens['access_token']}"},
        json={"refresh_token": new_tokens["refresh_token"]},
    )
    assert logout.status_code == 204

    after_logout = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": new_tokens["refresh_token"]},
    )
    assert after_logout.status_code == 401
