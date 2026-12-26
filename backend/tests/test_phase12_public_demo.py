"""Phase 12 tests: public demo mode isolation, security guards, rate limiting, and retention."""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import get_settings
from app.core.demo_guard import demo_rate_limiter
from app.db.base import Base
from app.db.session import get_db
from app.main import create_app, seed_roles
from app.models.organization import Organization
from app.services.retention_service import prune_expired_demo_orgs


@pytest.fixture()
def public_demo_client(monkeypatch):
    """TestClient configured with PUBLIC_DEMO_MODE=true and a low rate limit."""
    monkeypatch.setenv("PUBLIC_DEMO_MODE", "true")
    monkeypatch.setenv("DEMO_RATE_LIMIT_PER_MINUTE", "25")
    get_settings.cache_clear()
    demo_rate_limiter.reset()

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    db = TestingSessionLocal()
    seed_roles(db)
    db.close()

    def override_get_db():
        session = TestingSessionLocal()
        try:
            yield session
        finally:
            session.close()

    app = create_app()
    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as tc:
        yield tc, TestingSessionLocal

    demo_rate_limiter.reset()
    get_settings.cache_clear()


def test_demo_session_disabled_by_default(client, monkeypatch):
    """POST /auth/demo-session must return 403 when PUBLIC_DEMO_MODE is false."""
    monkeypatch.setenv("PUBLIC_DEMO_MODE", "false")
    get_settings.cache_clear()
    try:
        health = client.get("/api/v1/health")
        assert health.status_code == 200
        assert health.json()["public_demo_mode"] is False

        resp = client.post("/api/v1/auth/demo-session")
        assert resp.status_code == 403
    finally:
        get_settings.cache_clear()


def test_public_demo_provisions_isolated_orgs_and_services(public_demo_client):
    """Each demo session gets its own isolated org and 4 demo services."""
    tc, _ = public_demo_client
    health = tc.get("/api/v1/health")
    assert health.status_code == 200
    assert health.json()["public_demo_mode"] is True

    s1 = tc.post("/api/v1/auth/demo-session")
    assert s1.status_code == 201
    token1 = s1.json()["access_token"]
    h1 = {"Authorization": f"Bearer {token1}"}

    s2 = tc.post("/api/v1/auth/demo-session")
    assert s2.status_code == 201
    token2 = s2.json()["access_token"]
    h2 = {"Authorization": f"Bearer {token2}"}

    orgs1 = tc.get("/api/v1/organizations", headers=h1).json()
    orgs2 = tc.get("/api/v1/organizations", headers=h2).json()
    assert len(orgs1) == 1
    assert len(orgs2) == 1
    assert orgs1[0]["id"] != orgs2[0]["id"]
    assert orgs1[0]["slug"].startswith("public-demo-")

    services1 = tc.get(f"/api/v1/organizations/{orgs1[0]['id']}/services", headers=h1)
    assert services1.status_code == 200
    names = {svc["name"] for svc in services1.json()}
    assert names == {"api-gateway", "order-service", "mock-payment-service", "postgres-primary"}

    # Cross-tenant isolation: user 2 cannot read user 1's demo org
    cross = tc.get(f"/api/v1/organizations/{orgs1[0]['id']}/services", headers=h2)
    assert cross.status_code == 403


def test_public_demo_blocks_external_targets_webhooks_and_prod_remediation(public_demo_client):
    """Public demo blocks external monitoring targets, outbound webhooks, and non-demo remediation."""
    tc, _ = public_demo_client
    sess = tc.post("/api/v1/auth/demo-session").json()
    headers = {"Authorization": f"Bearer {sess['access_token']}"}
    org_id = tc.get("/api/v1/organizations", headers=headers).json()[0]["id"]
    services = tc.get(f"/api/v1/organizations/{org_id}/services", headers=headers).json()
    svc_id = services[0]["id"]

    # External monitoring target blocked
    ext_target = tc.post(
        f"/api/v1/organizations/{org_id}/monitoring-targets",
        headers=headers,
        json={
            "service_id": svc_id,
            "name": "External Probe",
            "target_url": "https://example.com/health",
            "is_demo_target": False,
        },
    )
    assert ext_target.status_code == 403

    # Outbound webhook channel blocked
    webhook_ch = tc.post(
        f"/api/v1/organizations/{org_id}/enterprise/notifications/channels",
        headers=headers,
        json={
            "name": "External Slack",
            "channel_type": "webhook",
            "destination": "https://hooks.example.com/services/test",
        },
    )
    assert webhook_ch.status_code == 403

    # Non-demo remediation blocked
    rb = tc.post(
        f"/api/v1/organizations/{org_id}/remediation/runbooks",
        headers=headers,
        json={
            "name": "Reset Demo Fault",
            "description": "Safe demo fault reset",
            "incident_category": "latency",
            "supported_service_type": "backend",
            "action_id": "reset_demo_fault",
            "risk_level": "Low",
            "expected_outcome": "Fault cleared",
            "verification_procedure": "Check health",
        },
    )
    assert rb.status_code == 201
    rb_data = rb.json()

    rem_req = tc.post(
        f"/api/v1/organizations/{org_id}/remediation/requests",
        headers=headers,
        json={
            "runbook_id": rb_data["id"],
            "runbook_version_id": rb_data["versions"][0]["id"] if rb_data.get("versions") else "v1",
            "target_service": "order-service",
            "target_environment": "production",
            "mode": "simulation",
            "parameters_json": "{}",
        },
    )
    assert rem_req.status_code == 403


def test_public_demo_rate_limiter_returns_429(public_demo_client):
    """Requests exceeding DEMO_RATE_LIMIT_PER_MINUTE return HTTP 429."""
    tc, _ = public_demo_client
    statuses = [tc.post("/api/v1/auth/demo-session").status_code for _ in range(26)]
    assert 429 in statuses


def test_prune_expired_demo_orgs(public_demo_client):
    """Expired public-demo-% organizations are pruned while fresh or non-demo orgs remain."""
    _, SessionFactory = public_demo_client
    db = SessionFactory()
    try:
        old_demo = Organization(
            name="Expired Demo",
            slug="public-demo-expired01",
            created_at=datetime.now(UTC) - timedelta(hours=30),
        )
        fresh_demo = Organization(
            name="Fresh Demo",
            slug="public-demo-fresh0001",
            created_at=datetime.now(UTC) - timedelta(hours=2),
        )
        regular_org = Organization(
            name="Regular Org",
            slug="enterprise-prod-org",
            created_at=datetime.now(UTC) - timedelta(hours=100),
        )
        db.add_all([old_demo, fresh_demo, regular_org])
        db.commit()

        deleted = prune_expired_demo_orgs(db, retention_hours=24)
        assert deleted == 1
        remaining_slugs = {o.slug for o in db.query(Organization).all()}
        assert "public-demo-expired01" not in remaining_slugs
        assert "public-demo-fresh0001" in remaining_slugs
        assert "enterprise-prod-org" in remaining_slugs
    finally:
        db.close()


def test_public_demo_concurrent_provisioning_and_expired_token(monkeypatch, tmp_path):
    """Concurrent demo sessions stay isolated and expired JWTs are rejected."""
    from concurrent.futures import ThreadPoolExecutor

    import jwt

    monkeypatch.setenv("PUBLIC_DEMO_MODE", "true")
    monkeypatch.setenv("DEMO_RATE_LIMIT_PER_MINUTE", "60")
    get_settings.cache_clear()
    demo_rate_limiter.reset()

    db_file = tmp_path / "concurrent_demo.db"
    engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False, "timeout": 30},
    )
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = SessionLocal()
    seed_roles(db)
    db.close()

    def override_get_db():
        session = SessionLocal()
        try:
            yield session
        finally:
            session.close()

    app = create_app()
    app.dependency_overrides[get_db] = override_get_db

    def _provision(_idx: int):
        with TestClient(app) as worker_tc:
            res = worker_tc.post("/api/v1/auth/demo-session")
            assert res.status_code == 201
            token = res.json()["access_token"]
            orgs = worker_tc.get("/api/v1/organizations", headers={"Authorization": f"Bearer {token}"}).json()
            return orgs[0]["id"]

    try:
        with ThreadPoolExecutor(max_workers=4) as pool:
            org_ids = list(pool.map(_provision, range(4)))
        assert len(set(org_ids)) == 4

        settings = get_settings()
        expired_token = jwt.encode(
            {
                "sub": "expired-demo-user",
                "exp": datetime.now(UTC) - timedelta(minutes=5),
                "type": "access",
            },
            settings.SECRET_KEY,
            algorithm=settings.JWT_ALGORITHM,
        )
        with TestClient(app) as tc:
            resp = tc.get("/api/v1/organizations", headers={"Authorization": f"Bearer {expired_token}"})
            assert resp.status_code == 401
    finally:
        engine.dispose()
        demo_rate_limiter.reset()
        get_settings.cache_clear()
