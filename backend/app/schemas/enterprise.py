"""Pydantic schemas for Phase 7 FinOps, SLO/SLA, Notifications, AI Copilot, and Reports."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class CloudResourceCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    category: str = Field(default="vm", max_length=64)
    provider: str = Field(default="local_demo", max_length=32)
    region: str = Field(default="local", max_length=64)
    service_name: str = Field(min_length=1, max_length=120)
    allocated_cpu: float = Field(default=2.0, ge=0.1)
    allocated_memory_gb: float = Field(default=4.0, ge=0.25)
    storage_gb: float = Field(default=20.0, ge=1.0)
    avg_cpu_utilization: float = Field(default=10.0, ge=0.0, le=100.0)
    avg_memory_utilization: float = Field(default=15.0, ge=0.0, le=100.0)
    monthly_cost_cents: int = Field(default=0, ge=0)
    cost_source: str = Field(default="simulated", pattern="^(actual_billing|user_entered|estimated|simulated)$")
    environment: str = Field(default="demo", max_length=32)


class CloudResourceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    name: str
    category: str
    provider: str
    region: str
    service_name: str
    allocated_cpu: float
    allocated_memory_gb: float
    storage_gb: float
    avg_cpu_utilization: float
    avg_memory_utilization: float
    monthly_cost_cents: int
    cost_source: str
    environment: str
    status: str
    created_at: datetime


class BillingCsvImportRequest(BaseModel):
    csv_content: str = Field(min_length=10, max_length=500000)
    cost_source: str = Field(default="simulated", pattern="^(actual_billing|user_entered|estimated|simulated)$")


class BillingRecordResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    provider: str
    service_name: str
    region: str
    currency: str
    amount_cents: int
    usage_quantity: float
    cost_source: str
    billing_period: str
    recorded_at: datetime


class CloudBudgetCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    service_name: str | None = None
    monthly_limit_cents: int = Field(gt=0)


class SloCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    service_name: str = Field(min_length=1, max_length=120)
    sli_type: str = Field(default="availability", pattern="^(availability|latency_p95|error_rate)$")
    target_percentage: float = Field(default=99.9, gt=0.0, le=100.0)
    latency_threshold_ms: float | None = Field(default=None, gt=0.0)
    window_days: int = Field(default=30, ge=1, le=365)


class SlaCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    service_name: str = Field(min_length=1, max_length=120)
    contractual_target_percentage: float = Field(default=99.5, gt=0.0, le=100.0)
    evaluation_period_days: int = Field(default=30, ge=1, le=365)
    maintenance_exclusion_minutes: int = Field(default=60, ge=0)


class NotificationChannelCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    channel_type: str = Field(default="in_app", pattern="^(in_app|webhook|email|slack|teams)$")
    destination: str = Field(default="in_app", min_length=2, max_length=512)


class NotificationEmitRequest(BaseModel):
    category: str = Field(default="slo_violation", max_length=64)
    severity: str = Field(default="high", max_length=16)
    title: str = Field(min_length=2, max_length=200)
    message: str = Field(min_length=2, max_length=2000)


class AssistantAskRequest(BaseModel):
    question: str = Field(min_length=2, max_length=1000)
    conversation_id: str | None = None


class ReportScheduleCreateRequest(BaseModel):
    report_type: str = Field(default="executive_summary", max_length=64)
    frequency: str = Field(default="weekly", pattern="^(daily|weekly|monthly)$")
    timezone: str = Field(default="UTC", max_length=64)
    recipients: list[str] = Field(default_factory=list)
