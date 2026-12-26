"""Pydantic schemas for Phase 5 DevSecOps, SBOM, Security Gates, and Test Reliability."""

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class ScanType(StrEnum):
    SECRET = "secret"
    SAST = "sast"
    DEPENDENCY = "dependency"
    CONTAINER = "container"


class SecurityScanRequest(BaseModel):
    scan_type: ScanType
    target_path: str | None = Field(default="backend/app", max_length=255)
    inline_content: str | None = Field(default=None, max_length=200000)
    image_ref: str | None = Field(default=None, max_length=200)
    repository_id: str | None = None


class SecurityScanResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    repository_id: str | None
    scan_type: str
    scanner_name: str
    target_label: str
    status: str
    findings_count: int
    duration_ms: float
    error_message: str | None
    started_at: datetime
    completed_at: datetime | None


class SecurityFindingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    scan_id: str | None
    repository_id: str | None
    category: str
    severity: str
    status: str
    title: str
    description: str
    file_path: str | None
    line_number: int | None
    vulnerability_id: str | None
    package_name: str | None
    installed_version: str | None
    fixed_version: str | None
    fingerprint: str
    occurrence_count: int
    priority_score: float
    remediation: str
    assigned_to_user_id: str | None
    first_seen_at: datetime
    last_seen_at: datetime


class FindingUpdateRequest(BaseModel):
    status: str | None = None
    assigned_to_user_id: str | None = None


class FindingCommentRequest(BaseModel):
    body: str = Field(min_length=1, max_length=2000)


class SecurityExceptionCreateRequest(BaseModel):
    finding_id: str
    reason: str = Field(min_length=3, max_length=1000)
    expires_days: int = Field(default=14, ge=1, le=90)


class SecurityExceptionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    finding_id: str
    reason: str
    approved_by_user_id: str | None
    expires_at: datetime
    is_active: bool
    created_at: datetime


class SbomGenerateRequest(BaseModel):
    manifest_path: str = Field(default="backend/requirements.txt", max_length=255)
    sbom_format: str = Field(default="CycloneDX", pattern="^(CycloneDX|SPDX)$")
    repository_id: str | None = None
    commit_sha: str | None = Field(default=None, max_length=64)


class SbomDocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    repository_id: str | None
    commit_sha: str | None
    sbom_format: str
    component_count: int
    document_json: str
    generated_at: datetime


class SecurityPolicyUpdateRequest(BaseModel):
    block_on_critical: bool = True
    require_review_on_high: bool = True
    require_sbom: bool = False


class SecurityGateResultResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    deployment_id: str
    decision: str
    reasons_json: str
    evaluated_at: datetime


class JUnitIngestRequest(BaseModel):
    suite_name: str = Field(default="ci-tests", min_length=1, max_length=120)
    commit_sha: str | None = Field(default=None, max_length=64)
    environment: str = Field(default="ci", max_length=32)
    xml_payload: str = Field(min_length=10)


class TestRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    suite_name: str
    commit_sha: str | None
    environment: str
    total_tests: int
    passed_tests: int
    failed_tests: int
    skipped_tests: int
    duration_seconds: float
    created_at: datetime
