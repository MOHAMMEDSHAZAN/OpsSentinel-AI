# Background Worker Architecture (Phase 14)

## Overview
OpsSentinel AI uses a persistent SQLAlchemy + optional Redis background worker architecture (`backend/app/workers/queue.py` and `backend/app/workers/runner.py`) running as a dedicated `worker` container in `docker-compose.yml` and `opssentinel-worker` Deployment in `infrastructure/kubernetes/worker-deployment.yaml`.

## Reliability Guarantees
- **Tenant Isolation:** Every `BackgroundJob` is scoped by `organization_id` (nullable only for global `demo_cleanup`).
- **Idempotency:** `enqueue_job(..., idempotency_key=...)` deduplicates active (`pending`/`running`) jobs per `(organization_id, job_type, idempotency_key)`.
- **Bounded Retries & Exponential Backoff:** Failed attempts increment `attempts` and schedule `next_retry_at = now + 2^attempts` seconds until `max_attempts` (`3` default), after which jobs transition to `dead_letter`.
- **Worker Heartbeats & Stale Recovery:** `WorkerHeartbeat` tracks `worker_id`, `hostname`, `status`, `processed_count`, and `failed_count`. `recover_stale_jobs` re-queues or dead-letters jobs stuck in `running` past `stale_seconds`.
- **Graceful Shutdown:** `runner.py` traps `SIGTERM` and `SIGINT` to complete the active job before exiting.
