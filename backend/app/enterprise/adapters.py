"""Optional read-only external integration adapters (AWS, Azure, GCP billing & Prometheus remote-read)."""

from __future__ import annotations

import os

from app.core.ssrf import SSRFValidationError, validate_monitoring_url


def inspect_readonly_integrations() -> list[dict]:
    """Inspect environment-configured read-only external adapters without requiring live credentials.

    Never claims external integrations are operational unless explicitly configured and verified.
    """
    aws_bucket = os.getenv("AWS_BILLING_EXPORT_BUCKET", "").strip()
    azure_acct = os.getenv("AZURE_BILLING_ACCOUNT_ID", "").strip()
    gcp_dataset = os.getenv("GCP_BILLING_DATASET", "").strip()
    prom_url = os.getenv("PROMETHEUS_REMOTE_READ_URL", "").strip()

    prom_status = "not_configured"
    prom_detail = "Set PROMETHEUS_REMOTE_READ_URL to enable optional read-only remote-read queries."
    if prom_url:
        try:
            validate_monitoring_url(prom_url, is_demo_target=False)
            prom_status = "configured_unverified"
            prom_detail = "URL passed SSRF validation; live remote-read connectivity not yet verified."
        except SSRFValidationError as exc:
            prom_status = "invalid_config"
            prom_detail = f"Rejected by SSRF guard: {exc}"

    return [
        {
            "adapter": "aws_billing_export",
            "mode": "read_only",
            "status": "configured_unverified" if aws_bucket else "not_configured",
            "detail": (
                f"Configured CUR bucket '{aws_bucket}' (live AWS credentials not verified)."
                if aws_bucket
                else "Optional: set AWS_BILLING_EXPORT_BUCKET for read-only Cost & Usage Report ingestion."
            ),
        },
        {
            "adapter": "azure_billing_export",
            "mode": "read_only",
            "status": "configured_unverified" if azure_acct else "not_configured",
            "detail": (
                f"Configured billing account '{azure_acct}' (live Azure credentials not verified)."
                if azure_acct
                else "Optional: set AZURE_BILLING_ACCOUNT_ID for read-only Cost Management exports."
            ),
        },
        {
            "adapter": "gcp_billing_export",
            "mode": "read_only",
            "status": "configured_unverified" if gcp_dataset else "not_configured",
            "detail": (
                f"Configured BigQuery dataset '{gcp_dataset}' (live GCP credentials not verified)."
                if gcp_dataset
                else "Optional: set GCP_BILLING_DATASET for read-only Cloud Billing exports."
            ),
        },
        {
            "adapter": "prometheus_remote_read",
            "mode": "read_only",
            "status": prom_status,
            "detail": prom_detail,
        },
    ]
