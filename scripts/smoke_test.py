"""End-to-end in-process application smoke test across Phases 1-8."""

from __future__ import annotations

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.db.base import Base  # noqa: E402
from app.db.session import get_db  # noqa: E402
from app.main import create_app, seed_roles  # noqa: E402


def main() -> int:
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        seed_roles(db)

    def override_db():
        with SessionLocal() as db:
            yield db

    app = create_app()
    app.dependency_overrides[get_db] = override_db

    started = time.perf_counter()
    with TestClient(app) as client:
        assert client.get("/api/v1/health").status_code == 200
        assert client.get("/api/v1/ready").status_code == 200
        assert client.get("/metrics").status_code == 200

        reg = client.post(
            "/api/v1/auth/register",
            json={"email": "smoke@opssentinel.dev", "password": "SmokePassword!123", "full_name": "Smoke Tester"},
        )
        assert reg.status_code == 201
        tok = client.post(
            "/api/v1/auth/login",
            json={"email": "smoke@opssentinel.dev", "password": "SmokePassword!123"},
        ).json()["access_token"]
        headers = {"Authorization": f"Bearer {tok}"}

        org_id = client.post(
            "/api/v1/organizations",
            json={"name": "Smoke Org", "slug": "smoke-org"},
            headers=headers,
        ).json()["id"]

        svc_id = client.post(
            f"/api/v1/organizations/{org_id}/services",
            json={"name": "smoke-api", "service_type": "api", "environment": "development", "owner_team": "sre"},
            headers=headers,
        ).json()["id"]

        assert client.post(
            f"/api/v1/organizations/{org_id}/observability/demo/traffic",
            json={"requests": 5},
            headers=headers,
        ).status_code == 200

        assert client.post(
            f"/api/v1/organizations/{org_id}/reliability/incidents",
            json={
                "title": "Smoke Incident",
                "description": "Smoke verification",
                "severity": "P2",
                "affected_service_ids": [svc_id],
            },
            headers=headers,
        ).status_code in (200, 201)

        assert client.post(
            f"/api/v1/organizations/{org_id}/enterprise/assistant/ask",
            json={"question": "Summarize active incidents and service health."},
            headers=headers,
        ).status_code == 200

    elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
    print(f"Smoke test PASSED all core Phases 1-8 checks in {elapsed_ms} ms.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
