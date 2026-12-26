# Database Optimization & Retention Guide (Phase 14)

## Composite Tenant-Scoped Indexes (`d4f8a21b9c34`)
Added via Alembic migration `d4f8a21b9c34_phase14_workers_retention_and_indexes.py`:
- `ix_metrics_org_svc_metric_ts` on `metrics(organization_id, service_name, metric_name, recorded_at)`
- `ix_logs_org_svc_level_ts` on `logs(organization_id, service_name, level, created_at)`
- `ix_spans_org_trace_ts` on `trace_spans(organization_id, trace_id, started_at)`
- `ix_anomalies_org_svc_ts` on `anomalies(organization_id, service_name, detected_at)`
- `ix_incidents_org_status_ts` on `incidents(organization_id, status, detected_at)`
- `ix_bg_jobs_org_status` and `ix_bg_jobs_idempotency` on `background_jobs`

## Enterprise Redis Cache (`backend/app/core/cache.py`)
- Tenant-scoped keys (`opssentinel:cache:{organization_id}:{namespace}:{key}`), per-key stampede lock, TTL policies (20–30s), explicit invalidation (`invalidate_org`), and hit/miss telemetry.

## Telemetry & Demo Retention
- `retention_prune` and `demo_cleanup` worker jobs record `RetentionExecutionHistory` (`policy_name`, `records_deleted`, `duration_ms`, `executed_by`, `executed_at`).
- Default public demo retention: `DEMO_RETENTION_HOURS=24`; default telemetry retention: `30` days.
