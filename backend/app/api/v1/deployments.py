"""Phase 4 Deployment Safety, GitHub Integration, Webhooks, Canary, Feature Flags & DORA APIs."""

from __future__ import annotations

import json
import secrets
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import OrgContext, require_org_permission
from app.core.rbac import Permission
from app.core.security import hash_token
from app.db.session import get_db
from app.deployments.canary_and_health import (
    build_rollback_recommendation,
    compute_dora_metrics,
    correlate_deployments_to_incident,
    run_canary_step,
    verify_post_deployment_health,
)
from app.deployments.github_service import process_github_webhook
from app.deployments.risk_engine import (
    assess_deployment_risk,
    request_and_decide_approval,
    validate_deployment_transition,
    validate_pre_deployment,
)
from app.models.deployment import (
    CanaryExperiment,
    ConnectedRepository,
    Deployment,
    DeploymentApproval,
    DeploymentRiskAssessment,
    FeatureFlag,
    FeatureFlagEvent,
    GitHubIntegration,
    WebhookDelivery,
    WorkflowRunRecord,
)
from app.models.reliability import Incident
from app.schemas.deployment import (
    ApprovalDecisionRequest,
    CanaryExperimentResponse,
    CanaryStepRequest,
    ConnectedRepositoryResponse,
    DeploymentApprovalResponse,
    DeploymentCreateRequest,
    DeploymentResponse,
    DeploymentRiskResponse,
    FeatureFlagCreateRequest,
    FeatureFlagResponse,
    FeatureFlagUpdateRequest,
    GitHubIntegrationCreateRequest,
    GitHubIntegrationResponse,
    RepositoryConnectRequest,
    WorkflowRunCreateRequest,
    WorkflowRunResponse,
)
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/organizations/{org_id}/delivery", tags=["Deployment Safety & GitHub"])

# In-memory dev-only webhook secret cache keyed by org_id (paired with SHA-256 hash in DB)
_DEV_WEBHOOK_SECRETS: dict[str, str] = {}


@router.post("/github/integrations", response_model=GitHubIntegrationResponse, status_code=status.HTTP_201_CREATED)
def create_github_integration(
    payload: GitHubIntegrationCreateRequest,
    ctx: OrgContext = Depends(require_org_permission(Permission.ORG_MANAGE)),
    db: Session = Depends(get_db),
):
    from app.core.demo_guard import ensure_demo_blocks_external_integrations

    ensure_demo_blocks_external_integrations("GitHub integration")
    integration = GitHubIntegration(
        organization_id=ctx.organization.id,
        installation_name=payload.installation_name.strip(),
        account_login=payload.account_login.strip(),
        auth_mode=payload.auth_mode,
        webhook_secret_hash=hash_token(payload.webhook_secret),
        is_connected=True,
    )
    _DEV_WEBHOOK_SECRETS[ctx.organization.id] = payload.webhook_secret
    db.add(integration)
    db.commit()
    db.refresh(integration)
    record_audit_log(
        db,
        action="github.integration_created",
        resource_type="github_integration",
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        resource_id=integration.id,
        details=f"Connected GitHub account {integration.account_login} ({integration.auth_mode})",
    )
    return integration


@router.get("/github/integrations", response_model=list[GitHubIntegrationResponse])
def list_github_integrations(
    ctx: OrgContext = Depends(require_org_permission(Permission.SERVICES_READ)),
    db: Session = Depends(get_db),
):
    return (
        db.query(GitHubIntegration)
        .filter(GitHubIntegration.organization_id == ctx.organization.id)
        .order_by(GitHubIntegration.created_at.desc())
        .all()
    )


@router.post("/github/repositories", response_model=ConnectedRepositoryResponse, status_code=status.HTTP_201_CREATED)
def connect_repository(
    payload: RepositoryConnectRequest,
    ctx: OrgContext = Depends(require_org_permission(Permission.SERVICES_WRITE)),
    db: Session = Depends(get_db),
):
    integration = (
        db.query(GitHubIntegration)
        .filter(
            GitHubIntegration.id == payload.integration_id,
            GitHubIntegration.organization_id == ctx.organization.id,
        )
        .first()
    )
    if not integration:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="GitHub integration not found.")

    repo = ConnectedRepository(
        organization_id=ctx.organization.id,
        integration_id=integration.id,
        full_name=payload.full_name.strip(),
        default_branch=payload.default_branch.strip(),
    )
    db.add(repo)
    db.commit()
    db.refresh(repo)
    return repo


@router.get("/github/repositories", response_model=list[ConnectedRepositoryResponse])
def list_repositories(
    ctx: OrgContext = Depends(require_org_permission(Permission.SERVICES_READ)),
    db: Session = Depends(get_db),
):
    return (
        db.query(ConnectedRepository)
        .filter(ConnectedRepository.organization_id == ctx.organization.id)
        .order_by(ConnectedRepository.created_at.desc())
        .all()
    )


@router.post("/webhooks/github")
async def receive_github_webhook(
    org_id: str,
    request: Request,
    x_github_event: str = Header(default="push"),
    x_github_delivery: str = Header(...),
    x_hub_signature_256: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    """Receive signed GitHub webhook events with constant-time HMAC-SHA256 verification & deduplication."""
    raw_body = await request.body()
    secret = _DEV_WEBHOOK_SECRETS.get(org_id)
    if not secret:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="GitHub webhook secret not configured.")

    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid JSON payload.") from exc

    try:
        delivery, outcome = process_github_webhook(
            db,
            organization_id=org_id,
            delivery_id=x_github_delivery,
            event_type=x_github_event,
            raw_body=raw_body,
            signature_header=x_hub_signature_256,
            payload=payload,
            webhook_secret=secret,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_413_CONTENT_TOO_LARGE, detail=str(exc)) from exc

    if outcome == "invalid_signature":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid webhook signature.")
    if outcome == "unauthorized_repository":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Repository is not authorized.")

    return {"delivery_id": delivery.delivery_id, "outcome": outcome, "event_type": delivery.event_type}


@router.get("/webhooks/deliveries")
def list_webhook_deliveries(
    ctx: OrgContext = Depends(require_org_permission(Permission.AUDIT_READ)),
    db: Session = Depends(get_db),
):
    return (
        db.query(WebhookDelivery)
        .filter(WebhookDelivery.organization_id == ctx.organization.id)
        .order_by(WebhookDelivery.received_at.desc())
        .limit(50)
        .all()
    )


@router.post("/workflows", response_model=WorkflowRunResponse, status_code=status.HTTP_201_CREATED)
def record_local_workflow_run(
    payload: WorkflowRunCreateRequest,
    ctx: OrgContext = Depends(require_org_permission(Permission.SERVICES_WRITE)),
    db: Session = Depends(get_db),
):
    repo = (
        db.query(ConnectedRepository)
        .filter(
            ConnectedRepository.id == payload.repository_id,
            ConnectedRepository.organization_id == ctx.organization.id,
        )
        .first()
    )
    if not repo:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Repository not found.")

    run = WorkflowRunRecord(
        organization_id=ctx.organization.id,
        repository_id=repo.id,
        external_run_id=f"sim-{secrets.token_hex(4)}",
        workflow_name=payload.workflow_name.strip(),
        branch=payload.branch.strip(),
        commit_sha=payload.commit_sha.strip(),
        status="completed",
        conclusion=payload.conclusion,
        source="local_simulation",
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    return run


@router.get("/workflows", response_model=list[WorkflowRunResponse])
def list_workflow_runs(
    ctx: OrgContext = Depends(require_org_permission(Permission.SERVICES_READ)),
    db: Session = Depends(get_db),
):
    return (
        db.query(WorkflowRunRecord)
        .filter(WorkflowRunRecord.organization_id == ctx.organization.id)
        .order_by(WorkflowRunRecord.created_at.desc())
        .limit(100)
        .all()
    )


@router.post("/deployments", response_model=DeploymentResponse, status_code=status.HTTP_201_CREATED)
def create_deployment(
    payload: DeploymentCreateRequest,
    ctx: OrgContext = Depends(require_org_permission(Permission.SERVICES_WRITE)),
    db: Session = Depends(get_db),
):
    dep = Deployment(
        organization_id=ctx.organization.id,
        repository_id=payload.repository_id,
        service_name=payload.service_name.strip(),
        commit_sha=payload.commit_sha.strip(),
        branch=payload.branch.strip(),
        release_version=payload.release_version.strip(),
        previous_version=payload.previous_version,
        author=ctx.user.email,
        environment=payload.environment.value,
        status="Requested",
        source="local_simulation",
        has_db_migration=payload.has_db_migration,
        has_config_change=payload.has_config_change,
        commit_created_at=payload.commit_created_at or (datetime.now(UTC) - timedelta(minutes=10)),
    )
    db.add(dep)
    db.commit()
    db.refresh(dep)
    return dep


@router.get("/deployments", response_model=list[DeploymentResponse])
def list_deployments(
    environment: str | None = Query(default=None),
    service_name: str | None = Query(default=None),
    ctx: OrgContext = Depends(require_org_permission(Permission.SERVICES_READ)),
    db: Session = Depends(get_db),
):
    q = db.query(Deployment).filter(Deployment.organization_id == ctx.organization.id)
    if environment:
        q = q.filter(Deployment.environment == environment)
    if service_name:
        q = q.filter(Deployment.service_name == service_name)
    return q.order_by(Deployment.created_at.desc()).limit(100).all()


@router.post("/deployments/{deployment_id}/validate")
def validate_deployment(
    deployment_id: str,
    ctx: OrgContext = Depends(require_org_permission(Permission.SERVICES_WRITE)),
    db: Session = Depends(get_db),
):
    dep = (
        db.query(Deployment)
        .filter(Deployment.id == deployment_id, Deployment.organization_id == ctx.organization.id)
        .first()
    )
    if not dep:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Deployment not found.")
    outcome, reasons = validate_pre_deployment(db, dep)
    return {"deployment_id": dep.id, "outcome": outcome, "status": dep.status, "reasons": reasons}


@router.post("/deployments/{deployment_id}/risk", response_model=DeploymentRiskResponse)
def evaluate_deployment_risk(
    deployment_id: str,
    ctx: OrgContext = Depends(require_org_permission(Permission.SERVICES_WRITE)),
    db: Session = Depends(get_db),
):
    dep = (
        db.query(Deployment)
        .filter(Deployment.id == deployment_id, Deployment.organization_id == ctx.organization.id)
        .first()
    )
    if not dep:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Deployment not found.")
    return assess_deployment_risk(db, dep)


@router.get("/deployments/{deployment_id}/risk", response_model=list[DeploymentRiskResponse])
def get_deployment_risk_history(
    deployment_id: str,
    ctx: OrgContext = Depends(require_org_permission(Permission.SERVICES_READ)),
    db: Session = Depends(get_db),
):
    return (
        db.query(DeploymentRiskAssessment)
        .filter(
            DeploymentRiskAssessment.deployment_id == deployment_id,
            DeploymentRiskAssessment.organization_id == ctx.organization.id,
        )
        .order_by(DeploymentRiskAssessment.assessed_at.desc())
        .all()
    )


@router.post("/deployments/{deployment_id}/approval-request", response_model=DeploymentApprovalResponse)
def create_approval_request(
    deployment_id: str,
    ctx: OrgContext = Depends(require_org_permission(Permission.SERVICES_WRITE)),
    db: Session = Depends(get_db),
):
    dep = (
        db.query(Deployment)
        .filter(Deployment.id == deployment_id, Deployment.organization_id == ctx.organization.id)
        .first()
    )
    if not dep:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Deployment not found.")

    approval = DeploymentApproval(
        organization_id=ctx.organization.id,
        deployment_id=dep.id,
        commit_sha=dep.commit_sha,
        requested_by_user_id=ctx.user.id,
        status="pending",
        expires_at=datetime.now(UTC) + timedelta(hours=24),
    )
    dep.status = "Awaiting Approval"
    db.add(approval)
    db.commit()
    db.refresh(approval)
    return approval


@router.post("/deployments/{deployment_id}/approve", response_model=DeploymentApprovalResponse)
def decide_deployment_approval(
    deployment_id: str,
    payload: ApprovalDecisionRequest,
    ctx: OrgContext = Depends(require_org_permission(Permission.REMEDIATION_APPROVE)),
    db: Session = Depends(get_db),
):
    dep = (
        db.query(Deployment)
        .filter(Deployment.id == deployment_id, Deployment.organization_id == ctx.organization.id)
        .first()
    )
    if not dep:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Deployment not found.")

    try:
        approval = request_and_decide_approval(
            db,
            deployment=dep,
            reviewer_user_id=ctx.user.id,
            decision=payload.decision,
            comment=payload.comment,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    record_audit_log(
        db,
        action=f"deployment.approval_{payload.decision}",
        resource_type="deployment",
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        resource_id=dep.id,
        details=f"Commit {dep.commit_sha} {payload.decision}",
    )
    return approval


@router.post("/deployments/{deployment_id}/transition", response_model=DeploymentResponse)
def transition_deployment(
    deployment_id: str,
    next_status: str = Query(...),
    ctx: OrgContext = Depends(require_org_permission(Permission.SERVICES_WRITE)),
    db: Session = Depends(get_db),
):
    dep = (
        db.query(Deployment)
        .filter(Deployment.id == deployment_id, Deployment.organization_id == ctx.organization.id)
        .first()
    )
    if not dep:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Deployment not found.")
    try:
        validate_deployment_transition(dep.status, next_status)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    dep.status = next_status
    if next_status == "Deploying" and not dep.deployed_at:
        dep.deployed_at = datetime.now(UTC)
    if next_status in {"Succeeded", "Failed", "Rolled Back", "Cancelled"}:
        dep.completed_at = datetime.now(UTC)
    db.commit()
    db.refresh(dep)
    return dep


@router.post("/deployments/{deployment_id}/canary", response_model=CanaryExperimentResponse)
def step_canary_rollout(
    deployment_id: str,
    payload: CanaryStepRequest,
    ctx: OrgContext = Depends(require_org_permission(Permission.SERVICES_WRITE)),
    db: Session = Depends(get_db),
):
    dep = (
        db.query(Deployment)
        .filter(Deployment.id == deployment_id, Deployment.organization_id == ctx.organization.id)
        .first()
    )
    if not dep:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Deployment not found.")
    if not dep.deployed_at:
        dep.deployed_at = datetime.now(UTC)

    existing = (
        db.query(CanaryExperiment)
        .filter(CanaryExperiment.deployment_id == dep.id, CanaryExperiment.status == "running")
        .first()
    )
    return run_canary_step(
        db,
        deployment=dep,
        canary=existing,
        candidate_error_rate=payload.candidate_error_rate,
        candidate_latency_ms=payload.candidate_latency_ms,
        min_requests=payload.min_requests,
    )


@router.get("/deployments/{deployment_id}/canary", response_model=list[CanaryExperimentResponse])
def list_canary_experiments(
    deployment_id: str,
    ctx: OrgContext = Depends(require_org_permission(Permission.SERVICES_READ)),
    db: Session = Depends(get_db),
):
    return (
        db.query(CanaryExperiment)
        .filter(
            CanaryExperiment.deployment_id == deployment_id,
            CanaryExperiment.organization_id == ctx.organization.id,
        )
        .order_by(CanaryExperiment.created_at.desc())
        .all()
    )


@router.post("/deployments/{deployment_id}/health-verify")
def verify_deployment_health(
    deployment_id: str,
    ctx: OrgContext = Depends(require_org_permission(Permission.MONITORING_CHECK)),
    db: Session = Depends(get_db),
):
    dep = (
        db.query(Deployment)
        .filter(Deployment.id == deployment_id, Deployment.organization_id == ctx.organization.id)
        .first()
    )
    if not dep:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Deployment not found.")
    return verify_post_deployment_health(db, dep)


@router.get("/deployments/{deployment_id}/rollback-recommendation")
def get_rollback_recommendation(
    deployment_id: str,
    ctx: OrgContext = Depends(require_org_permission(Permission.SERVICES_READ)),
    db: Session = Depends(get_db),
):
    dep = (
        db.query(Deployment)
        .filter(Deployment.id == deployment_id, Deployment.organization_id == ctx.organization.id)
        .first()
    )
    if not dep:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Deployment not found.")
    return build_rollback_recommendation(dep)


@router.get("/incidents/{incident_id}/deployment-correlation")
def get_incident_deployment_correlation(
    incident_id: str,
    ctx: OrgContext = Depends(require_org_permission(Permission.INCIDENTS_READ)),
    db: Session = Depends(get_db),
):
    inc = db.query(Incident).filter(Incident.id == incident_id, Incident.organization_id == ctx.organization.id).first()
    if not inc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found.")
    return correlate_deployments_to_incident(db, inc)


@router.post("/feature-flags", response_model=FeatureFlagResponse, status_code=status.HTTP_201_CREATED)
def create_feature_flag(
    payload: FeatureFlagCreateRequest,
    ctx: OrgContext = Depends(require_org_permission(Permission.SERVICES_WRITE)),
    db: Session = Depends(get_db),
):
    flag = FeatureFlag(
        organization_id=ctx.organization.id,
        key=payload.key.strip(),
        environment=payload.environment.value,
        is_enabled=payload.is_enabled,
        rollout_percent=payload.rollout_percent,
        description=payload.description.strip(),
        updated_by_user_id=ctx.user.id,
    )
    db.add(flag)
    db.commit()
    db.refresh(flag)
    return flag


@router.get("/feature-flags", response_model=list[FeatureFlagResponse])
def list_feature_flags(
    ctx: OrgContext = Depends(require_org_permission(Permission.SERVICES_READ)),
    db: Session = Depends(get_db),
):
    return (
        db.query(FeatureFlag)
        .filter(FeatureFlag.organization_id == ctx.organization.id)
        .order_by(FeatureFlag.created_at.desc())
        .all()
    )


@router.patch("/feature-flags/{flag_id}", response_model=FeatureFlagResponse)
def update_feature_flag(
    flag_id: str,
    payload: FeatureFlagUpdateRequest,
    ctx: OrgContext = Depends(require_org_permission(Permission.SERVICES_WRITE)),
    db: Session = Depends(get_db),
):
    flag = (
        db.query(FeatureFlag)
        .filter(FeatureFlag.id == flag_id, FeatureFlag.organization_id == ctx.organization.id)
        .first()
    )
    if not flag:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Feature flag not found.")

    prev = {"is_enabled": flag.is_enabled, "rollout_percent": flag.rollout_percent}
    if payload.is_enabled is not None:
        flag.is_enabled = payload.is_enabled
    if payload.rollout_percent is not None:
        flag.rollout_percent = payload.rollout_percent
    flag.updated_by_user_id = ctx.user.id

    nxt = {"is_enabled": flag.is_enabled, "rollout_percent": flag.rollout_percent}
    db.add(
        FeatureFlagEvent(
            organization_id=ctx.organization.id,
            flag_id=flag.id,
            actor_user_id=ctx.user.id,
            previous_value_json=json.dumps(prev),
            new_value_json=json.dumps(nxt),
        )
    )
    db.commit()
    db.refresh(flag)
    return flag


@router.get("/dora")
def get_dora_analytics(
    source: str | None = Query(default=None),
    environment: str | None = Query(default=None),
    days: int = Query(default=30, ge=1, le=365),
    ctx: OrgContext = Depends(require_org_permission(Permission.SERVICES_READ)),
    db: Session = Depends(get_db),
):
    return compute_dora_metrics(
        db,
        ctx.organization.id,
        source_filter=source,
        environment=environment,
        days=days,
    )
