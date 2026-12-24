"""Pydantic schemas for Phase 6 Runbooks, Approvals, Safety Controls, and Remediation Requests."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class RunbookCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    description: str = Field(default="", max_length=1000)
    incident_category: str = Field(default="service_unavailable", max_length=64)
    supported_service_type: str = Field(default="backend", max_length=64)
    action_id: str = Field(min_length=2, max_length=64)
    risk_level: str = Field(default="Low", pattern="^(Low|Medium|High|Critical)$")
    expected_outcome: str = Field(default="Service returns to healthy state", max_length=500)
    verification_procedure: str = Field(default="Verify /health and error_rate == 0", max_length=500)
    timeout_seconds: int = Field(default=30, ge=5, le=300)


class RunbookVersionCreateRequest(BaseModel):
    expected_outcome: str = Field(min_length=2, max_length=500)
    verification_procedure: str = Field(min_length=2, max_length=500)
    timeout_seconds: int = Field(default=30, ge=5, le=300)


class RunbookResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    name: str
    description: str
    incident_category: str
    supported_service_type: str
    action_id: str
    risk_level: str
    is_active: bool
    is_archived: bool
    created_at: datetime


class RunbookVersionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    runbook_id: str
    version_number: int
    expected_outcome: str
    verification_procedure: str
    timeout_seconds: int
    approval_status: str
    is_immutable: bool
    approved_by_user_id: str | None
    created_at: datetime


class RemediationRequestCreate(BaseModel):
    incident_id: str | None = None
    runbook_id: str
    runbook_version_id: str
    target_service: str = Field(min_length=2, max_length=120)
    target_environment: str = Field(default="demo", pattern="^(demo|development|staging|production)$")
    parameters_json: str = Field(default="{}", max_length=4000)
    mode: str = Field(default="simulation", pattern="^(simulation|local_demo)$")


class RemediationDecisionRequest(BaseModel):
    decision: str = Field(pattern="^(approved|rejected)$")
    comment: str = Field(default="", max_length=1000)
    expires_minutes: int = Field(default=60, ge=1, le=1440)


class RemediationRequestResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    incident_id: str | None
    runbook_id: str
    runbook_version_id: str
    action_id: str
    target_service: str
    target_environment: str
    parameters_json: str
    mode: str
    status: str
    dry_run_fingerprint: str | None
    dry_run_report_json: str | None
    requested_by_user_id: str | None
    reviewer_user_id: str | None
    approval_comment: str
    approval_expires_at: datetime | None
    approved_at: datetime | None
    execution_attempts: int
    execution_result_json: str | None
    verification_outcome: str | None
    verification_evidence_json: str | None
    compensation_status: str | None
    created_at: datetime


class RecoveryPolicyUpdateRequest(BaseModel):
    allowed_environments: list[str] = Field(default_factory=lambda: ["demo", "development", "staging"])
    max_risk_level: str = Field(default="High", pattern="^(Low|Medium|High|Critical)$")
    require_separation_of_duties: bool = True
    max_attempts_per_target: int = Field(default=3, ge=1, le=10)
    cooldown_seconds: int = Field(default=60, ge=10, le=3600)


class EmergencyStopRequest(BaseModel):
    is_active: bool
    reason: str = Field(default="", max_length=500)
