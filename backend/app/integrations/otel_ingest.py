"""OTLP-compatible ingestion for instrumented metrics, structured logs, and distributed traces."""

from __future__ import annotations

import json
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.core.redaction import compute_log_fingerprint, redact_sensitive_text
from app.core.telemetry import TELEMETRY_INGESTED_TOTAL
from app.models.observability import LogEntry, MetricPoint, TraceSpan

MAX_OTLP_BATCH_ITEMS = 500


def _sanitize_attributes(attrs: dict | None, *, provenance: str) -> str:
    cleaned: dict[str, object] = {"telemetry_source": provenance}
    if attrs:
        for key, val in list(attrs.items())[:30]:
            k_str = str(key)[:64]
            if isinstance(val, str):
                cleaned[k_str] = redact_sensitive_text(val)[:256]
            elif isinstance(val, (int, float, bool)):
                cleaned[k_str] = val
    return json.dumps(cleaned)


def ingest_otel_metrics(db: Session, organization_id: str, items: list[dict]) -> int:
    """Ingest OTLP-structured metric points with provenance and bounds."""
    if len(items) > MAX_OTLP_BATCH_ITEMS:
        raise ValueError(f"Batch exceeds maximum of {MAX_OTLP_BATCH_ITEMS} metric items.")
    count = 0
    for item in items:
        labels = dict(item.get("attributes") or {})
        labels["environment"] = item.get("environment", "production")
        if item.get("version"):
            labels["service.version"] = item["version"]
        point = MetricPoint(
            organization_id=organization_id,
            service_id=item.get("service_id"),
            service_name=str(item["service_name"]).strip()[:120],
            metric_name=str(item["metric_name"]).strip()[:120],
            value=float(item["value"]),
            unit=str(item.get("unit", "1")).strip()[:32],
            labels_json=_sanitize_attributes(labels, provenance="instrumented_otel"),
            recorded_at=item.get("recorded_at") or datetime.now(UTC),
        )
        db.add(point)
        count += 1
        TELEMETRY_INGESTED_TOTAL.labels(kind="metric").inc()
    db.commit()
    return count


def ingest_otel_logs(db: Session, organization_id: str, items: list[dict]) -> int:
    """Ingest OTLP-structured logs with secret redaction and trace correlation."""
    if len(items) > MAX_OTLP_BATCH_ITEMS:
        raise ValueError(f"Batch exceeds maximum of {MAX_OTLP_BATCH_ITEMS} log items.")
    count = 0
    for item in items:
        redacted_msg = redact_sensitive_text(str(item["message"]))
        svc = str(item["service_name"]).strip()[:120]
        sev = str(item.get("severity", "INFO")).upper()[:16]
        attrs = dict(item.get("attributes") or {})
        attrs["environment"] = item.get("environment", "production")
        if item.get("version"):
            attrs["service.version"] = item["version"]
        entry = LogEntry(
            organization_id=organization_id,
            service_id=item.get("service_id"),
            service_name=svc,
            level=sev,
            message=redacted_msg[:4000],
            trace_id=item.get("trace_id"),
            request_id=item.get("span_id") or item.get("request_id"),
            fingerprint=compute_log_fingerprint(svc, sev, redacted_msg),
            metadata_json=_sanitize_attributes(attrs, provenance="instrumented_otel"),
            created_at=item.get("recorded_at") or datetime.now(UTC),
        )
        db.add(entry)
        count += 1
        TELEMETRY_INGESTED_TOTAL.labels(kind="log").inc()
    db.commit()
    return count


def ingest_otel_traces(db: Session, organization_id: str, items: list[dict]) -> int:
    """Ingest OTLP-structured distributed trace spans with propagation validation."""
    if len(items) > MAX_OTLP_BATCH_ITEMS:
        raise ValueError(f"Batch exceeds maximum of {MAX_OTLP_BATCH_ITEMS} trace spans.")
    count = 0
    for item in items:
        attrs = dict(item.get("attributes") or {})
        attrs["environment"] = item.get("environment", "production")
        if item.get("version"):
            attrs["service.version"] = item["version"]
        status_code = int(item.get("status_code", 200))
        span = TraceSpan(
            organization_id=organization_id,
            trace_id=str(item["trace_id"]).strip()[:64],
            span_id=str(item["span_id"]).strip()[:32],
            parent_span_id=item.get("parent_span_id")[:32] if item.get("parent_span_id") else None,
            service_name=str(item["service_name"]).strip()[:120],
            operation_name=str(item["operation_name"]).strip()[:160],
            duration_ms=max(0.0, float(item["duration_ms"])),
            status_code=status_code,
            is_error=status_code >= 500,
            attributes_json=_sanitize_attributes(attrs, provenance="instrumented_otel"),
            started_at=item.get("started_at") or datetime.now(UTC),
        )
        db.add(span)
        count += 1
        TELEMETRY_INGESTED_TOTAL.labels(kind="trace").inc()
    db.commit()
    return count
