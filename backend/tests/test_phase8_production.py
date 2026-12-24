"""Phase 8 production hardening, self-observability, security regression, and migration tests."""

from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect


def _register_and_login(client, email: str, full_name: str = "Phase8 Admin"):
    res = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "StrongPassword!123", "full_name": full_name},
    )
    assert res.status_code == 201, res.text
    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "StrongPassword!123"},
    )
    assert login.status_code == 200, login.text
    return login.json()["access_token"]


def _create_org(client, token: str, name: str, slug: str) -> str:
    res = client.post(
        "/api/v1/organizations",
        json={"name": name, "slug": slug},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert res.status_code == 201, res.text
    return res.json()["id"]


def test_self_observability_headers_and_probes(client):
    """Verify request ID propagation, security headers, health/ready probes, and Prometheus metrics."""
    health = client.get("/api/v1/health", headers={"X-Request-ID": "req-phase8-123"})
    assert health.status_code == 200
    assert health.json()["status"] == "ok"
    assert health.headers["X-Request-ID"] == "req-phase8-123"
    assert health.headers["X-Content-Type-Options"] == "nosniff"
    assert health.headers["X-Frame-Options"] == "DENY"
    assert health.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"

    ready = client.get("/api/v1/ready")
    assert ready.status_code == 200
    assert ready.json() == {"status": "ready", "database": "connected"}
    assert "X-Request-ID" in ready.headers

    metrics = client.get("/metrics")
    assert metrics.status_code == 200
    assert "opssentinel_http_requests_total" in metrics.text
    assert "opssentinel_http_request_latency_seconds" in metrics.text


def test_security_regression_controls(client):
    """Verify JWT tampering rejection, cross-tenant isolation, SSRF defense, and XXE XML rejection."""
    # 1. Tampered JWT rejected
    bad_jwt = client.get("/api/v1/auth/me", headers={"Authorization": "Bearer invalid.jwt.token"})
    assert bad_jwt.status_code == 401

    # 2. Cross-tenant isolation across organizations
    token_a = _register_and_login(client, "tenant_a_p8@opssentinel.dev", "Tenant A")
    token_b = _register_and_login(client, "tenant_b_p8@opssentinel.dev", "Tenant B")
    org_a = _create_org(client, token_a, "Org Alpha P8", "org-alpha-p8")
    _create_org(client, token_b, "Org Beta P8", "org-beta-p8")

    cross_access = client.get(
        f"/api/v1/organizations/{org_a}/services",
        headers={"Authorization": f"Bearer {token_b}"},
    )
    assert cross_access.status_code in (403, 404)

    # 3. SSRF private-IP target blocked for external monitoring targets
    svc_res = client.post(
        f"/api/v1/organizations/{org_a}/services",
        json={"name": "edge-gw", "service_type": "api", "environment": "production", "owner_team": "platform"},
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert svc_res.status_code == 201, svc_res.text
    svc_id = svc_res.json()["id"]
    ssrf_res = client.post(
        f"/api/v1/organizations/{org_a}/monitoring-targets",
        json={
            "service_id": svc_id,
            "name": "Metadata Probe",
            "target_url": "http://169.254.169.254/latest/meta-data/",
            "is_demo_target": False,
            "interval_seconds": 60,
        },
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert ssrf_res.status_code == 400

    # 4. XML XXE payload rejected by JUnit test ingestion
    xxe_payload = (
        '<?xml version="1.0"?>'
        '<!DOCTYPE foo [<!ENTITY xxe SYSTEM "file:///etc/passwd">]>'
        '<testsuite name="xxe" tests="1"><testcase name="&xxe;"/></testsuite>'
    )
    xxe_res = client.post(
        f"/api/v1/organizations/{org_a}/devsecops/tests/junit",
        json={"xml_payload": xxe_payload, "suite_name": "xxe-suite"},
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert xxe_res.status_code == 400


def test_alembic_upgrade_head_on_clean_database(tmp_path, monkeypatch):
    """Verify Alembic migrations create the complete schema cleanly on a fresh database."""
    db_file = tmp_path / "alembic_clean_test.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    monkeypatch.setenv("DATABASE_URL", db_url)

    backend_dir = Path(__file__).resolve().parents[1]
    alembic_ini = backend_dir / "alembic.ini"
    cfg = Config(str(alembic_ini))
    cfg.set_main_option("script_location", str(backend_dir / "migrations"))
    cfg.set_main_option("sqlalchemy.url", db_url)

    command.upgrade(cfg, "head")

    engine = create_engine(db_url)
    tables = set(inspect(engine).get_table_names())
    engine.dispose()

    import app.models  # noqa: F401
    from app.db.base import Base

    expected_tables = set(Base.metadata.tables.keys()) | {"alembic_version"}
    missing = expected_tables - tables
    assert not missing, f"Missing migrated tables: {missing}"
    assert len(tables) >= 40
