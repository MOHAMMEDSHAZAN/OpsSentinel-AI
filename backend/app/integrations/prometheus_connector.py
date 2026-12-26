"""Authorized read-only Prometheus connector with allowlisted queries and SSRF protection."""

from __future__ import annotations

import time
from datetime import UTC, datetime

import httpx

from app.core.ssrf import SSRFValidationError, validate_monitoring_url

PROMETHEUS_QUERY_TEMPLATES: dict[str, dict[str, str]] = {
    "cpu_utilization": {
        "promql": '100 - (avg by (instance) (rate(node_cpu_seconds_total{mode="idle"}[5m])) * 100)',
        "unit": "percent",
        "category": "infrastructure",
    },
    "memory_utilization": {
        "promql": "(1 - (node_memory_MemAvailable_bytes / node_memory_MemTotal_bytes)) * 100",
        "unit": "percent",
        "category": "infrastructure",
    },
    "disk_usage": {
        "promql": (
            '(1 - (node_filesystem_avail_bytes{mountpoint="/"} '
            '/ node_filesystem_size_bytes{mountpoint="/"})) * 100'
        ),
        "unit": "percent",
        "category": "infrastructure",
    },
    "request_rate": {
        "promql": "sum(rate(http_requests_total[5m]))",
        "unit": "req/s",
        "category": "application",
    },
    "error_rate": {
        "promql": (
            'sum(rate(http_requests_total{status=~"5.."}[5m])) '
            '/ clamp_min(sum(rate(http_requests_total[5m])), 1) * 100'
        ),
        "unit": "percent",
        "category": "application",
    },
    "latency_p95": {
        "promql": "histogram_quantile(0.95, sum(rate(http_request_duration_seconds_bucket[5m])) by (le)) * 1000",
        "unit": "ms",
        "category": "application",
    },
    "service_availability": {
        "promql": "avg(up) * 100",
        "unit": "percent",
        "category": "availability",
    },
    "jvm_heap_used": {
        "promql": (
            'sum(jvm_memory_used_bytes{area="heap"}) '
            '/ clamp_min(sum(jvm_memory_max_bytes{area="heap"}), 1) * 100'
        ),
        "unit": "percent",
        "category": "jvm",
    },
    "postgres_connections": {
        "promql": "sum(pg_stat_activity_count)",
        "unit": "connections",
        "category": "database",
    },
}

MAX_PROM_RESPONSE_BYTES = 2 * 1024 * 1024  # 2 MB


def check_prometheus_connection(base_url: str, *, timeout_seconds: float = 4.0) -> dict:
    """Verify read-only connectivity to an authorized Prometheus server."""
    try:
        safe_url = validate_monitoring_url(base_url, is_demo_target=False).rstrip("/")
    except SSRFValidationError as exc:
        return {
            "status": "unavailable",
            "latency_ms": None,
            "detail": f"Blocked by SSRF protection: {exc}",
            "checked_at": datetime.now(UTC).isoformat(),
        }

    t0 = time.perf_counter()
    try:
        with httpx.Client(timeout=timeout_seconds, follow_redirects=False) as client:
            resp = client.get(f"{safe_url}/api/v1/status/buildinfo")
        latency_ms = round((time.perf_counter() - t0) * 1000, 2)
        if resp.status_code in {401, 403}:
            return {
                "status": "auth_failed",
                "latency_ms": latency_ms,
                "detail": f"Prometheus returned HTTP {resp.status_code}.",
                "checked_at": datetime.now(UTC).isoformat(),
            }
        if resp.status_code == 429:
            return {
                "status": "rate_limited",
                "latency_ms": latency_ms,
                "detail": "Prometheus endpoint rate limited.",
                "checked_at": datetime.now(UTC).isoformat(),
            }
        if resp.status_code >= 500:
            return {
                "status": "degraded",
                "latency_ms": latency_ms,
                "detail": f"Prometheus buildinfo returned HTTP {resp.status_code}.",
                "checked_at": datetime.now(UTC).isoformat(),
            }
        return {
            "status": "connected" if resp.status_code == 200 else "degraded",
            "latency_ms": latency_ms,
            "detail": f"Prometheus responded HTTP {resp.status_code}.",
            "checked_at": datetime.now(UTC).isoformat(),
        }
    except httpx.TimeoutException:
        return {
            "status": "unavailable",
            "latency_ms": round((time.perf_counter() - t0) * 1000, 2),
            "detail": "Prometheus health check timed out.",
            "checked_at": datetime.now(UTC).isoformat(),
        }
    except httpx.HTTPError as exc:
        return {
            "status": "unavailable",
            "latency_ms": round((time.perf_counter() - t0) * 1000, 2),
            "detail": f"Prometheus connection failed: {exc}",
            "checked_at": datetime.now(UTC).isoformat(),
        }


def query_prometheus_template(
    base_url: str,
    template_key: str,
    *,
    timeout_seconds: float = 5.0,
) -> dict:
    """Execute an allowlisted read-only PromQL instant query with response-size bounds."""
    if template_key not in PROMETHEUS_QUERY_TEMPLATES:
        raise ValueError(f"Unsupported Prometheus template '{template_key}'.")

    safe_url = validate_monitoring_url(base_url, is_demo_target=False).rstrip("/")
    meta = PROMETHEUS_QUERY_TEMPLATES[template_key]

    t0 = time.perf_counter()
    with httpx.Client(timeout=timeout_seconds, follow_redirects=False) as client:
        resp = client.get(f"{safe_url}/api/v1/query", params={"query": meta["promql"]})
    latency_ms = round((time.perf_counter() - t0) * 1000, 2)
    if len(resp.content) > MAX_PROM_RESPONSE_BYTES:
        raise ValueError("Prometheus response exceeded 2 MB safety limit.")
    resp.raise_for_status()
    payload = resp.json()
    return {
        "template": template_key,
        "category": meta["category"],
        "unit": meta["unit"],
        "promql": meta["promql"],
        "query_latency_ms": latency_ms,
        "status": payload.get("status", "unknown"),
        "result_count": len(payload.get("data", {}).get("result", [])),
        "data": payload.get("data", {}),
        "synced_at": datetime.now(UTC).isoformat(),
    }
