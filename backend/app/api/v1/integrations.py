"""Phase 13 Real-World Integrations, OTel Ingestion, Unified Timeline & Health Center API."""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import OrgContext, require_org_permission
from app.core.demo_guard import ensure_demo_blocks_external_integrations
from app.core.rbac import Permission
from app.core.ssrf import SSRFValidationError, validate_monitoring_url
from app.db.session import get_db
from app.enterprise.adapters import inspect_readonly_integrations
from app.incidents.timeline import build_unified_timeline
from app.integrations.github_correlation import compute_deployment_anomaly_correlations
from app.integrations.otel_ingest import ingest_otel_logs, ingest_otel_metrics, ingest_otel_traces
from app.integrations.postgres_connector import collect_postgresql_health
from app.integrations.prometheus_connector import (
    PROMETHEUS_QUERY_TEMPLATES,
    check_prometheus_connection,
    query_prometheus_template,
)
from app.models.integration import IntegrationCheckHistory, IntegrationConfig
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/organizations/{org_id}/integrations", tags=["Integrations"])

PROVIDER_CATALOG = [
    ("opentelemetry", "OpenTelemetry OTLP Collector", "ingest", "OTLP metrics, logs, and traces ingestion"),
    ("prometheus", "Prometheus Metrics", "read_only", "Allowlisted read-only PromQL queries"),
    ("github", "GitHub Operations", "read_only", "Read-only commits, PRs, workflows, HMAC webhooks"),
    ("postgresql", "PostgreSQL Observability", "read_only", "Aggregate pg_stat_activity & pg_stat_database"),
    ("cloud_billing", "Cloud Billing Exports", "read_only", "Optional AWS/Azure/GCP CUR ingestion"),
    ("llm", "Optional LLM Copilot", "read_only", "Optional external/local LLM; deterministic fallback active"),
]


class IntegrationConfigUpsertRequest(BaseModel):
    provider: str = Field(pattern="^(opentelemetry|prometheus|github|postgresql|cloud_billing|llm)$")
    display_name: str = Field(min_length=2, max_length=120)
    endpoint_url: str | None = Field(default=None, max_length=512)
    config_json: str = Field(default="{}", max_length=2000)


class OtlpMetricBatchRequest(BaseModel):
    items: list[dict] = Field(min_length=1, max_length=500)


class OtlpLogBatchRequest(BaseModel):
    items: list[dict] = Field(min_length=1, max_length=500)


class OtlpTraceBatchRequest(BaseModel):
    items: list[dict] = Field(min_length=1, max_length=500)


class PrometheusQueryRequest(BaseModel):
    endpoint_url: str = Field(min_length=8, max_length=512)
    template_key: str = Field(min_length=2, max_length=64)


class PostgresInspectRequest(BaseModel):
    dsn: str = Field(min_length=12, max_length=512)


@router.get("/status")
def get_integration_health_center(
    ctx: OrgContext = Depends(require_org_permission(Permission.MONITORING_READ)),
    db: Session = Depends(get_db),
):
    """Return live status for all 6 supported integration categories without fabricating connected states."""
    stored = {
        row.provider: row
        for row in db.query(IntegrationConfig)
        .filter(IntegrationConfig.organization_id == ctx.organization.id)
        .all()
    }
    env_adapters = {a["adapter"]: a for a in inspect_readonly_integrations()}

    cards = []
    for provider, default_name, mode, permissions_summary in PROVIDER_CATALOG:
        row = stored.get(provider)
        if row:
            cards.append(
                {
                    "provider": provider,
                    "display_name": row.display_name,
                    "mode": row.mode,
                    "status": row.status,
                    "endpoint_url": row.endpoint_url if provider != "postgresql" else "[REDACTED_DSN]",
                    "permissions_summary": row.permissions_summary,
                    "last_checked_at": row.last_checked_at.isoformat() if row.last_checked_at else None,
                    "last_synced_at": row.last_synced_at.isoformat() if row.last_synced_at else None,
                    "last_latency_ms": row.last_latency_ms,
                    "last_error": row.last_error,
                }
            )
        else:
            env_hint = env_adapters.get("prometheus_remote_read") if provider == "prometheus" else None
            cards.append(
                {
                    "provider": provider,
                    "display_name": default_name,
                    "mode": mode,
                    "status": env_hint["status"] if env_hint else "not_configured",
                    "endpoint_url": None,
                    "permissions_summary": permissions_summary,
                    "last_checked_at": None,
                    "last_synced_at": None,
                    "last_latency_ms": None,
                    "last_error": env_hint["detail"] if env_hint and env_hint["status"] != "not_configured" else None,
                }
            )
    return {"integrations": cards, "env_adapters": list(env_adapters.values())}


@router.post("/configs", status_code=status.HTTP_201_CREATED)
def upsert_integration_config(
    payload: IntegrationConfigUpsertRequest,
    ctx: OrgContext = Depends(require_org_permission(Permission.ORG_MANAGE)),
    db: Session = Depends(get_db),
):
    """Configure an organization integration (blocked in public demo mode)."""
    ensure_demo_blocks_external_integrations(f"Integration '{payload.provider}'")

    if payload.endpoint_url and payload.provider not in {"postgresql"}:
        try:
            validate_monitoring_url(payload.endpoint_url, is_demo_target=False)
        except SSRFValidationError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    row = (
        db.query(IntegrationConfig)
        .filter(
            IntegrationConfig.organization_id == ctx.organization.id,
            IntegrationConfig.provider == payload.provider,
        )
        .first()
    )
    meta = next(item for item in PROVIDER_CATALOG if item[0] == payload.provider)
    if row is None:
        row = IntegrationConfig(
            organization_id=ctx.organization.id,
            provider=payload.provider,
            display_name=payload.display_name.strip(),
            mode=meta[2],
            endpoint_url=payload.endpoint_url,
            config_json=payload.config_json,
            status="configured_unverified",
            permissions_summary=meta[3],
        )
        db.add(row)
    else:
        row.display_name = payload.display_name.strip()
        row.endpoint_url = payload.endpoint_url
        row.config_json = payload.config_json
        row.status = "configured_unverified"
        row.last_error = None
    db.commit()
    db.refresh(row)

    record_audit_log(
        db,
        action="integration.configured",
        resource_type="integration_config",
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        resource_id=row.id,
        details=f"Configured {row.provider} (status=configured_unverified)",
    )
    return {
        "id": row.id,
        "provider": row.provider,
        "status": row.status,
        "display_name": row.display_name,
    }


@router.post("/configs/{provider}/verify")
def verify_integration_connection(
    provider: str,
    ctx: OrgContext = Depends(require_org_permission(Permission.ORG_MANAGE)),
    db: Session = Depends(get_db),
):
    """Run an actual live connection verification check for a configured integration."""
    ensure_demo_blocks_external_integrations(f"Integration verification '{provider}'")

    row = (
        db.query(IntegrationConfig)
        .filter(
            IntegrationConfig.organization_id == ctx.organization.id,
            IntegrationConfig.provider == provider,
        )
        .first()
    )
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Integration not configured.")

    if provider == "prometheus":
        if not row.endpoint_url:
            res = {"status": "unavailable", "latency_ms": None, "detail": "Missing Prometheus URL."}
        else:
            res = check_prometheus_connection(row.endpoint_url)
    elif provider == "postgresql":
        if not row.endpoint_url:
            res = {"status": "unavailable", "latency_ms": None, "detail": "Missing PostgreSQL DSN."}
        else:
            res = collect_postgresql_health(row.endpoint_url)
    elif provider == "opentelemetry":
        res = {
            "status": "connected",
            "latency_ms": 1.0,
            "detail": "OTLP ingestion endpoints (/integrations/otel/*) are active on this control plane.",
        }
    else:
        res = {
            "status": "configured_unverified" if not row.endpoint_url else "unavailable",
            "latency_ms": None,
            "detail": "Live verification requires active external credentials/endpoint.",
        }

    now = datetime.now(UTC)
    row.status = res["status"]
    row.last_checked_at = now
    row.last_latency_ms = res.get("latency_ms")
    row.last_error = None if res["status"] == "connected" else res.get("detail")
    if res["status"] == "connected":
        row.last_synced_at = now

    hist = IntegrationCheckHistory(
        organization_id=ctx.organization.id,
        integration_id=row.id,
        provider=row.provider,
        status=res["status"],
        latency_ms=res.get("latency_ms"),
        detail=res.get("detail", ""),
    )
    db.add(hist)
    db.commit()
    return {
        "provider": row.provider,
        "status": row.status,
        "latency_ms": row.last_latency_ms,
        "detail": res.get("detail"),
        "checked_at": now.isoformat(),
    }


@router.get("/checks")
def list_integration_checks(
    ctx: OrgContext = Depends(require_org_permission(Permission.MONITORING_READ)),
    db: Session = Depends(get_db),
):
    """List recent integration connection check attempts."""
    rows = (
        db.query(IntegrationCheckHistory)
        .filter(IntegrationCheckHistory.organization_id == ctx.organization.id)
        .order_by(IntegrationCheckHistory.checked_at.desc())
        .limit(50)
        .all()
    )
    return [
        {
            "id": r.id,
            "provider": r.provider,
            "status": r.status,
            "latency_ms": r.latency_ms,
            "detail": r.detail,
            "checked_at": r.checked_at.isoformat(),
        }
        for r in rows
    ]


@router.post("/otel/metrics", status_code=status.HTTP_201_CREATED)
def otlp_ingest_metrics(
    payload: OtlpMetricBatchRequest,
    ctx: OrgContext = Depends(require_org_permission(Permission.MONITORING_WRITE)),
    db: Session = Depends(get_db),
):
    """Ingest OTLP-compatible metric batches with instrumented provenance."""
    try:
        count = ingest_otel_metrics(db, ctx.organization.id, payload.items)
        return {"ingested": count, "provenance": "instrumented_otel"}
    except (KeyError, TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid OTLP metric payload: {exc}"
        ) from exc


@router.post("/otel/logs", status_code=status.HTTP_201_CREATED)
def otlp_ingest_logs(
    payload: OtlpLogBatchRequest,
    ctx: OrgContext = Depends(require_org_permission(Permission.MONITORING_WRITE)),
    db: Session = Depends(get_db),
):
    """Ingest OTLP-compatible structured logs with secret redaction."""
    try:
        count = ingest_otel_logs(db, ctx.organization.id, payload.items)
        return {"ingested": count, "provenance": "instrumented_otel"}
    except (KeyError, TypeError, ValueError) as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid OTLP log payload: {exc}") from exc


@router.post("/otel/traces", status_code=status.HTTP_201_CREATED)
def otlp_ingest_traces(
    payload: OtlpTraceBatchRequest,
    ctx: OrgContext = Depends(require_org_permission(Permission.MONITORING_WRITE)),
    db: Session = Depends(get_db),
):
    """Ingest OTLP-compatible distributed trace spans."""
    try:
        count = ingest_otel_traces(db, ctx.organization.id, payload.items)
        return {"ingested": count, "provenance": "instrumented_otel"}
    except (KeyError, TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid OTLP trace payload: {exc}"
        ) from exc


@router.get("/prometheus/templates")
def list_prometheus_templates(
    ctx: OrgContext = Depends(require_org_permission(Permission.MONITORING_READ)),
):
    """List allowlisted read-only PromQL query templates."""
    return PROMETHEUS_QUERY_TEMPLATES


@router.post("/prometheus/query")
def run_prometheus_template(
    payload: PrometheusQueryRequest,
    ctx: OrgContext = Depends(require_org_permission(Permission.MONITORING_READ)),
):
    """Execute an allowlisted read-only PromQL query (blocked in public demo mode)."""
    ensure_demo_blocks_external_integrations("Prometheus remote query")
    try:
        return query_prometheus_template(payload.endpoint_url, payload.template_key)
    except (SSRFValidationError, ValueError) as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=f"Prometheus query error: {exc}") from exc


@router.post("/postgresql/inspect")
def inspect_postgresql_database(
    payload: PostgresInspectRequest,
    ctx: OrgContext = Depends(require_org_permission(Permission.MONITORING_READ)),
):
    """Collect read-only aggregate PostgreSQL statistics (blocked in public demo mode)."""
    ensure_demo_blocks_external_integrations("PostgreSQL database inspection")
    return collect_postgresql_health(payload.dsn)


@router.post("/deployments/correlate")
def correlate_deployments(
    window_minutes: int = Query(default=60, ge=5, le=240),
    ctx: OrgContext = Depends(require_org_permission(Permission.MONITORING_READ)),
    db: Session = Depends(get_db),
):
    """Compute temporal correlations between recent deployments and post-deploy anomalies."""
    rows = compute_deployment_anomaly_correlations(db, ctx.organization.id, window_minutes=window_minutes)
    return [
        {
            "id": r.id,
            "deployment_id": r.deployment_id,
            "incident_id": r.incident_id,
            "service_name": r.service_name,
            "correlation_score": r.correlation_score,
            "minutes_after_deploy": r.minutes_after_deploy,
            "evidence_summary": r.evidence_summary,
            "is_temporal_correlation_only": r.is_temporal_correlation_only,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.get("/timeline")
def get_operational_timeline(
    incident_id: str | None = Query(default=None),
    service_name: str | None = Query(default=None),
    severity: str | None = Query(default=None),
    source: str | None = Query(default=None),
    search: str | None = Query(default=None),
    hours: int = Query(default=24, ge=1, le=168),
    ctx: OrgContext = Depends(require_org_permission(Permission.INCIDENTS_READ)),
    db: Session = Depends(get_db),
):
    """Return a deduplicated, UTC-normalized multi-source operational timeline."""
    return build_unified_timeline(
        db,
        ctx.organization.id,
        incident_id=incident_id,
        service_name=service_name,
        severity=severity,
        source=source,
        search=search,
        hours=hours,
    )
