"""Service, monitoring target, and health check schemas."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ServiceCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    service_type: str = Field(default="backend", max_length=64)
    environment: str = Field(default="production", max_length=32)
    owner_team: str = Field(default="platform", max_length=120)
    description: str = Field(default="", max_length=500)


class ServiceUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    service_type: str | None = Field(default=None, max_length=64)
    environment: str | None = Field(default=None, max_length=32)
    owner_team: str | None = Field(default=None, max_length=120)
    is_monitoring_paused: bool | None = None
    description: str | None = Field(default=None, max_length=500)


class ServiceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    name: str
    service_type: str
    environment: str
    owner_team: str
    status: str
    is_monitoring_paused: bool
    description: str
    created_at: datetime
    updated_at: datetime


class MonitoringTargetCreateRequest(BaseModel):
    service_id: str
    name: str = Field(min_length=2, max_length=120)
    target_url: str = Field(min_length=8, max_length=512)
    is_demo_target: bool = False
    interval_seconds: int = Field(default=60, ge=10, le=3600)
    latency_threshold_ms: float = Field(default=500.0, ge=10.0, le=60000.0)


class MonitoringTargetResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    service_id: str
    name: str
    target_url: str
    is_demo_target: bool
    interval_seconds: int
    latency_threshold_ms: float
    is_paused: bool
    last_status: str
    last_latency_ms: float | None
    last_checked_at: datetime | None
    created_at: datetime


class HealthCheckResultResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    target_id: str
    status: str
    status_code: int | None
    latency_ms: float | None
    error_message: str | None
    checked_at: datetime
