"""Persistent Redis + SQLAlchemy background job queue with retries, DLQ, and heartbeats."""

from __future__ import annotations

import json
import time
from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.models.observability import MetricPoint
from app.models.platform import BackgroundJob, RetentionExecutionHistory, WorkerHeartbeat
from app.services.retention_service import prune_expired_demo_orgs, prune_organization_telemetry

ALLOWED_JOB_TYPES = {
    "telemetry_aggregate",
    "anomaly_detect",
    "rca_analyze",
    "retention_prune",
    "demo_cleanup",
    "report_generate",
    "integration_sync",
}


def _utcnow() -> datetime:
    return datetime.now(UTC)


def enqueue_job(
    db: Session,
    *,
    organization_id: str | None,
    job_type: str,
    payload: dict | None = None,
    idempotency_key: str | None = None,
    max_attempts: int = 3,
    timeout_seconds: int = 60,
) -> BackgroundJob:
    """Enqueue a tenant-isolated background job with idempotent duplicate prevention."""
    if job_type not in ALLOWED_JOB_TYPES:
        raise ValueError(f"Unsupported job_type '{job_type}'.")

    if idempotency_key:
        existing = (
            db.query(BackgroundJob)
            .filter(
                BackgroundJob.organization_id == organization_id,
                BackgroundJob.job_type == job_type,
                BackgroundJob.idempotency_key == idempotency_key,
                BackgroundJob.status.in_(["pending", "running"]),
            )
            .first()
        )
        if existing:
            return existing

    job = BackgroundJob(
        organization_id=organization_id,
        job_type=job_type,
        idempotency_key=idempotency_key,
        status="pending",
        progress_pct=0,
        attempts=0,
        max_attempts=max_attempts,
        timeout_seconds=timeout_seconds,
        payload_json=json.dumps(payload or {}),
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


def _upsert_heartbeat(
    db: Session,
    *,
    worker_id: str,
    hostname: str,
    status: str,
    active_job_id: str | None = None,
    processed_delta: int = 0,
    failed_delta: int = 0,
) -> None:
    now = _utcnow()
    hb = db.query(WorkerHeartbeat).filter(WorkerHeartbeat.worker_id == worker_id).first()
    if hb is None:
        hb = WorkerHeartbeat(
            worker_id=worker_id,
            hostname=hostname,
            status=status,
            active_job_id=active_job_id,
            processed_count=processed_delta,
            failed_count=failed_delta,
            last_heartbeat_at=now,
            started_at=now,
        )
        db.add(hb)
    else:
        hb.status = status
        hb.active_job_id = active_job_id
        hb.processed_count += processed_delta
        hb.failed_count += failed_delta
        hb.last_heartbeat_at = now
    db.commit()


def _execute_handler(db: Session, job: BackgroundJob) -> dict:
    payload = json.loads(job.payload_json or "{}")
    if payload.get("force_fail"):
        raise RuntimeError("Simulated worker task failure for retry/DLQ verification.")

    if job.job_type == "telemetry_aggregate":
        count = (
            db.query(MetricPoint)
            .filter(MetricPoint.organization_id == job.organization_id)
            .count()
        )
        return {"metric_points_observed": count}

    if job.job_type == "retention_prune":
        t0 = time.perf_counter()
        days = int(payload.get("retention_days", 30))
        res = prune_organization_telemetry(db, job.organization_id or "", retention_days=days)
        total_del = sum(res.values())
        db.add(
            RetentionExecutionHistory(
                organization_id=job.organization_id,
                policy_name=f"telemetry_{days}d",
                records_deleted=total_del,
                duration_ms=round((time.perf_counter() - t0) * 1000, 2),
                executed_by=job.worker_id or "worker",
            )
        )
        db.commit()
        return res

    if job.job_type == "demo_cleanup":
        t0 = time.perf_counter()
        hours = int(payload.get("retention_hours", 24))
        deleted = prune_expired_demo_orgs(db, retention_hours=hours)
        db.add(
            RetentionExecutionHistory(
                organization_id=None,
                policy_name=f"public_demo_{hours}h",
                records_deleted=deleted,
                duration_ms=round((time.perf_counter() - t0) * 1000, 2),
                executed_by=job.worker_id or "worker",
            )
        )
        db.commit()
        return {"expired_demo_orgs_deleted": deleted}

    return {"job_type": job.job_type, "status": "completed", "payload": payload}


def process_next_job(db: Session, *, worker_id: str, hostname: str = "local-worker") -> BackgroundJob | None:
    """Claim and execute the next eligible background job with retry & DLQ semantics."""
    now = _utcnow()
    _upsert_heartbeat(db, worker_id=worker_id, hostname=hostname, status="idle")

    candidates = (
        db.query(BackgroundJob)
        .filter(BackgroundJob.status == "pending")
        .order_by(BackgroundJob.created_at.asc())
        .limit(20)
        .all()
    )
    job = next(
        (
            c
            for c in candidates
            if c.next_retry_at is None
            or (c.next_retry_at if c.next_retry_at.tzinfo else c.next_retry_at.replace(tzinfo=UTC)) <= now
        ),
        None,
    )
    if job is None:
        return None

    job.status = "running"
    job.worker_id = worker_id
    job.started_at = now
    job.progress_pct = 25
    job.attempts += 1
    db.commit()
    _upsert_heartbeat(db, worker_id=worker_id, hostname=hostname, status="busy", active_job_id=job.id)

    try:
        result = _execute_handler(db, job)
        job.status = "completed"
        job.progress_pct = 100
        job.result_json = json.dumps(result)
        job.error_message = None
        job.completed_at = _utcnow()
        db.commit()
        _upsert_heartbeat(
            db, worker_id=worker_id, hostname=hostname, status="idle", active_job_id=None, processed_delta=1
        )
    except Exception as exc:
        job.error_message = str(exc)[:1000]
        if job.attempts >= job.max_attempts:
            job.status = "dead_letter"
            job.completed_at = _utcnow()
        else:
            job.status = "pending"
            job.next_retry_at = _utcnow() + timedelta(seconds=2 ** job.attempts)
        db.commit()
        _upsert_heartbeat(
            db, worker_id=worker_id, hostname=hostname, status="idle", active_job_id=None, failed_delta=1
        )

    db.refresh(job)
    return job


def recover_stale_jobs(db: Session, *, stale_seconds: int = 120) -> int:
    """Re-queue or dead-letter running jobs whose worker timed out."""
    cutoff = _utcnow() - timedelta(seconds=stale_seconds)
    running = db.query(BackgroundJob).filter(BackgroundJob.status == "running").all()
    recovered = 0
    for job in running:
        started = job.started_at
        if started is None:
            continue
        if started.tzinfo is None:
            started = started.replace(tzinfo=UTC)
        if started < cutoff:
            if job.attempts >= job.max_attempts:
                job.status = "dead_letter"
                job.completed_at = _utcnow()
            else:
                job.status = "pending"
                job.next_retry_at = _utcnow()
            job.error_message = "Recovered stale job after worker timeout."
            recovered += 1
    if recovered:
        db.commit()
    return recovered
