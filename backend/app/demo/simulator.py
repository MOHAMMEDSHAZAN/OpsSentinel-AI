"""6 interconnected local demonstration microservices with OpenTelemetry & safe fault injection."""

from __future__ import annotations

import json
import random
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.core.redaction import compute_log_fingerprint, redact_sensitive_text
from app.core.telemetry import ACTIVE_FAULT_INJECTIONS, TELEMETRY_INGESTED_TOTAL, init_opentelemetry
from app.models.observability import LogEntry, MetricPoint, ServiceDependency, TraceSpan

DEMO_SERVICES: tuple[str, ...] = (
    "api-gateway",
    "user-service",
    "product-service",
    "order-service",
    "mock-payment-service",
    "notification-service",
)

# Topology edges exercised during simulated checkout/order requests
DEMO_TOPOLOGY: list[tuple[str, str, str]] = [
    ("api-gateway", "user-service", "http"),
    ("api-gateway", "product-service", "http"),
    ("api-gateway", "order-service", "http"),
    ("order-service", "mock-payment-service", "http"),
    ("order-service", "notification-service", "queue"),
    ("order-service", "postgres-demo", "database"),
]


@dataclass
class FaultRule:
    service_name: str
    fault_type: str
    latency_ms: float
    error_rate: float
    expires_at: datetime


class DemoFaultRegistry:
    """In-memory fault registry restricted strictly to DEMO_SERVICES with automatic TTL cleanup."""

    def __init__(self) -> None:
        self._faults: dict[str, FaultRule] = {}

    def _cleanup_expired(self) -> None:
        now = datetime.now(UTC)
        expired = [svc for svc, rule in self._faults.items() if rule.expires_at <= now]
        for svc in expired:
            del self._faults[svc]
        ACTIVE_FAULT_INJECTIONS.set(len(self._faults))

    def set_fault(
        self,
        service_name: str,
        fault_type: str,
        latency_ms: float = 650.0,
        error_rate: float = 0.75,
        ttl_seconds: int = 120,
    ) -> FaultRule:
        if service_name not in DEMO_SERVICES:
            raise ValueError(f"Fault injection is restricted to local demo services: {', '.join(DEMO_SERVICES)}")
        self._cleanup_expired()
        rule = FaultRule(
            service_name=service_name,
            fault_type=fault_type,
            latency_ms=latency_ms,
            error_rate=error_rate,
            expires_at=datetime.now(UTC) + timedelta(seconds=ttl_seconds),
        )
        self._faults[service_name] = rule
        ACTIVE_FAULT_INJECTIONS.set(len(self._faults))
        return rule

    def clear_fault(self, service_name: str) -> bool:
        self._cleanup_expired()
        removed = self._faults.pop(service_name, None) is not None
        ACTIVE_FAULT_INJECTIONS.set(len(self._faults))
        return removed

    def clear_all(self) -> None:
        self._faults.clear()
        ACTIVE_FAULT_INJECTIONS.set(0)

    def list_faults(self) -> list[FaultRule]:
        self._cleanup_expired()
        return list(self._faults.values())

    def get_fault(self, service_name: str) -> FaultRule | None:
        self._cleanup_expired()
        return self._faults.get(service_name)


fault_registry = DemoFaultRegistry()


def _upsert_dependency(
    db: Session,
    organization_id: str,
    source_service: str,
    target_service: str,
    dependency_type: str,
    is_inferred: bool = True,
) -> None:
    existing = (
        db.query(ServiceDependency)
        .filter(
            ServiceDependency.organization_id == organization_id,
            ServiceDependency.source_service == source_service,
            ServiceDependency.target_service == target_service,
        )
        .first()
    )
    now = datetime.now(UTC)
    if existing:
        existing.last_seen_at = now
    else:
        db.add(
            ServiceDependency(
                organization_id=organization_id,
                source_service=source_service,
                target_service=target_service,
                dependency_type=dependency_type,
                is_inferred=is_inferred,
                last_seen_at=now,
            )
        )


def simulate_demo_traffic(db: Session, organization_id: str, requests_count: int = 5) -> dict:
    """Execute simulated requests across the 6 interconnected demo microservices.

    Generates real OpenTelemetry-compatible trace spans, redacted logs, metrics,
    and automatically inferred service dependency edges.
    """
    tracer = init_opentelemetry("opssentinel-demo-mesh")
    trace_ids: list[str] = []
    errors_observed = 0
    metrics_recorded = 0
    logs_recorded = 0

    for _ in range(requests_count):
        with tracer.start_as_current_span("api-gateway.checkout") as otel_span:
            trace_id = secrets.token_hex(16)
            root_span_id = secrets.token_hex(8)
            otel_span.set_attribute("opssentinel.trace_id", trace_id)
            request_id = f"req-{secrets.token_hex(6)}"
            trace_ids.append(trace_id)

            root_failed = False
            total_ms = 0.0

            call_steps = [
                ("api-gateway", None, "POST /checkout", "http"),
                ("user-service", "api-gateway", "GET /users/validate", "http"),
                ("product-service", "api-gateway", "GET /products/inventory", "http"),
                ("order-service", "api-gateway", "POST /orders/create", "http"),
                ("mock-payment-service", "order-service", "POST /payments/authorize", "http"),
                ("notification-service", "order-service", "POST /notifications/send", "queue"),
            ]

            span_ids: dict[str, str] = {}
            for idx, (svc, parent_svc, op_name, dep_type) in enumerate(call_steps):
                span_id = root_span_id if idx == 0 else secrets.token_hex(8)
                span_ids[svc] = span_id
                parent_span_id = span_ids.get(parent_svc) if parent_svc else None

                if parent_svc:
                    _upsert_dependency(db, organization_id, parent_svc, svc, dep_type, is_inferred=True)

                rule = fault_registry.get_fault(svc)
                latency = round(random.uniform(12.0, 48.0), 2)
                status_code = 200
                is_error = False
                log_level = "INFO"
                raw_msg = f"{op_name} completed in {latency}ms"

                if rule:
                    if rule.fault_type == "latency":
                        latency = round(latency + rule.latency_ms, 2)
                        log_level = "WARNING"
                        raw_msg = f"High latency detected on {svc}: {latency}ms"
                    elif rule.fault_type == "unavailable":
                        status_code = 503
                        is_error = True
                        log_level = "CRITICAL"
                        raw_msg = f"Service {svc} unavailable (503) during {op_name}"
                    elif rule.fault_type == "db_failure":
                        status_code = 500
                        is_error = True
                        log_level = "ERROR"
                        raw_msg = f"Database connection timeout on {svc}; token=Bearer demo-secret-token-123"
                    elif rule.fault_type in {"http_error", "dependency_failure"}:
                        if random.random() <= rule.error_rate:
                            status_code = 500
                            is_error = True
                            log_level = "ERROR"
                            raw_msg = f"Upstream/HTTP 500 failure in {svc} for {op_name}"

                if is_error:
                    root_failed = True
                    errors_observed += 1

                total_ms += latency
                db.add(
                    TraceSpan(
                        organization_id=organization_id,
                        trace_id=trace_id,
                        span_id=span_id,
                        parent_span_id=parent_span_id,
                        service_name=svc,
                        operation_name=op_name,
                        status_code=status_code,
                        is_error=is_error,
                        duration_ms=latency,
                        attributes_json=json.dumps({"request_id": request_id, "demo": True}),
                    )
                )

                redacted_msg = redact_sensitive_text(raw_msg)
                db.add(
                    LogEntry(
                        organization_id=organization_id,
                        service_name=svc,
                        level=log_level,
                        message=redacted_msg,
                        trace_id=trace_id,
                        request_id=request_id,
                        fingerprint=compute_log_fingerprint(svc, log_level, redacted_msg),
                        metadata_json=json.dumps({"status_code": status_code, "demo": True}),
                    )
                )
                logs_recorded += 1

                for m_name, m_val, m_unit in (
                    ("api_latency_ms", latency, "ms"),
                    ("http_error_rate", 100.0 if is_error else 0.0, "percent"),
                    ("availability", 0.0 if status_code == 503 else 100.0, "percent"),
                ):
                    db.add(
                        MetricPoint(
                            organization_id=organization_id,
                            service_name=svc,
                            metric_name=m_name,
                            value=m_val,
                            unit=m_unit,
                            labels_json=json.dumps({"demo": True}),
                        )
                    )
                    metrics_recorded += 1

            # Also record order-service -> postgres-demo DB dependency
            _upsert_dependency(db, organization_id, "order-service", "postgres-demo", "database", is_inferred=True)
            db_rule = fault_registry.get_fault("order-service")
            db_ok = 0.0 if (db_rule and db_rule.fault_type == "db_failure") else 1.0
            db.add(
                MetricPoint(
                    organization_id=organization_id,
                    service_name="order-service",
                    metric_name="db_connected",
                    value=db_ok,
                    unit="bool",
                )
            )
            metrics_recorded += 1

            if root_failed:
                otel_span.set_attribute("error", True)
            otel_span.set_attribute("opssentinel.total_ms", total_ms)

    db.commit()
    TELEMETRY_INGESTED_TOTAL.labels(kind="metric").inc(metrics_recorded)
    TELEMETRY_INGESTED_TOTAL.labels(kind="log").inc(logs_recorded)
    TELEMETRY_INGESTED_TOTAL.labels(kind="trace").inc(len(trace_ids))

    return {
        "requests_executed": requests_count,
        "errors_observed": errors_observed,
        "trace_ids": trace_ids,
        "metrics_recorded": metrics_recorded,
        "logs_recorded": logs_recorded,
    }
