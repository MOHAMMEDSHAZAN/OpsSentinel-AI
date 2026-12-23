# API Documentation — OpsSentinel AI

All APIs are versioned under `/api/v1`. Interactive OpenAPI (Swagger) docs are served at `/docs` and ReDoc at `/redoc` when the backend is running.

## Phase 1 Endpoints
- `GET /api/v1/health` — Liveness & readiness check
- `POST /api/v1/auth/register` — Register a new user
- `POST /api/v1/auth/login` — Obtain access & refresh tokens
- `POST /api/v1/auth/refresh` — Rotate refresh token
- `POST /api/v1/auth/logout` — Revoke current session
- `GET /api/v1/auth/me` — Current user profile
- `POST /api/v1/organizations` — Create organization
- `GET /api/v1/organizations` — List user's organizations
- `POST /api/v1/organizations/{org_id}/members` — Invite/add member with role
- `GET /api/v1/organizations/{org_id}/services` — List services (tenant-isolated)
- `POST /api/v1/organizations/{org_id}/services` — Register service
- `POST /api/v1/organizations/{org_id}/monitoring-targets` — Register monitoring target (SSRF-validated)
- `POST /api/v1/organizations/{org_id}/monitoring-targets/{target_id}/check` — Run health check
- `GET /api/v1/organizations/{org_id}/audit-logs` — View organization audit logs

## Phase 2 Observability Endpoints
- `GET /metrics` — Prometheus exposition metrics
- `POST /api/v1/organizations/{org_id}/observability/metrics` — Ingest metric point
- `GET /api/v1/organizations/{org_id}/observability/metrics` — Query historical metrics
- `POST /api/v1/organizations/{org_id}/observability/logs` — Ingest structured log (with secret redaction & fingerprinting)
- `GET /api/v1/organizations/{org_id}/observability/logs` — Search/filter logs (`deduplicate=true` supported)
- `POST /api/v1/organizations/{org_id}/observability/traces/spans` — Ingest distributed trace span & infer service dependencies
- `GET /api/v1/organizations/{org_id}/observability/traces` — List aggregated traces
- `GET /api/v1/organizations/{org_id}/observability/traces/{trace_id}` — Get span waterfall for trace
- `GET /api/v1/organizations/{org_id}/observability/dependencies` — Get service dependency graph (inferred + manual)
- `POST /api/v1/organizations/{org_id}/observability/dependencies` — Add manual service dependency
- `POST /api/v1/organizations/{org_id}/observability/infrastructure/collect` — Collect real local host CPU/Memory/Disk via `psutil`
- `GET /api/v1/organizations/{org_id}/observability/infrastructure` — List infrastructure host snapshots
- `GET /api/v1/organizations/{org_id}/observability/demo/services` — List 6 local demo services & active faults
- `POST /api/v1/organizations/{org_id}/observability/demo/faults` — Inject TTL-bounded fault into a local demo service
- `DELETE /api/v1/organizations/{org_id}/observability/demo/faults/{service_name}` — Clear active fault
- `POST /api/v1/organizations/{org_id}/observability/demo/traffic` — Generate live demo traffic across the 6-service mesh
- `POST /api/v1/organizations/{org_id}/observability/retention/prune` — Prune telemetry older than `retention_days`

## Phase 3 AI Reliability & RCA Endpoints
- `POST /api/v1/organizations/{org_id}/reliability/ml/train` — Train & evaluate anomaly detection baselines and ML models
- `GET /api/v1/organizations/{org_id}/reliability/ml/models` — List trained model versions and evaluation metrics
- `POST /api/v1/organizations/{org_id}/reliability/anomalies/detect` — Run anomaly detection & optional incident correlation
- `GET /api/v1/organizations/{org_id}/reliability/anomalies` — List detected anomalies
- `GET /api/v1/organizations/{org_id}/reliability/early-warnings` — Compute early failure trend warnings
- `POST` / `GET /api/v1/organizations/{org_id}/reliability/alert-rules` — Manage threshold alert rules
- `GET /api/v1/organizations/{org_id}/reliability/alerts` & `POST /alerts/{alert_id}/acknowledge` — Manage deduplicated alerts
- `POST` / `GET` / `PATCH /api/v1/organizations/{org_id}/reliability/incidents` — Incident lifecycle management
- `POST /api/v1/organizations/{org_id}/reliability/incidents/{incident_id}/comments` & `GET /timeline` — Investigation notes & timeline
- `POST` / `GET /api/v1/organizations/{org_id}/reliability/incidents/{incident_id}/rca` — Hybrid Root Cause Analysis
- `POST` / `GET` / `GET .../search /api/v1/organizations/{org_id}/reliability/knowledge-base` — Historical KB & TF-IDF similarity search
- `GET /api/v1/organizations/{org_id}/reliability/analytics` — Real MTTD, MTTA, MTTR, severity distribution & deduplication rate
- `POST /api/v1/organizations/{org_id}/reliability/experiments/run` — Run controlled 4-scenario RCA benchmark suite
