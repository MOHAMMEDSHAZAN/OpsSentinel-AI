"""Pydantic schemas for Phase 3 ML, Anomalies, Alerts, Incidents, RCA, and Knowledge Base."""

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class IncidentSeverity(StrEnum):
    P1 = "P1"
    P2 = "P2"
    P3 = "P3"
    P4 = "P4"


class IncidentStatus(StrEnum):
    DETECTED = "Detected"
    ACKNOWLEDGED = "Acknowledged"
    INVESTIGATING = "Investigating"
    MITIGATING = "Mitigating"
    RESOLVED = "Resolved"
    CLOSED = "Closed"


class ModelTrainRequest(BaseModel):
    service_name: str | None = None
    metric_name: str = Field(default="api_latency_ms")
    version: str = Field(default="v1", min_length=1, max_length=32)
    contamination: float = Field(default=0.1, ge=0.01, le=0.4)


class ModelVersionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    model_name: str
    version: str
    artifact_path: str | None
    feature_names_json: str
    training_samples: int
    precision: float | None
    recall: float | None
    f1_score: float | None
    pr_auc: float | None
    false_positive_rate: float | None
    detection_latency_ms: float | None
    is_active: bool
    created_at: datetime


class AnomalyDetectRequest(BaseModel):
    min_observations: int = Field(default=5, ge=3, le=100)
    cooldown_seconds: int = Field(default=120, ge=10, le=3600)
    z_threshold: float = Field(default=2.8, ge=1.5, le=10.0)
    auto_correlate: bool = True


class AnomalyResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    service_id: str | None
    service_name: str
    category: str
    metric_name: str
    observed_value: float
    expected_baseline: float
    anomaly_score: float
    severity: str
    model_version: str
    status: str
    supporting_evidence_json: str
    detected_at: datetime


class EarlyWarningResponse(BaseModel):
    service_name: str
    metric_name: str
    current_value: float
    slope_per_sample: float
    projected_value_next_5: float
    risk_level: str
    message: str


class AlertRuleCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    service_name: str = Field(min_length=1, max_length=120)
    metric_name: str = Field(min_length=1, max_length=80)
    threshold: float
    comparison: str = Field(default="gt", pattern="^(gt|lt)$")
    severity: IncidentSeverity = IncidentSeverity.P2
    cooldown_seconds: int = Field(default=300, ge=10, le=86400)


class AlertRuleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    name: str
    service_name: str
    metric_name: str
    threshold: float
    comparison: str
    severity: str
    cooldown_seconds: int
    is_enabled: bool
    created_at: datetime


class AlertResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    rule_id: str | None
    service_name: str
    title: str
    severity: str
    fingerprint: str
    status: str
    occurrence_count: int
    incident_id: str | None
    first_seen_at: datetime
    last_seen_at: datetime
    acknowledged_at: datetime | None


class IncidentCreateRequest(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(default="", max_length=2000)
    severity: IncidentSeverity = IncidentSeverity.P2
    affected_services: list[str] = Field(default_factory=list)


class IncidentUpdateRequest(BaseModel):
    status: IncidentStatus | None = None
    severity: IncidentSeverity | None = None
    assigned_to_user_id: str | None = None
    resolution_notes: str | None = Field(default=None, max_length=4000)


class IncidentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    title: str
    description: str
    severity: str
    status: str
    affected_services_json: str
    assigned_to_user_id: str | None
    fault_onset_at: datetime | None
    detected_at: datetime
    acknowledged_at: datetime | None
    resolved_at: datetime | None
    resolution_notes: str
    created_at: datetime
    updated_at: datetime


class IncidentCommentCreateRequest(BaseModel):
    body: str = Field(min_length=1, max_length=2000)


class IncidentCommentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    incident_id: str
    author_user_id: str | None
    body: str
    created_at: datetime


class IncidentEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    incident_id: str
    actor_user_id: str | None
    event_type: str
    message: str
    created_at: datetime


class RootCauseReportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    incident_id: str
    summary: str
    most_likely_root_cause: str
    confidence_label: str
    candidates_json: str
    affected_services_json: str
    blast_radius_json: str
    recommendations_json: str
    generated_at: datetime


class KnowledgeEntryCreateRequest(BaseModel):
    source_incident_id: str | None = None
    title: str = Field(min_length=3, max_length=200)
    service_name: str = Field(min_length=1, max_length=120)
    error_pattern: str = Field(min_length=2, max_length=1000)
    confirmed_root_cause: str = Field(min_length=2, max_length=2000)
    resolution_procedure: str = Field(min_length=2, max_length=4000)
    recovery_outcome: str = Field(default="resolved", max_length=64)


class KnowledgeEntryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    source_incident_id: str | None
    title: str
    service_name: str
    error_pattern: str
    confirmed_root_cause: str
    resolution_procedure: str
    recovery_outcome: str
    created_at: datetime
