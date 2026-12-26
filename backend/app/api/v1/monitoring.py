"""Monitoring target and health check execution endpoints."""

import time
from datetime import UTC, datetime

import httpx
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import OrgContext, require_org_permission
from app.core.demo_guard import ensure_demo_allows_external_target
from app.core.rbac import Permission
from app.core.ssrf import SSRFValidationError, validate_monitoring_url
from app.db.session import get_db
from app.models.service import HealthCheckResult, MonitoringTarget, Service
from app.schemas.service import (
    HealthCheckResultResponse,
    MonitoringTargetCreateRequest,
    MonitoringTargetResponse,
)
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/organizations/{org_id}/monitoring-targets", tags=["Monitoring"])


@router.get("", response_model=list[MonitoringTargetResponse])
def list_targets(
    ctx: OrgContext = Depends(require_org_permission(Permission.MONITORING_READ)),
    db: Session = Depends(get_db),
):
    """List monitoring targets for the organization."""
    return (
        db.query(MonitoringTarget)
        .filter(MonitoringTarget.organization_id == ctx.organization.id)
        .order_by(MonitoringTarget.created_at.desc())
        .all()
    )


@router.post("", response_model=MonitoringTargetResponse, status_code=status.HTTP_201_CREATED)
def create_target(
    payload: MonitoringTargetCreateRequest,
    ctx: OrgContext = Depends(require_org_permission(Permission.MONITORING_WRITE)),
    db: Session = Depends(get_db),
):
    """Register a monitoring target after SSRF validation."""
    service = (
        db.query(Service)
        .filter(Service.id == payload.service_id, Service.organization_id == ctx.organization.id)
        .first()
    )
    if not service:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Service not found in organization.")

    ensure_demo_allows_external_target(payload.is_demo_target)

    try:
        validated_url = validate_monitoring_url(payload.target_url, is_demo_target=payload.is_demo_target)
    except SSRFValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    target = MonitoringTarget(
        organization_id=ctx.organization.id,
        service_id=service.id,
        name=payload.name.strip(),
        target_url=validated_url,
        is_demo_target=payload.is_demo_target,
        interval_seconds=payload.interval_seconds,
        latency_threshold_ms=payload.latency_threshold_ms,
    )
    db.add(target)
    db.commit()
    db.refresh(target)

    record_audit_log(
        db,
        action="monitoring_target.created",
        resource_type="monitoring_target",
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        resource_id=target.id,
        details=f"Registered target '{target.name}' -> {target.target_url}",
    )
    return target


@router.post("/{target_id}/pause", response_model=MonitoringTargetResponse)
def toggle_pause_target(
    target_id: str,
    ctx: OrgContext = Depends(require_org_permission(Permission.MONITORING_WRITE)),
    db: Session = Depends(get_db),
):
    """Pause or resume a monitoring target."""
    target = (
        db.query(MonitoringTarget)
        .filter(MonitoringTarget.id == target_id, MonitoringTarget.organization_id == ctx.organization.id)
        .first()
    )
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Monitoring target not found.")
    target.is_paused = not target.is_paused
    db.commit()
    db.refresh(target)
    return target


@router.post("/{target_id}/check", response_model=HealthCheckResultResponse)
def run_health_check(
    target_id: str,
    ctx: OrgContext = Depends(require_org_permission(Permission.MONITORING_CHECK)),
    db: Session = Depends(get_db),
):
    """Execute an immediate HTTP health check against an authorized monitoring target."""
    target = (
        db.query(MonitoringTarget)
        .filter(MonitoringTarget.id == target_id, MonitoringTarget.organization_id == ctx.organization.id)
        .first()
    )
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Monitoring target not found.")

    try:
        validate_monitoring_url(target.target_url, is_demo_target=target.is_demo_target)
    except SSRFValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    start = time.perf_counter()
    status_code = None
    error_message = None
    check_status = "unhealthy"

    try:
        with httpx.Client(timeout=5.0, follow_redirects=False) as client:
            resp = client.get(target.target_url)
            status_code = resp.status_code
            latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
            if 200 <= resp.status_code < 400:
                check_status = "degraded" if latency_ms > target.latency_threshold_ms else "healthy"
            else:
                check_status = "unhealthy"
    except httpx.HTTPError as exc:
        latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
        error_message = str(exc)[:300]

    now = datetime.now(UTC)
    result = HealthCheckResult(
        organization_id=ctx.organization.id,
        target_id=target.id,
        status=check_status,
        status_code=status_code,
        latency_ms=latency_ms,
        error_message=error_message,
        checked_at=now,
    )
    target.last_status = check_status
    target.last_latency_ms = latency_ms
    target.last_checked_at = now

    service = db.query(Service).filter(Service.id == target.service_id).first()
    if service:
        service.status = check_status

    db.add(result)
    db.commit()
    db.refresh(result)
    return result


@router.get("/{target_id}/history", response_model=list[HealthCheckResultResponse])
def get_check_history(
    target_id: str,
    ctx: OrgContext = Depends(require_org_permission(Permission.MONITORING_READ)),
    db: Session = Depends(get_db),
):
    """Return recent health check results for a monitoring target."""
    return (
        db.query(HealthCheckResult)
        .filter(
            HealthCheckResult.target_id == target_id,
            HealthCheckResult.organization_id == ctx.organization.id,
        )
        .order_by(HealthCheckResult.checked_at.desc())
        .limit(50)
        .all()
    )
