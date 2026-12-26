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

## Phase 4 Deployment Safety & GitHub Endpoints
- `POST` / `GET /api/v1/organizations/{org_id}/delivery/github/integrations` — Manage GitHub integrations
- `POST` / `GET /api/v1/organizations/{org_id}/delivery/github/repositories` — Authorize & list repositories
- `POST /api/v1/organizations/{org_id}/delivery/webhooks/github` — Receive HMAC-SHA256 signed webhooks with `delivery_id` deduplication
- `GET /api/v1/organizations/{org_id}/delivery/webhooks/deliveries` — List webhook delivery history
- `POST` / `GET /api/v1/organizations/{org_id}/delivery/workflows` — Record & list CI/CD workflow runs
- `POST` / `GET /api/v1/organizations/{org_id}/delivery/deployments` — Create & list deployments
- `POST /api/v1/organizations/{org_id}/delivery/deployments/{id}/validate` — Run pre-deployment validation
- `POST` / `GET /api/v1/organizations/{org_id}/delivery/deployments/{id}/risk` — Evaluate & view 0–100 risk score
- `POST /api/v1/organizations/{org_id}/delivery/deployments/{id}/approval-request` & `/approve` — Release approval workflow
- `POST /api/v1/organizations/{org_id}/delivery/deployments/{id}/transition` — Enforce deployment state transitions
- `POST` / `GET /api/v1/organizations/{org_id}/delivery/deployments/{id}/canary` — Local canary rollout simulation
- `POST /api/v1/organizations/{org_id}/delivery/deployments/{id}/health-verify` — Pre vs post deployment health check
- `GET /api/v1/organizations/{org_id}/delivery/deployments/{id}/rollback-recommendation` — Read-only rollback decision support
- `GET /api/v1/organizations/{org_id}/delivery/incidents/{id}/deployment-correlation` — Rank deployments correlated to incident
- `POST` / `GET` / `PATCH /api/v1/organizations/{org_id}/delivery/feature-flags` — Environment-scoped feature flags
- `GET /api/v1/organizations/{org_id}/delivery/dora` — DORA & release analytics

## Phase 5 DevSecOps & Test Reliability Endpoints
- `GET /api/v1/organizations/{org_id}/devsecops/scanners` — Honest scanner availability status
- `POST` / `GET /api/v1/organizations/{org_id}/devsecops/scans` — Run & list security scans (`secret`, `sast`, `dependency`, `container`)
- `GET` / `PATCH /api/v1/organizations/{org_id}/devsecops/findings` — Findings lifecycle & prioritization
- `POST /api/v1/organizations/{org_id}/devsecops/findings/{id}/comments` — Finding investigation comments
- `POST` / `GET /api/v1/organizations/{org_id}/devsecops/exceptions` — Time-bounded security exceptions
- `POST` / `GET /api/v1/organizations/{org_id}/devsecops/sbom` — CycloneDX 1.5 & SPDX 2.3 SBOM generation
- `PUT /api/v1/organizations/{org_id}/devsecops/policy` — Configure release security gate policy
- `POST /api/v1/organizations/{org_id}/devsecops/deployments/{id}/security-gate` — Evaluate release security gate
- `POST /api/v1/organizations/{org_id}/devsecops/tests/junit` — XXE-safe JUnit XML ingestion
- `GET /api/v1/organizations/{org_id}/devsecops/tests/runs`, `/tests/flaky`, `/tests/regressions` — Test history, flaky detection & regression analysis
- `GET /api/v1/organizations/{org_id}/devsecops/analytics` — DevSecOps & test reliability summary

## Phase 6 Safe Remediation & Runbook Endpoints
- `GET /api/v1/organizations/{org_id}/remediation/actions` — List allowlisted remediation actions
- `POST` / `GET /api/v1/organizations/{org_id}/remediation/runbooks` — Create & list recovery runbooks
- `POST` / `GET /api/v1/organizations/{org_id}/remediation/runbooks/{id}/versions` — Manage runbook versions
- `POST /api/v1/organizations/{org_id}/remediation/runbooks/versions/{id}/approve` — Approve & lock immutable runbook version
- `GET /api/v1/organizations/{org_id}/remediation/incidents/{id}/recommendations` — Recommend approved runbooks for incident
- `POST` / `GET /api/v1/organizations/{org_id}/remediation/requests` — Create & list remediation requests
- `POST /api/v1/organizations/{org_id}/remediation/requests/{id}/dry-run` — Generate zero-mutation dry-run plan
- `POST /api/v1/organizations/{org_id}/remediation/requests/{id}/approve` — Separation-of-duties human approval
- `POST /api/v1/organizations/{org_id}/remediation/requests/{id}/execute` — Scoped execution + post-recovery verification
- `POST /api/v1/organizations/{org_id}/remediation/requests/{id}/compensate` — Reversible demo compensation
- `GET` / `PUT /api/v1/organizations/{org_id}/remediation/policy` — Recovery policy settings
- `POST /api/v1/organizations/{org_id}/remediation/emergency-stop` & `GET /safety-status` — Emergency stop & circuit breakers
- `GET /api/v1/organizations/{org_id}/remediation/analytics` — Recovery analytics

## Phase 7 Enterprise FinOps, SLO, Notifications, AI Copilot & Reports Endpoints
- `POST` / `GET /api/v1/organizations/{org_id}/enterprise/finops/resources` — Cloud resource inventory
- `POST /api/v1/organizations/{org_id}/enterprise/finops/billing/import-csv` & `GET /finops/billing` — Exact-cent CSV billing ingestion
- `GET /api/v1/organizations/{org_id}/enterprise/finops/recommendations` & `/finops/forecast` — Rightsizing & chronological cost forecast
- `POST` / `GET /api/v1/organizations/{org_id}/enterprise/finops/budgets` — Budget thresholds & utilization
- `POST` / `GET /api/v1/organizations/{org_id}/enterprise/slos` & `/slas` — SLI/SLO error budgets & advisory SLAs
- `POST` / `GET /api/v1/organizations/{org_id}/enterprise/notifications/channels`, `/notifications/emit`, `/notifications` — SSRF-safe channels & deduplicated notifications
- `POST /api/v1/organizations/{org_id}/enterprise/assistant/ask` & `/assistant/conversations` — Grounded AI Copilot
- `GET /api/v1/organizations/{org_id}/enterprise/reports/executive-summary`, `/reports/export.csv`, `/reports/export.pdf`, `/reports/schedules` — Enterprise reporting & exports
