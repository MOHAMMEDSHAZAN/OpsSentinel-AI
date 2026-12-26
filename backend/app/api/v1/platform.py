"""Phase 14 Self-Observability, Background Job Queue & Retention Management API."""

from __future__ import annotations

import os
import time
from datetime import UTC, datetime

import psutil
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.deps import OrgContext, require_org_permission
from app.core.cache import enterprise_cache
from app.core.rbac import Permission
from app.db.session import get_db
from app.models.integration import IntegrationConfig
from app.models.observability import LogEntry, MetricPoint, TraceSpan
from app.models.platform import BackgroundJob, RetentionExecutionHistory, WorkerHeartbeat
from app.workers.queue import enqueue_job, process_next_job

router = APIRouter(prefix="/organizations/{org_id}/platform", tags=["Platform Self-Observability"])


class JobEnqueueRequest(BaseModel):
    job_type: str = Field(min_length=3, max_length=64)
    idempotency_key: str | None = Field(default=None, max_length=128)
    payload: dict = Field(default_factory=dict)


@router.get("/health-summary")
def get_platform_health_summary(
    ctx: OrgContext = Depends(require_org_permission(Permission.MONITORING_READ)),
    db: Session = Depends(get_db),
):
    """Return authorized platform self-observability metrics (DB, Redis, workers, storage, CPU/RAM)."""
    t0 = time.perf_counter()
    db_status = "healthy"
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_status = "unhealthy"
    db_latency_ms = round((time.perf_counter() - t0) * 1000, 2)

    cache_stats = enterprise_cache.stats()
    proc = psutil.Process()
    mem_mb = round(proc.memory_info().rss / (1024 * 1024), 2)
    cpu_pct = proc.cpu_percent(interval=None)

    workers = db.query(WorkerHeartbeat).order_by(WorkerHeartbeat.last_heartbeat_at.desc()).limit(20).all()
    org_id = ctx.organization.id

    pending_jobs = db.query(BackgroundJob).filter(
        BackgroundJob.organization_id == org_id, BackgroundJob.status == "pending"
    ).count()
    running_jobs = db.query(BackgroundJob).filter(
        BackgroundJob.organization_id == org_id, BackgroundJob.status == "running"
    ).count()
    failed_jobs = db.query(BackgroundJob).filter(
        BackgroundJob.organization_id == org_id, BackgroundJob.status.in_(["failed", "dead_letter"])
    ).count()

    storage = {
        "metrics_rows": db.query(MetricPoint).filter(MetricPoint.organization_id == org_id).count(),
        "logs_rows": db.query(LogEntry).filter(LogEntry.organization_id == org_id).count(),
        "trace_spans_rows": db.query(TraceSpan).filter(TraceSpan.organization_id == org_id).count(),
    }
    integrations = db.query(IntegrationConfig).filter(IntegrationConfig.organization_id == org_id).all()

    return {
        "database": {"status": db_status, "latency_ms": db_latency_ms},
        "cache": cache_stats,
        "process": {"memory_rss_mb": mem_mb, "cpu_percent": cpu_pct, "pid": os.getpid()},
        "queue": {
            "pending": pending_jobs,
            "running": running_jobs,
            "failed_or_dead_letter": failed_jobs,
        },
        "workers": [
            {
                "worker_id": w.worker_id,
                "hostname": w.hostname,
                "status": w.status,
                "processed_count": w.processed_count,
                "failed_count": w.failed_count,
                "last_heartbeat_at": w.last_heartbeat_at.isoformat(),
            }
            for w in workers
        ],
        "storage": storage,
        "integrations_configured": len(integrations),
        "integrations_connected": sum(1 for i in integrations if i.status == "connected"),
    }


@router.post("/jobs", status_code=status.HTTP_201_CREATED)
def submit_background_job(
    payload: JobEnqueueRequest,
    ctx: OrgContext = Depends(require_org_permission(Permission.MONITORING_WRITE)),
    db: Session = Depends(get_db),
):
    """Enqueue a tenant-scoped background job."""
    try:
        job = enqueue_job(
            db,
            organization_id=ctx.organization.id,
            job_type=payload.job_type,
            payload=payload.payload,
            idempotency_key=payload.idempotency_key,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return {
        "id": job.id,
        "job_type": job.job_type,
        "status": job.status,
        "progress_pct": job.progress_pct,
        "attempts": job.attempts,
        "idempotency_key": job.idempotency_key,
        "created_at": job.created_at.isoformat(),
    }


@router.get("/jobs")
def list_background_jobs(
    limit: int = Query(default=50, ge=1, le=200),
    ctx: OrgContext = Depends(require_org_permission(Permission.MONITORING_READ)),
    db: Session = Depends(get_db),
):
    """List background jobs for the organization."""
    jobs = (
        db.query(BackgroundJob)
        .filter(BackgroundJob.organization_id == ctx.organization.id)
        .order_by(BackgroundJob.created_at.desc())
        .limit(limit)
        .all()
    )
    return [
        {
            "id": j.id,
            "job_type": j.job_type,
            "status": j.status,
            "progress_pct": j.progress_pct,
            "attempts": j.attempts,
            "max_attempts": j.max_attempts,
            "error_message": j.error_message,
            "worker_id": j.worker_id,
            "created_at": j.created_at.isoformat(),
            "completed_at": j.completed_at.isoformat() if j.completed_at else None,
        }
        for j in jobs
    ]


@router.post("/jobs/process-next")
def trigger_worker_step(
    ctx: OrgContext = Depends(require_org_permission(Permission.MONITORING_WRITE)),
    db: Session = Depends(get_db),
):
    """Process the next pending job in-process (for local dev and smoke testing)."""
    job = process_next_job(db, worker_id=f"inline-{os.getpid()}", hostname="api-node")
    if job is None:
        return {"processed": False, "detail": "No eligible pending jobs."}
    return {"processed": True, "job_id": job.id, "status": job.status, "attempts": job.attempts}


@router.post("/jobs/{job_id}/cancel")
def cancel_background_job(
    job_id: str,
    ctx: OrgContext = Depends(require_org_permission(Permission.MONITORING_WRITE)),
    db: Session = Depends(get_db),
):
    """Cancel a pending background job."""
    job = (
        db.query(BackgroundJob)
        .filter(BackgroundJob.id == job_id, BackgroundJob.organization_id == ctx.organization.id)
        .first()
    )
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")
    if job.status not in {"pending"}:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only pending jobs can be cancelled.")
    job.status = "cancelled"
    job.completed_at = datetime.now(UTC)
    db.commit()
    return {"id": job.id, "status": job.status}


@router.post("/jobs/{job_id}/retry")
def retry_background_job(
    job_id: str,
    ctx: OrgContext = Depends(require_org_permission(Permission.MONITORING_WRITE)),
    db: Session = Depends(get_db),
):
    """Re-queue a failed or dead-letter job."""
    job = (
        db.query(BackgroundJob)
        .filter(BackgroundJob.id == job_id, BackgroundJob.organization_id == ctx.organization.id)
        .first()
    )
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")
    if job.status not in {"failed", "dead_letter", "cancelled"}:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Job is not in a retryable state.")
    job.status = "pending"
    job.attempts = 0
    job.next_retry_at = None
    job.error_message = None
    job.completed_at = None
    db.commit()
    return {"id": job.id, "status": job.status}


@router.get("/retention/history")
def list_retention_history(
    ctx: OrgContext = Depends(require_org_permission(Permission.MONITORING_READ)),
    db: Session = Depends(get_db),
):
    """List recent telemetry retention executions for the organization."""
    rows = (
        db.query(RetentionExecutionHistory)
        .filter(RetentionExecutionHistory.organization_id == ctx.organization.id)
        .order_by(RetentionExecutionHistory.executed_at.desc())
        .limit(30)
        .all()
    )
    return [
        {
            "id": r.id,
            "policy_name": r.policy_name,
            "records_deleted": r.records_deleted,
            "duration_ms": r.duration_ms,
            "executed_by": r.executed_by,
            "executed_at": r.executed_at.isoformat(),
        }
        for r in rows
    ]
