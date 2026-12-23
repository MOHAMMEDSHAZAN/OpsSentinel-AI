"""Phase 2 Observability API endpoints (tenant-isolated & RBAC-enforced)."""

from __future__ import annotations

import platform
from datetime import UTC, datetime, timedelta

import psutil
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import OrgContext, require_org_permission
from app.core.rbac import Permission
from app.core.redaction import compute_log_fingerprint, redact_sensitive_text
from app.core.telemetry import TELEMETRY_INGESTED_TOTAL
from app.db.session import get_db
from app.demo.simulator import DEMO_SERVICES, fault_registry, simulate_demo_traffic
from app.models.observability import (
    InfrastructureHost,
    LogEntry,
    MetricPoint,
    ServiceDependency,
    TraceSpan,
)
from app.schemas.observability import (
    DemoFaultRequest,
    DemoFaultStateResponse,
    DemoTrafficRequest,
    DemoTrafficResponse,
    DependencyCreateRequest,
    DependencyGraphResponse,
    InfrastructureHostResponse,
    LogEntryResponse,
    LogIngestRequest,
    MetricIngestRequest,
    MetricPointResponse,
    ServiceDependencyResponse,
    TraceSpanIngestRequest,
    TraceSpanResponse,
    TraceSummaryResponse,
)
from app.services.retention_service import prune_organization_telemetry

router = APIRouter(prefix="/organizations/{org_id}/observability", tags=["Observability"])


@router.post("/metrics", response_model=MetricPointResponse, status_code=status.HTTP_201_CREATED)
def ingest_metric(
    payload: MetricIngestRequest,
    ctx: OrgContext = Depends(require_org_permission(Permission.MONITORING_WRITE)),
    db: Session = Depends(get_db),
):
    """Ingest a real metric data point for the organization."""
    point = MetricPoint(
        organization_id=ctx.organization.id,
        service_id=payload.service_id,
        service_name=payload.service_name.strip(),
        metric_name=payload.metric_name.strip(),
        value=payload.value,
        unit=payload.unit.strip(),
        labels_json=payload.labels_json,
    )
    db.add(point)
    db.commit()
    db.refresh(point)
    TELEMETRY_INGESTED_TOTAL.labels(kind="metric").inc()
    return point


@router.get("/metrics", response_model=list[MetricPointResponse])
def query_metrics(
    service_name: str | None = Query(default=None),
    metric_name: str | None = Query(default=None),
    minutes: int = Query(default=1440, ge=1, le=43200),
    limit: int = Query(default=200, ge=1, le=1000),
    ctx: OrgContext = Depends(require_org_permission(Permission.MONITORING_READ)),
    db: Session = Depends(get_db),
):
    """Query historical metrics for the organization."""
    since = datetime.now(UTC) - timedelta(minutes=minutes)
    q = db.query(MetricPoint).filter(
        MetricPoint.organization_id == ctx.organization.id,
        MetricPoint.recorded_at >= since,
    )
    if service_name:
        q = q.filter(MetricPoint.service_name == service_name.strip())
    if metric_name:
        q = q.filter(MetricPoint.metric_name == metric_name.strip())
    return q.order_by(MetricPoint.recorded_at.desc()).limit(limit).all()


@router.post("/logs", response_model=LogEntryResponse, status_code=status.HTTP_201_CREATED)
def ingest_log(
    payload: LogIngestRequest,
    ctx: OrgContext = Depends(require_org_permission(Permission.MONITORING_WRITE)),
    db: Session = Depends(get_db),
):
    """Ingest a structured log entry with automatic secret redaction and fingerprinting."""
    redacted_msg = redact_sensitive_text(payload.message)
    fp = compute_log_fingerprint(payload.service_name, payload.level.value, redacted_msg)
    entry = LogEntry(
        organization_id=ctx.organization.id,
        service_id=payload.service_id,
        service_name=payload.service_name.strip(),
        level=payload.level.value,
        message=redacted_msg,
        trace_id=payload.trace_id,
        request_id=payload.request_id,
        fingerprint=fp,
        metadata_json=payload.metadata_json,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    TELEMETRY_INGESTED_TOTAL.labels(kind="log").inc()
    return entry


@router.get("/logs", response_model=list[LogEntryResponse])
def search_logs(
    service_name: str | None = Query(default=None),
    level: str | None = Query(default=None),
    trace_id: str | None = Query(default=None),
    request_id: str | None = Query(default=None),
    search: str | None = Query(default=None),
    deduplicate: bool = Query(default=False),
    limit: int = Query(default=100, ge=1, le=500),
    ctx: OrgContext = Depends(require_org_permission(Permission.MONITORING_READ)),
    db: Session = Depends(get_db),
):
    """Search and filter centralized logs with optional fingerprint deduplication."""
    q = db.query(LogEntry).filter(LogEntry.organization_id == ctx.organization.id)
    if service_name:
        q = q.filter(LogEntry.service_name == service_name.strip())
    if level:
        q = q.filter(LogEntry.level == level.upper().strip())
    if trace_id:
        q = q.filter(LogEntry.trace_id == trace_id.strip())
    if request_id:
        q = q.filter(LogEntry.request_id == request_id.strip())
    if search:
        q = q.filter(LogEntry.message.ilike(f"%{search.strip()}%"))

    rows = q.order_by(LogEntry.created_at.desc()).limit(limit).all()
    if not deduplicate:
        return rows

    seen: set[str] = set()
    unique_rows: list[LogEntry] = []
    for row in rows:
        if row.fingerprint not in seen:
            seen.add(row.fingerprint)
            unique_rows.append(row)
    return unique_rows


@router.post("/traces/spans", response_model=TraceSpanResponse, status_code=status.HTTP_201_CREATED)
def ingest_trace_span(
    payload: TraceSpanIngestRequest,
    ctx: OrgContext = Depends(require_org_permission(Permission.MONITORING_WRITE)),
    db: Session = Depends(get_db),
):
    """Ingest a distributed trace span and infer upstream->downstream service dependency."""
    span = TraceSpan(
        organization_id=ctx.organization.id,
        trace_id=payload.trace_id.strip(),
        span_id=payload.span_id.strip(),
        parent_span_id=payload.parent_span_id,
        service_name=payload.service_name.strip(),
        operation_name=payload.operation_name.strip(),
        status_code=payload.status_code,
        is_error=payload.is_error or payload.status_code >= 500,
        duration_ms=payload.duration_ms,
        attributes_json=payload.attributes_json,
    )
    db.add(span)

    if payload.parent_span_id:
        parent = (
            db.query(TraceSpan)
            .filter(
                TraceSpan.organization_id == ctx.organization.id,
                TraceSpan.trace_id == payload.trace_id.strip(),
                TraceSpan.span_id == payload.parent_span_id,
            )
            .first()
        )
        if parent and parent.service_name != span.service_name:
            existing_dep = (
                db.query(ServiceDependency)
                .filter(
                    ServiceDependency.organization_id == ctx.organization.id,
                    ServiceDependency.source_service == parent.service_name,
                    ServiceDependency.target_service == span.service_name,
                )
                .first()
            )
            if existing_dep:
                existing_dep.last_seen_at = datetime.now(UTC)
            else:
                db.add(
                    ServiceDependency(
                        organization_id=ctx.organization.id,
                        source_service=parent.service_name,
                        target_service=span.service_name,
                        dependency_type="http",
                        is_inferred=True,
                    )
                )

    db.commit()
    db.refresh(span)
    TELEMETRY_INGESTED_TOTAL.labels(kind="trace").inc()
    return span


@router.get("/traces", response_model=list[TraceSummaryResponse])
def list_traces(
    limit: int = Query(default=30, ge=1, le=100),
    ctx: OrgContext = Depends(require_org_permission(Permission.MONITORING_READ)),
    db: Session = Depends(get_db),
):
    """List recent distributed traces aggregated by trace_id."""
    spans = (
        db.query(TraceSpan)
        .filter(TraceSpan.organization_id == ctx.organization.id)
        .order_by(TraceSpan.started_at.desc())
        .limit(limit * 10)
        .all()
    )
    grouped: dict[str, list[TraceSpan]] = {}
    for s in spans:
        grouped.setdefault(s.trace_id, []).append(s)

    summaries: list[TraceSummaryResponse] = []
    for tid, trace_spans in list(grouped.items())[:limit]:
        root = next((s for s in trace_spans if not s.parent_span_id), trace_spans[-1])
        summaries.append(
            TraceSummaryResponse(
                trace_id=tid,
                root_service=root.service_name,
                root_operation=root.operation_name,
                span_count=len(trace_spans),
                total_duration_ms=round(sum(s.duration_ms for s in trace_spans), 2),
                has_errors=any(s.is_error for s in trace_spans),
                started_at=root.started_at,
            )
        )
    return summaries


@router.get("/traces/{trace_id}", response_model=list[TraceSpanResponse])
def get_trace_spans(
    trace_id: str,
    ctx: OrgContext = Depends(require_org_permission(Permission.MONITORING_READ)),
    db: Session = Depends(get_db),
):
    """Return all spans for a specific trace_id."""
    spans = (
        db.query(TraceSpan)
        .filter(TraceSpan.organization_id == ctx.organization.id, TraceSpan.trace_id == trace_id)
        .order_by(TraceSpan.started_at.asc())
        .all()
    )
    if not spans:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trace not found.")
    return spans


@router.get("/dependencies", response_model=DependencyGraphResponse)
def get_dependency_graph(
    ctx: OrgContext = Depends(require_org_permission(Permission.MONITORING_READ)),
    db: Session = Depends(get_db),
):
    """Return the service dependency graph (nodes + inferred/manual edges)."""
    edges = db.query(ServiceDependency).filter(ServiceDependency.organization_id == ctx.organization.id).all()
    nodes = sorted({e.source_service for e in edges} | {e.target_service for e in edges})
    return DependencyGraphResponse(
        nodes=nodes,
        edges=[ServiceDependencyResponse.model_validate(e) for e in edges],
    )


@router.post("/dependencies", response_model=ServiceDependencyResponse, status_code=status.HTTP_201_CREATED)
def add_manual_dependency(
    payload: DependencyCreateRequest,
    ctx: OrgContext = Depends(require_org_permission(Permission.SERVICES_WRITE)),
    db: Session = Depends(get_db),
):
    """Manually register a service dependency edge."""
    dep = ServiceDependency(
        organization_id=ctx.organization.id,
        source_service=payload.source_service.strip(),
        target_service=payload.target_service.strip(),
        dependency_type=payload.dependency_type.strip(),
        is_inferred=False,
    )
    db.add(dep)
    db.commit()
    db.refresh(dep)
    return dep


@router.post("/infrastructure/collect", response_model=InfrastructureHostResponse)
def collect_local_host_metrics(
    ctx: OrgContext = Depends(require_org_permission(Permission.MONITORING_CHECK)),
    db: Session = Depends(get_db),
):
    """Collect real CPU, memory, and disk utilization from the local host via psutil."""
    cpu = round(float(psutil.cpu_percent(interval=0.1)), 2)
    mem = round(float(psutil.virtual_memory().percent), 2)
    disk = round(float(psutil.disk_usage("/").percent), 2)
    hostname = platform.node() or "opssentinel-local"
    host_status = "degraded" if (cpu > 85 or mem > 90 or disk > 90) else "healthy"

    host = (
        db.query(InfrastructureHost)
        .filter(
            InfrastructureHost.organization_id == ctx.organization.id,
            InfrastructureHost.hostname == hostname,
        )
        .first()
    )
    now = datetime.now(UTC)
    if host:
        host.cpu_percent = cpu
        host.memory_percent = mem
        host.disk_percent = disk
        host.status = host_status
        host.last_heartbeat_at = now
    else:
        host = InfrastructureHost(
            organization_id=ctx.organization.id,
            hostname=hostname,
            host_type="local_node",
            cpu_percent=cpu,
            memory_percent=mem,
            disk_percent=disk,
            status=host_status,
            last_heartbeat_at=now,
        )
        db.add(host)

    for metric_name, val in (
        ("cpu_percent", cpu),
        ("memory_percent", mem),
        ("disk_percent", disk),
    ):
        db.add(
            MetricPoint(
                organization_id=ctx.organization.id,
                service_name=hostname,
                metric_name=metric_name,
                value=val,
                unit="percent",
            )
        )

    db.commit()
    db.refresh(host)
    return host


@router.get("/infrastructure", response_model=list[InfrastructureHostResponse])
def list_infrastructure_hosts(
    ctx: OrgContext = Depends(require_org_permission(Permission.MONITORING_READ)),
    db: Session = Depends(get_db),
):
    """List infrastructure host snapshots for the organization."""
    return (
        db.query(InfrastructureHost)
        .filter(InfrastructureHost.organization_id == ctx.organization.id)
        .order_by(InfrastructureHost.last_heartbeat_at.desc())
        .all()
    )


@router.get("/demo/services")
def list_demo_services(
    ctx: OrgContext = Depends(require_org_permission(Permission.MONITORING_READ)),
):
    """List the 6 interconnected local demonstration services and active faults."""
    return {
        "organization_id": ctx.organization.id,
        "demo_services": list(DEMO_SERVICES),
        "active_faults": [
            DemoFaultStateResponse(
                service_name=f.service_name,
                fault_type=f.fault_type,
                latency_ms=f.latency_ms,
                error_rate=f.error_rate,
                expires_at=f.expires_at,
            )
            for f in fault_registry.list_faults()
        ],
    }


@router.post("/demo/faults", response_model=DemoFaultStateResponse)
def inject_demo_fault(
    payload: DemoFaultRequest,
    ctx: OrgContext = Depends(require_org_permission(Permission.MONITORING_WRITE)),
):
    """Inject a safe, time-bounded fault into an explicitly registered local demo service."""
    try:
        rule = fault_registry.set_fault(
            service_name=payload.service_name,
            fault_type=payload.fault_type.value,
            latency_ms=payload.latency_ms,
            error_rate=payload.error_rate,
            ttl_seconds=payload.ttl_seconds,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    return DemoFaultStateResponse(
        service_name=rule.service_name,
        fault_type=rule.fault_type,
        latency_ms=rule.latency_ms,
        error_rate=rule.error_rate,
        expires_at=rule.expires_at,
    )


@router.delete("/demo/faults/{service_name}", status_code=status.HTTP_204_NO_CONTENT)
def clear_demo_fault(
    service_name: str,
    _: OrgContext = Depends(require_org_permission(Permission.MONITORING_WRITE)),
):
    """Clear an active fault injection on a local demo service."""
    fault_registry.clear_fault(service_name)
    return None


@router.post("/demo/traffic", response_model=DemoTrafficResponse)
def generate_demo_traffic(
    payload: DemoTrafficRequest,
    ctx: OrgContext = Depends(require_org_permission(Permission.MONITORING_CHECK)),
    db: Session = Depends(get_db),
):
    """Simulate real traffic across the 6 local demo services and record telemetry."""
    result = simulate_demo_traffic(db, ctx.organization.id, requests_count=payload.requests)
    return DemoTrafficResponse(**result)


@router.post("/retention/prune")
def prune_telemetry(
    retention_days: int = Query(default=30, ge=1, le=365),
    ctx: OrgContext = Depends(require_org_permission(Permission.ORG_MANAGE)),
    db: Session = Depends(get_db),
):
    """Prune telemetry older than retention_days for the organization."""
    return prune_organization_telemetry(db, ctx.organization.id, retention_days=retention_days)
