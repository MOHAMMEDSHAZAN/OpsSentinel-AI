"""Reproducible API latency and throughput benchmark for OpsSentinel AI."""

from __future__ import annotations

import statistics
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


def percentile(values: list[float], pct: float) -> float:
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, int(round((pct / 100.0) * (len(ordered) - 1)))))
    return round(ordered[idx], 3)


def bench(client: TestClient, method: str, url: str, headers: dict[str, str] | None = None, iterations: int = 50):
    latencies_ms: list[float] = []
    t0 = time.perf_counter()
    for _ in range(iterations):
        s = time.perf_counter()
        res = client.request(method, url, headers=headers)
        assert res.status_code < 400, f"{method} {url} failed with {res.status_code}"
        latencies_ms.append((time.perf_counter() - s) * 1000.0)
    total_s = time.perf_counter() - t0
    return {
        "endpoint": f"{method} {url}",
        "iterations": iterations,
        "mean_ms": round(statistics.mean(latencies_ms), 3),
        "p50_ms": percentile(latencies_ms, 50),
        "p95_ms": percentile(latencies_ms, 95),
        "p99_ms": percentile(latencies_ms, 99),
        "rps": round(iterations / total_s, 1),
    }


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

    with TestClient(app) as client:
        client.post(
            "/api/v1/auth/register",
            json={"email": "bench@opssentinel.dev", "password": "BenchPassword!123", "full_name": "Benchmark"},
        )
        tok = client.post(
            "/api/v1/auth/login",
            json={"email": "bench@opssentinel.dev", "password": "BenchPassword!123"},
        ).json()["access_token"]
        headers = {"Authorization": f"Bearer {tok}"}
        org_id = client.post(
            "/api/v1/organizations",
            json={"name": "Bench Org", "slug": "bench-org"},
            headers=headers,
        ).json()["id"]

        results = [
            bench(client, "GET", "/api/v1/health", iterations=100),
            bench(client, "GET", "/api/v1/ready", iterations=100),
            bench(client, "GET", "/metrics", iterations=50),
            bench(client, "GET", f"/api/v1/organizations/{org_id}/services", headers=headers, iterations=50),
            bench(
                client, "GET", f"/api/v1/organizations/{org_id}/reliability/incidents", headers=headers, iterations=50
            ),
            bench(client, "GET", f"/api/v1/organizations/{org_id}/enterprise/slos", headers=headers, iterations=50),
        ]

    print("OpsSentinel AI Local In-Process Benchmark Results:")
    for row in results:
        print(
            f"- {row['endpoint']}: n={row['iterations']}, mean={row['mean_ms']}ms, "
            f"p50={row['p50_ms']}ms, p95={row['p95_ms']}ms, p99={row['p99_ms']}ms, rps={row['rps']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
