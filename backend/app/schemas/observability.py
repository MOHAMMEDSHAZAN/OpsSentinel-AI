"""Pydantic schemas for Phase 2 Observability and Demo Fault Injection."""

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class LogLevel(StrEnum):
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


class MetricIngestRequest(BaseModel):
    service_name: str = Field(min_length=1, max_length=120)
    service_id: str | None = None
    metric_name: str = Field(min_length=1, max_length=80)
    value: float
    unit: str = Field(default="count", max_length=32)
    labels_json: str = Field(default="{}", max_length=2000)


class MetricPointResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    service_id: str | None
    service_name: str
    metric_name: str
    value: float
    unit: str
    labels_json: str
    recorded_at: datetime


class LogIngestRequest(BaseModel):
    service_name: str = Field(min_length=1, max_length=120)
    service_id: str | None = None
    level: LogLevel = LogLevel.INFO
    message: str = Field(min_length=1, max_length=8000)
    trace_id: str | None = Field(default=None, max_length=64)
    request_id: str | None = Field(default=None, max_length=64)
    metadata_json: str = Field(default="{}", max_length=2000)


class LogEntryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    service_id: str | None
    service_name: str
    level: str
    message: str
    trace_id: str | None
    request_id: str | None
    fingerprint: str
    metadata_json: str
    created_at: datetime


class TraceSpanIngestRequest(BaseModel):
    trace_id: str = Field(min_length=8, max_length=64)
    span_id: str = Field(min_length=4, max_length=32)
    parent_span_id: str | None = Field(default=None, max_length=32)
    service_name: str = Field(min_length=1, max_length=120)
    operation_name: str = Field(min_length=1, max_length=160)
    status_code: int = Field(default=200, ge=100, le=599)
    is_error: bool = False
    duration_ms: float = Field(ge=0.0)
    attributes_json: str = Field(default="{}", max_length=2000)


class TraceSpanResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    trace_id: str
    span_id: str
    parent_span_id: str | None
    service_name: str
    operation_name: str
    status_code: int
    is_error: bool
    duration_ms: float
    attributes_json: str
    started_at: datetime


class TraceSummaryResponse(BaseModel):
    trace_id: str
    root_service: str
    root_operation: str
    span_count: int
    total_duration_ms: float
    has_errors: bool
    started_at: datetime


class DependencyCreateRequest(BaseModel):
    source_service: str = Field(min_length=1, max_length=120)
    target_service: str = Field(min_length=1, max_length=120)
    dependency_type: str = Field(default="http", max_length=32)


class ServiceDependencyResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    source_service: str
    target_service: str
    dependency_type: str
    is_inferred: bool
    last_seen_at: datetime


class DependencyGraphResponse(BaseModel):
    nodes: list[str]
    edges: list[ServiceDependencyResponse]


class InfrastructureHostResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    hostname: str
    host_type: str
    cpu_percent: float
    memory_percent: float
    disk_percent: float
    status: str
    last_heartbeat_at: datetime


class FaultType(StrEnum):
    LATENCY = "latency"
    HTTP_ERROR = "http_error"
    UNAVAILABLE = "unavailable"
    DB_FAILURE = "db_failure"
    DEPENDENCY_FAILURE = "dependency_failure"


class DemoFaultRequest(BaseModel):
    service_name: str
    fault_type: FaultType
    latency_ms: float = Field(default=650.0, ge=50.0, le=5000.0)
    error_rate: float = Field(default=0.75, ge=0.05, le=1.0)
    ttl_seconds: int = Field(default=120, ge=10, le=600)


class DemoFaultStateResponse(BaseModel):
    service_name: str
    fault_type: str
    latency_ms: float
    error_rate: float
    expires_at: datetime


class DemoTrafficRequest(BaseModel):
    requests: int = Field(default=5, ge=1, le=25)


class DemoTrafficResponse(BaseModel):
    requests_executed: int
    errors_observed: int
    trace_ids: list[str]
    metrics_recorded: int
    logs_recorded: int
