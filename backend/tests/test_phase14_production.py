"""Phase 14 tests: workers, retries/DLQ, caching, retention, fail-closed demo guard, and backup/restore."""

import sqlite3
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

from app.core.cache import EnterpriseCache
from app.core.demo_guard import SlidingWindowRateLimiter
from app.models.platform import BackgroundJob
from app.workers.queue import enqueue_job, process_next_job, recover_stale_jobs


def _setup_org(client, email: str, name: str):
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Phase14 Admin", "password": "StrongPassword123!"},
    )
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    org = client.post(
        "/api/v1/organizations",
        headers=headers,
        json={"name": name, "slug": name.lower().replace(" ", "-")},
    )
    assert org.status_code == 201
    return headers, org.json()["id"]


def test_background_jobs_idempotency_retry_dlq_and_platform_health(client):
    """Background jobs support idempotency, worker execution, DLQ, cancel/retry, and health summary."""
    headers, org_id = _setup_org(client, "p14_jobs@example.com", "P14 Jobs Org")

    # 1. Idempotent enqueue
    j1 = client.post(
        f"/api/v1/organizations/{org_id}/platform/jobs",
        headers=headers,
        json={"job_type": "telemetry_aggregate", "idempotency_key": "agg-key-1"},
    )
    j2 = client.post(
        f"/api/v1/organizations/{org_id}/platform/jobs",
        headers=headers,
        json={"job_type": "telemetry_aggregate", "idempotency_key": "agg-key-1"},
    )
    assert j1.status_code == 201
    assert j1.json()["id"] == j2.json()["id"]

    # 2. Process job via worker step endpoint
    step = client.post(f"/api/v1/organizations/{org_id}/platform/jobs/process-next", headers=headers)
    assert step.status_code == 200
    assert step.json()["processed"] is True
    assert step.json()["status"] == "completed"

    # 3. Cancel pending job & retry it
    j3 = client.post(
        f"/api/v1/organizations/{org_id}/platform/jobs",
        headers=headers,
        json={"job_type": "report_generate"},
    ).json()
    cancel_res = client.post(
        f"/api/v1/organizations/{org_id}/platform/jobs/{j3['id']}/cancel",
        headers=headers,
    )
    assert cancel_res.status_code == 200
    assert cancel_res.json()["status"] == "cancelled"

    retry_res = client.post(
        f"/api/v1/organizations/{org_id}/platform/jobs/{j3['id']}/retry",
        headers=headers,
    )
    assert retry_res.status_code == 200
    assert retry_res.json()["status"] == "pending"

    # 4. Retention job execution & history
    client.post(
        f"/api/v1/organizations/{org_id}/platform/jobs",
        headers=headers,
        json={"job_type": "retention_prune", "payload": {"retention_days": 30}},
    )
    # Process remaining pending jobs
    client.post(f"/api/v1/organizations/{org_id}/platform/jobs/process-next", headers=headers)
    client.post(f"/api/v1/organizations/{org_id}/platform/jobs/process-next", headers=headers)

    ret_hist = client.get(f"/api/v1/organizations/{org_id}/platform/retention/history", headers=headers)
    assert ret_hist.status_code == 200
    assert len(ret_hist.json()) >= 1

    # 5. Platform health summary exposes DB, cache, process, workers, and storage
    health = client.get(f"/api/v1/organizations/{org_id}/platform/health-summary", headers=headers)
    assert health.status_code == 200
    body = health.json()
    assert body["database"]["status"] == "healthy"
    assert body["process"]["memory_rss_mb"] > 0
    assert len(body["workers"]) >= 1


def test_worker_dlq_and_stale_recovery(tmp_path):
    """Failing jobs exhaust retries into dead_letter and stale running jobs are recovered."""
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    from app.db.base import Base

    engine = create_engine(f"sqlite:///{tmp_path / 'worker.db'}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    with SessionLocal() as db:
        enqueue_job(
            db,
            organization_id=None,
            job_type="telemetry_aggregate",
            payload={"force_fail": True},
            max_attempts=2,
        )
        first = process_next_job(db, worker_id="w1")
        assert first is not None and first.status == "pending" and first.attempts == 1

        # Clear backoff timestamp so second attempt runs immediately
        first.next_retry_at = datetime.now(UTC) - timedelta(seconds=1)
        db.commit()

        second = process_next_job(db, worker_id="w1")
        assert second is not None and second.status == "dead_letter" and second.attempts == 2

        # Stale running job recovery
        stale = BackgroundJob(
            organization_id=None,
            job_type="demo_cleanup",
            status="running",
            attempts=1,
            max_attempts=3,
            started_at=datetime.now(UTC) - timedelta(minutes=10),
        )
        db.add(stale)
        db.commit()
        assert recover_stale_jobs(db, stale_seconds=60) == 1
        db.refresh(stale)
        assert stale.status == "pending"
    engine.dispose()


def test_enterprise_cache_isolation_and_fail_closed_rate_limit(monkeypatch):
    """Cache enforces tenant isolation + stats; strict shared demo mode fails closed without Redis."""
    cache = EnterpriseCache()
    monkeypatch.setenv("REDIS_URL", "")

    calls = {"n": 0}

    def _load(val: str):
        calls["n"] += 1
        return {"org_val": val}

    assert cache.get_or_set("org-a", "slo", "list", lambda: _load("A")) == {"org_val": "A"}
    assert cache.get_or_set("org-a", "slo", "list", lambda: _load("A")) == {"org_val": "A"}
    assert cache.get_or_set("org-b", "slo", "list", lambda: _load("B")) == {"org_val": "B"}
    assert calls["n"] == 2
    assert cache.stats()["hits"] == 1
    assert cache.stats()["misses"] == 2

    cache.invalidate_org("org-a", "slo")
    assert cache.get_or_set("org-a", "slo", "list", lambda: _load("A2")) == {"org_val": "A2"}

    # Fail-closed shared demo state check when Redis unavailable
    monkeypatch.setenv("REQUIRE_SHARED_DEMO_STATE", "true")
    rl = SlidingWindowRateLimiter()
    assert rl.allow("1.2.3.4", 60) is False


def test_backup_and_isolated_restore_integrity(tmp_path):
    """SQLite backup + SHA-256 verification + isolated restore succeeds."""
    scripts_dir = Path(__file__).resolve().parents[2] / "scripts"
    sys.path.insert(0, str(scripts_dir))
    from backup_and_restore import backup_sqlite_with_checksum, verify_restore_isolated

    src_db = tmp_path / "source.db"
    with sqlite3.connect(str(src_db)) as conn:
        conn.execute("CREATE TABLE sample_events (id INTEGER PRIMARY KEY, msg TEXT)")
        conn.execute("INSERT INTO sample_events (msg) VALUES ('ok')")
        conn.commit()

    bfile, sha, _ = backup_sqlite_with_checksum(src_db, tmp_path / "backups")
    res = verify_restore_isolated(bfile, sha)
    assert res["integrity_check"] == "ok"
    assert res["sha256_verified"] is True
    assert res["tables_restored"] == 1
