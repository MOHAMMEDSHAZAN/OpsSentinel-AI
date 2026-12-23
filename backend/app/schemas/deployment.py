"""Pydantic schemas for Phase 4 GitHub integration, Webhooks, Deployments, Canary, Flags, and DORA."""

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class DeploymentEnvironment(StrEnum):
    DEVELOPMENT = "development"
    TESTING = "testing"
    STAGING = "staging"
    PRODUCTION = "production"


class GitHubIntegrationCreateRequest(BaseModel):
    installation_name: str = Field(min_length=2, max_length=120)
    account_login: str = Field(min_length=1, max_length=120)
    auth_mode: str = Field(default="local_demo", pattern="^(github_app|pat_readonly|local_demo)$")
    webhook_secret: str = Field(min_length=8, max_length=128)


class GitHubIntegrationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    installation_name: str
    account_login: str
    auth_mode: str
    is_connected: bool
    last_sync_at: datetime | None
    created_at: datetime


class RepositoryConnectRequest(BaseModel):
    integration_id: str
    full_name: str = Field(min_length=3, max_length=200, pattern=r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
    default_branch: str = Field(default="main", max_length=64)


class ConnectedRepositoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    integration_id: str
    full_name: str
    default_branch: str
    is_active: bool
    last_synced_at: datetime | None
    created_at: datetime


class WorkflowRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    repository_id: str
    external_run_id: str
    workflow_name: str
    branch: str
    commit_sha: str
    status: str
    conclusion: str | None
    source: str
    created_at: datetime


class WorkflowRunCreateRequest(BaseModel):
    repository_id: str
    workflow_name: str = Field(min_length=2, max_length=160)
    branch: str = Field(default="main", max_length=120)
    commit_sha: str = Field(min_length=7, max_length=64)
    conclusion: str = Field(default="success", pattern="^(success|failure|cancelled|neutral)$")


class DeploymentCreateRequest(BaseModel):
    repository_id: str | None = None
    service_name: str = Field(min_length=2, max_length=120)
    commit_sha: str = Field(min_length=7, max_length=64)
    branch: str = Field(default="main", max_length=120)
    release_version: str = Field(min_length=1, max_length=64)
    previous_version: str | None = Field(default="v1.0.0", max_length=64)
    environment: DeploymentEnvironment = DeploymentEnvironment.STAGING
    has_db_migration: bool = False
    has_config_change: bool = False
    commit_created_at: datetime | None = None


class DeploymentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    repository_id: str | None
    service_name: str
    commit_sha: str
    branch: str
    release_version: str
    previous_version: str | None
    author: str
    environment: str
    status: str
    source: str
    has_db_migration: bool
    has_config_change: bool
    risk_score: float | None
    risk_level: str | None
    validation_outcome: str | None
    health_outcome: str | None
    deployed_at: datetime | None
    completed_at: datetime | None
    created_at: datetime


class DeploymentRiskResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    deployment_id: str
    policy_version: str
    overall_score: float
    risk_level: str
    factors_json: str
    missing_signals_json: str
    recommended_action: str
    assessed_at: datetime


class ApprovalRequestCreate(BaseModel):
    requested_by_user_id: str | None = None


class ApprovalDecisionRequest(BaseModel):
    decision: str = Field(pattern="^(approved|rejected)$")
    comment: str = Field(default="", max_length=1000)


class DeploymentApprovalResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    deployment_id: str
    commit_sha: str
    requested_by_user_id: str | None
    reviewer_user_id: str | None
    status: str
    comment: str
    expires_at: datetime
    decided_at: datetime | None
    created_at: datetime


class CanaryStepRequest(BaseModel):
    candidate_error_rate: float = Field(default=0.01, ge=0.0, le=1.0)
    candidate_latency_ms: float = Field(default=45.0, ge=1.0, le=10000.0)
    min_requests: int = Field(default=20, ge=5, le=1000)


class CanaryExperimentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    deployment_id: str
    service_name: str
    stable_version: str
    candidate_version: str
    current_traffic_percent: int
    stages_json: str
    status: str
    stable_metrics_json: str
    candidate_metrics_json: str
    rollback_recommended: bool
    reason: str
    created_at: datetime
    updated_at: datetime


class FeatureFlagCreateRequest(BaseModel):
    key: str = Field(min_length=2, max_length=120, pattern=r"^[a-z0-9_.-]+$")
    environment: DeploymentEnvironment = DeploymentEnvironment.PRODUCTION
    is_enabled: bool = False
    rollout_percent: int = Field(default=0, ge=0, le=100)
    description: str = Field(default="", max_length=500)


class FeatureFlagUpdateRequest(BaseModel):
    is_enabled: bool | None = None
    rollout_percent: int | None = Field(default=None, ge=0, le=100)


class FeatureFlagResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    key: str
    environment: str
    is_enabled: bool
    rollout_percent: int
    description: str
    updated_by_user_id: str | None
    created_at: datetime
    updated_at: datetime
