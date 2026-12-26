"""OpenTelemetry tracer and Prometheus metrics integration."""

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest

_TRACER_INITIALIZED = False


def init_opentelemetry(service_name: str = "opssentinel-backend") -> trace.Tracer:
    """Initialize OpenTelemetry TracerProvider once and return a Tracer."""
    global _TRACER_INITIALIZED
    if not _TRACER_INITIALIZED:
        resource = Resource.create({"service.name": service_name})
        provider = TracerProvider(resource=resource)
        trace.set_tracer_provider(provider)
        _TRACER_INITIALIZED = True
    return trace.get_tracer(service_name)


HTTP_REQUESTS_TOTAL = Counter(
    "opssentinel_http_requests_total",
    "Total HTTP requests handled by OpsSentinel API",
    ["method", "path", "status"],
)

HTTP_REQUEST_LATENCY_SECONDS = Histogram(
    "opssentinel_http_request_latency_seconds",
    "HTTP request latency in seconds",
    ["method", "path"],
)

TELEMETRY_INGESTED_TOTAL = Counter(
    "opssentinel_telemetry_ingested_total",
    "Total telemetry items ingested by type",
    ["kind"],
)

ACTIVE_FAULT_INJECTIONS = Gauge(
    "opssentinel_active_fault_injections",
    "Number of active controlled fault injections in demo services",
)


def prometheus_metrics_payload() -> tuple[bytes, str]:
    """Return Prometheus exposition payload and content-type."""
    return generate_latest(), CONTENT_TYPE_LATEST
