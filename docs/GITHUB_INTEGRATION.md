# GitHub Integration & Webhook Engine — OpsSentinel AI

## 1. Secure Integration (`backend/app/deployments/github_service.py`)
- **Credentials:** Webhook secrets are hashed with SHA-256 (`webhook_secret_hash`) before storage; raw secrets/tokens are never returned in API responses or exposed to the frontend.
- **API Client:** `fetch_github_with_retry` implements exponential backoff on `429` and `5xx` responses.
- **Webhook Security:**
  - Constant-time HMAC-SHA256 verification (`hmac.compare_digest` on `X-Hub-Signature-256`).
  - Maximum payload size limit (`1 MiB`).
  - `X-GitHub-Delivery` tracking in `webhook_deliveries` (`UniqueConstraint("organization_id", "delivery_id")`) to prevent replay/duplicate processing.
  - Authorized repository check: events for unconnected repositories return `403`.
