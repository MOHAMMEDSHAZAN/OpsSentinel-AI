"""Secure GitHub API client (retry/rate-limit) and HMAC-SHA256 Webhook Engine."""

from __future__ import annotations

import hashlib
import hmac
import time
from datetime import UTC, datetime

import httpx
from sqlalchemy.orm import Session

from app.models.deployment import (
    ConnectedRepository,
    Deployment,
    GitHubIntegration,
    WebhookDelivery,
    WorkflowRunRecord,
)

MAX_WEBHOOK_BYTES = 1_048_576  # 1 MiB


def verify_github_signature(secret: str, raw_body: bytes, signature_header: str | None) -> bool:
    """Verify X-Hub-Signature-256 using constant-time hmac.compare_digest."""
    if not signature_header or not signature_header.startswith("sha256="):
        return False
    expected = "sha256=" + hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature_header.strip())


def fetch_github_with_retry(
    url: str,
    token: str | None = None,
    *,
    max_retries: int = 3,
    client: httpx.Client | None = None,
) -> dict | list:
    """Call GitHub REST API with exponential backoff on 429/5xx and rate-limit awareness."""
    headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    owns_client = client is None
    http = client or httpx.Client(timeout=10.0)
    try:
        for attempt in range(max_retries):
            resp = http.get(url, headers=headers)
            if resp.status_code == 200:
                return resp.json()
            if resp.status_code in {429, 500, 502, 503, 504} and attempt < max_retries - 1:
                time.sleep(0.05 * (2**attempt))
                continue
            raise ValueError(f"GitHub API request failed with status {resp.status_code}")
    finally:
        if owns_client:
            http.close()
    raise ValueError("GitHub API retries exhausted.")


def process_github_webhook(
    db: Session,
    *,
    organization_id: str,
    delivery_id: str,
    event_type: str,
    raw_body: bytes,
    signature_header: str | None,
    payload: dict,
    webhook_secret: str,
) -> tuple[WebhookDelivery, str]:
    """Verify signature, deduplicate delivery_id, validate authorized repo, and normalize event."""
    if len(raw_body) > MAX_WEBHOOK_BYTES:
        raise ValueError("Webhook payload exceeds maximum allowed size (1 MiB).")

    sig_ok = verify_github_signature(webhook_secret, raw_body, signature_header)
    if not sig_ok:
        delivery = WebhookDelivery(
            organization_id=organization_id,
            delivery_id=delivery_id,
            event_type=event_type,
            signature_valid=False,
            status="rejected",
            payload_summary="Invalid HMAC-SHA256 signature",
        )
        db.add(delivery)
        db.commit()
        db.refresh(delivery)
        return delivery, "invalid_signature"

    # Duplicate delivery check (idempotency / replay protection)
    existing = (
        db.query(WebhookDelivery)
        .filter(
            WebhookDelivery.organization_id == organization_id,
            WebhookDelivery.delivery_id == delivery_id,
        )
        .first()
    )
    if existing:
        return existing, "duplicate_ignored"

    repo_full_name = payload.get("repository", {}).get("full_name", "")
    repo = (
        db.query(ConnectedRepository)
        .filter(
            ConnectedRepository.organization_id == organization_id,
            ConnectedRepository.full_name == repo_full_name,
            ConnectedRepository.is_active.is_(True),
        )
        .first()
    )
    if not repo:
        delivery = WebhookDelivery(
            organization_id=organization_id,
            delivery_id=delivery_id,
            event_type=event_type,
            signature_valid=True,
            status="rejected",
            payload_summary=f"Unauthorized or unconnected repository: {repo_full_name}",
        )
        db.add(delivery)
        db.commit()
        db.refresh(delivery)
        return delivery, "unauthorized_repository"

    # Normalize relevant GitHub events
    summary = f"{event_type} on {repo_full_name}"
    if event_type == "workflow_run":
        wf = payload.get("workflow_run", {})
        db.add(
            WorkflowRunRecord(
                organization_id=organization_id,
                repository_id=repo.id,
                external_run_id=str(wf.get("id", delivery_id)),
                workflow_name=str(wf.get("name", "ci-workflow"))[:160],
                branch=str(wf.get("head_branch", repo.default_branch))[:120],
                commit_sha=str(wf.get("head_sha", "0000000"))[:64],
                status=str(wf.get("status", "completed"))[:32],
                conclusion=wf.get("conclusion"),
                source="github_webhook",
            )
        )
    elif event_type == "check_run":
        cr = payload.get("check_run", {})
        db.add(
            WorkflowRunRecord(
                organization_id=organization_id,
                repository_id=repo.id,
                external_run_id=str(cr.get("id", delivery_id)),
                workflow_name=str(cr.get("name", "check-run"))[:160],
                branch=repo.default_branch,
                commit_sha=str(cr.get("head_sha", "0000000"))[:64],
                status=str(cr.get("status", "completed"))[:32],
                conclusion=cr.get("conclusion"),
                source="github_webhook",
            )
        )
    elif event_type == "deployment":
        dep = payload.get("deployment", {})
        db.add(
            Deployment(
                organization_id=organization_id,
                repository_id=repo.id,
                service_name=str(dep.get("task", repo.full_name.split("/")[-1]))[:120],
                commit_sha=str(dep.get("sha", "0000000"))[:64],
                branch=str(dep.get("ref", repo.default_branch))[:120],
                release_version=str(dep.get("ref", "v0.0.0"))[:64],
                author=str(dep.get("creator", {}).get("login", "github"))[:120],
                environment=str(dep.get("environment", "staging")).lower()[:32],
                status="Deploying",
                source="github_event",
                deployed_at=datetime.now(UTC),
            )
        )

    repo.last_synced_at = datetime.now(UTC)
    integration = db.query(GitHubIntegration).filter(GitHubIntegration.id == repo.integration_id).first()
    if integration:
        integration.last_sync_at = datetime.now(UTC)

    delivery = WebhookDelivery(
        organization_id=organization_id,
        repository_id=repo.id,
        delivery_id=delivery_id,
        event_type=event_type,
        signature_valid=True,
        status="processed",
        payload_summary=summary,
    )
    db.add(delivery)
    db.commit()
    db.refresh(delivery)
    return delivery, "processed"
