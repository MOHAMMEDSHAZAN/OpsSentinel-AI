"""Phase 5 DevSecOps, SBOM, Security Gates, and Test Reliability APIs."""

from __future__ import annotations

import time
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import OrgContext, require_org_permission
from app.core.rbac import Permission
from app.db.session import get_db
from app.models.deployment import Deployment
from app.models.devsecops import (
    SbomDocument,
    SecurityException,
    SecurityFinding,
    SecurityFindingComment,
    SecurityPolicy,
    SecurityScan,
    TestRun,
)
from app.schemas.devsecops import (
    FindingCommentRequest,
    FindingUpdateRequest,
    JUnitIngestRequest,
    SbomDocumentResponse,
    SbomGenerateRequest,
    SecurityExceptionCreateRequest,
    SecurityExceptionResponse,
    SecurityFindingResponse,
    SecurityGateResultResponse,
    SecurityPolicyUpdateRequest,
    SecurityScanRequest,
    SecurityScanResponse,
    TestRunResponse,
)
from app.security.sbom_and_gates import (
    evaluate_deployment_security_gate,
    generate_sbom,
    upsert_findings,
    validate_finding_transition,
)
from app.security.scanners import (
    get_scanner_availability,
    run_container_scan_check,
    run_pip_audit_scan,
    scan_directory_secrets_and_sast,
    scan_text_for_sast,
    scan_text_for_secrets,
)
from app.services.audit_service import record_audit_log
from app.testing_intel.reliability import (
    analyze_flaky_tests,
    analyze_test_regressions,
    ingest_junit_xml,
)

router = APIRouter(prefix="/organizations/{org_id}/devsecops", tags=["DevSecOps & Test Reliability"])


@router.get("/scanners")
def list_scanners(_: OrgContext = Depends(require_org_permission(Permission.SECURITY_READ))):
    """Return actual availability status of built-in and external security scanners."""
    return get_scanner_availability()


@router.post("/scans", response_model=SecurityScanResponse, status_code=status.HTTP_201_CREATED)
def run_security_scan(
    payload: SecurityScanRequest,
    ctx: OrgContext = Depends(require_org_permission(Permission.SECURITY_WRITE)),
    db: Session = Depends(get_db),
):
    """Execute a safe, scoped security scan (secret, SAST, dependency, or container check)."""
    from app.core.demo_guard import ensure_demo_blocks_external_integrations

    if payload.target_path or payload.image_ref:
        ensure_demo_blocks_external_integrations("Repository and container scanning")
    t0 = time.perf_counter()
    scan_status = "completed"
    err_msg: str | None = None
    raw_findings: list[dict] = []
    scanner_name = "builtin"
    target_label = payload.target_path or payload.image_ref or "inline"

    try:
        if payload.scan_type.value == "secret":
            scanner_name = "builtin-secret-scanner"
            if payload.inline_content is not None:
                raw_findings = scan_text_for_secrets(payload.inline_content, file_label="inline_submission")
            elif payload.target_path:
                raw_findings = scan_directory_secrets_and_sast(payload.target_path, mode="secret")
        elif payload.scan_type.value == "sast":
            scanner_name = "builtin-sast-scanner"
            if payload.inline_content is not None:
                raw_findings = scan_text_for_sast(payload.inline_content, file_label="inline_submission")
            elif payload.target_path:
                raw_findings = scan_directory_secrets_and_sast(payload.target_path, mode="sast")
        elif payload.scan_type.value == "dependency":
            scanner_name = "pip-audit"
            scan_status, raw_findings, err_msg = run_pip_audit_scan(payload.target_path or "backend/requirements.txt")
        elif payload.scan_type.value == "container":
            scanner_name = "trivy"
            scan_status, raw_findings, err_msg = run_container_scan_check(
                payload.image_ref or "opssentinel-backend:latest"
            )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    scan = SecurityScan(
        organization_id=ctx.organization.id,
        repository_id=payload.repository_id,
        scan_type=payload.scan_type.value,
        scanner_name=scanner_name,
        target_label=target_label[:255],
        status=scan_status,
        findings_count=len(raw_findings),
        duration_ms=duration_ms,
        error_message=err_msg,
        completed_at=datetime.now(UTC),
    )
    db.add(scan)
    db.commit()
    db.refresh(scan)

    if raw_findings:
        upsert_findings(
            db,
            organization_id=ctx.organization.id,
            scan_id=scan.id,
            repository_id=payload.repository_id,
            raw_findings=raw_findings,
        )

    record_audit_log(
        db,
        action="security.scan_executed",
        resource_type="security_scan",
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        resource_id=scan.id,
        details=f"{scan.scan_type} ({scan.scanner_name}) -> {scan.status}, {scan.findings_count} findings",
    )
    return scan


@router.get("/scans", response_model=list[SecurityScanResponse])
def list_scans(
    ctx: OrgContext = Depends(require_org_permission(Permission.SECURITY_READ)),
    db: Session = Depends(get_db),
):
    return (
        db.query(SecurityScan)
        .filter(SecurityScan.organization_id == ctx.organization.id)
        .order_by(SecurityScan.started_at.desc())
        .limit(50)
        .all()
    )


@router.get("/findings", response_model=list[SecurityFindingResponse])
def list_findings(
    severity: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    category: str | None = Query(default=None),
    ctx: OrgContext = Depends(require_org_permission(Permission.SECURITY_READ)),
    db: Session = Depends(get_db),
):
    q = db.query(SecurityFinding).filter(SecurityFinding.organization_id == ctx.organization.id)
    if severity:
        q = q.filter(SecurityFinding.severity == severity)
    if status_filter:
        q = q.filter(SecurityFinding.status == status_filter)
    if category:
        q = q.filter(SecurityFinding.category == category)
    return q.order_by(SecurityFinding.priority_score.desc(), SecurityFinding.last_seen_at.desc()).limit(200).all()


@router.patch("/findings/{finding_id}", response_model=SecurityFindingResponse)
def update_finding(
    finding_id: str,
    payload: FindingUpdateRequest,
    ctx: OrgContext = Depends(require_org_permission(Permission.SECURITY_WRITE)),
    db: Session = Depends(get_db),
):
    finding = (
        db.query(SecurityFinding)
        .filter(SecurityFinding.id == finding_id, SecurityFinding.organization_id == ctx.organization.id)
        .first()
    )
    if not finding:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Security finding not found.")

    if payload.status is not None:
        try:
            validate_finding_transition(finding.status, payload.status)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
        finding.status = payload.status
    if payload.assigned_to_user_id is not None:
        finding.assigned_to_user_id = payload.assigned_to_user_id

    db.commit()
    db.refresh(finding)
    return finding


@router.post("/findings/{finding_id}/comments", status_code=status.HTTP_201_CREATED)
def add_finding_comment(
    finding_id: str,
    payload: FindingCommentRequest,
    ctx: OrgContext = Depends(require_org_permission(Permission.SECURITY_WRITE)),
    db: Session = Depends(get_db),
):
    finding = (
        db.query(SecurityFinding)
        .filter(SecurityFinding.id == finding_id, SecurityFinding.organization_id == ctx.organization.id)
        .first()
    )
    if not finding:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Security finding not found.")
    comment = SecurityFindingComment(
        organization_id=ctx.organization.id,
        finding_id=finding.id,
        author_user_id=ctx.user.id,
        body=payload.body.strip(),
    )
    db.add(comment)
    db.commit()
    db.refresh(comment)
    return {"id": comment.id, "body": comment.body, "created_at": comment.created_at}


@router.post("/exceptions", response_model=SecurityExceptionResponse, status_code=status.HTTP_201_CREATED)
def create_security_exception(
    payload: SecurityExceptionCreateRequest,
    ctx: OrgContext = Depends(require_org_permission(Permission.SECURITY_WRITE)),
    db: Session = Depends(get_db),
):
    finding = (
        db.query(SecurityFinding)
        .filter(SecurityFinding.id == payload.finding_id, SecurityFinding.organization_id == ctx.organization.id)
        .first()
    )
    if not finding:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Security finding not found.")

    ex = SecurityException(
        organization_id=ctx.organization.id,
        finding_id=finding.id,
        reason=payload.reason.strip(),
        approved_by_user_id=ctx.user.id,
        expires_at=datetime.now(UTC) + timedelta(days=payload.expires_days),
        is_active=True,
    )
    db.add(ex)
    db.commit()
    db.refresh(ex)
    return ex


@router.get("/exceptions", response_model=list[SecurityExceptionResponse])
def list_security_exceptions(
    ctx: OrgContext = Depends(require_org_permission(Permission.SECURITY_READ)),
    db: Session = Depends(get_db),
):
    return (
        db.query(SecurityException)
        .filter(SecurityException.organization_id == ctx.organization.id)
        .order_by(SecurityException.created_at.desc())
        .all()
    )


@router.post("/sbom", response_model=SbomDocumentResponse, status_code=status.HTTP_201_CREATED)
def create_sbom(
    payload: SbomGenerateRequest,
    ctx: OrgContext = Depends(require_org_permission(Permission.SECURITY_WRITE)),
    db: Session = Depends(get_db),
):
    try:
        return generate_sbom(
            db,
            organization_id=ctx.organization.id,
            manifest_rel_path=payload.manifest_path,
            sbom_format=payload.sbom_format,
            repository_id=payload.repository_id,
            commit_sha=payload.commit_sha,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("/sbom", response_model=list[SbomDocumentResponse])
def list_sboms(
    ctx: OrgContext = Depends(require_org_permission(Permission.SECURITY_READ)),
    db: Session = Depends(get_db),
):
    return (
        db.query(SbomDocument)
        .filter(SbomDocument.organization_id == ctx.organization.id)
        .order_by(SbomDocument.generated_at.desc())
        .limit(20)
        .all()
    )


@router.put("/policy")
def update_security_policy(
    payload: SecurityPolicyUpdateRequest,
    ctx: OrgContext = Depends(require_org_permission(Permission.ORG_MANAGE)),
    db: Session = Depends(get_db),
):
    policy = db.query(SecurityPolicy).filter(SecurityPolicy.organization_id == ctx.organization.id).first()
    if not policy:
        policy = SecurityPolicy(organization_id=ctx.organization.id)
        db.add(policy)
    policy.block_on_critical = payload.block_on_critical
    policy.require_review_on_high = payload.require_review_on_high
    policy.require_sbom = payload.require_sbom
    db.commit()
    db.refresh(policy)
    return policy


@router.post("/deployments/{deployment_id}/security-gate", response_model=SecurityGateResultResponse)
def check_deployment_security_gate(
    deployment_id: str,
    ctx: OrgContext = Depends(require_org_permission(Permission.SECURITY_READ)),
    db: Session = Depends(get_db),
):
    dep = (
        db.query(Deployment)
        .filter(Deployment.id == deployment_id, Deployment.organization_id == ctx.organization.id)
        .first()
    )
    if not dep:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Deployment not found.")
    return evaluate_deployment_security_gate(db, deployment=dep)


@router.post("/tests/junit", response_model=TestRunResponse, status_code=status.HTTP_201_CREATED)
def upload_junit_report(
    payload: JUnitIngestRequest,
    ctx: OrgContext = Depends(require_org_permission(Permission.MONITORING_WRITE)),
    db: Session = Depends(get_db),
):
    try:
        return ingest_junit_xml(
            db,
            organization_id=ctx.organization.id,
            xml_payload=payload.xml_payload,
            suite_name=payload.suite_name,
            commit_sha=payload.commit_sha,
            environment=payload.environment,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("/tests/runs", response_model=list[TestRunResponse])
def list_test_runs(
    ctx: OrgContext = Depends(require_org_permission(Permission.MONITORING_READ)),
    db: Session = Depends(get_db),
):
    return (
        db.query(TestRun)
        .filter(TestRun.organization_id == ctx.organization.id)
        .order_by(TestRun.created_at.desc())
        .limit(50)
        .all()
    )


@router.get("/tests/flaky")
def get_flaky_tests(
    min_samples: int = Query(default=3, ge=2, le=20),
    ctx: OrgContext = Depends(require_org_permission(Permission.MONITORING_READ)),
    db: Session = Depends(get_db),
):
    return analyze_flaky_tests(db, organization_id=ctx.organization.id, min_samples=min_samples)


@router.get("/tests/regressions")
def get_test_regressions(
    ctx: OrgContext = Depends(require_org_permission(Permission.MONITORING_READ)),
    db: Session = Depends(get_db),
):
    return analyze_test_regressions(db, organization_id=ctx.organization.id)


@router.get("/analytics")
def get_security_analytics(
    ctx: OrgContext = Depends(require_org_permission(Permission.SECURITY_READ)),
    db: Session = Depends(get_db),
):
    findings = db.query(SecurityFinding).filter(SecurityFinding.organization_id == ctx.organization.id).all()
    sev_counts = {"Critical": 0, "High": 0, "Medium": 0, "Low": 0, "Informational": 0}
    open_count = 0
    resolved_count = 0
    for f in findings:
        sev_counts[f.severity] = sev_counts.get(f.severity, 0) + 1
        if f.status in {"Resolved", "False Positive"}:
            resolved_count += 1
        else:
            open_count += 1
    return {
        "total_findings": len(findings),
        "open_findings": open_count,
        "resolved_findings": resolved_count,
        "severity_distribution": sev_counts,
        "total_scans": db.query(SecurityScan).filter(SecurityScan.organization_id == ctx.organization.id).count(),
        "total_sboms": db.query(SbomDocument).filter(SbomDocument.organization_id == ctx.organization.id).count(),
        "total_test_runs": db.query(TestRun).filter(TestRun.organization_id == ctx.organization.id).count(),
    }
