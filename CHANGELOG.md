# Changelog — OpsSentinel AI

## [1.1.1] - 2026-12-26
### Fixed & Verified (Final Product Audit)
- Resolved **DEF-01** in `frontend/src/pages/DashboardPage.tsx` (corrected `/organizations/${orgId}/delivery/deployments` route, eliminating HTTP 404 console errors on Executive Overview).
- Resolved **DEF-02** in `README.md` (updated release badges, `main` CI run links, and Phase 0–15 documentation).
- Added `docs/COMPLETE_USER_GUIDE.md`, `docs/FINAL_PRODUCT_AUDIT.md`, and `docs/screenshots/final-audit/` (verified across 6 viewports and dark/light themes, `0` console/page errors).

## [1.1.0] - 2026-12-26
### Added & Finalized (Phase 15)
- Bumped `APP_VERSION` to `1.1.0` (`backend/app/core/config.py`) while preserving `v1.0.0`.
- Added Phase 15 end-to-end acceptance & release-artifact verification (`backend/tests/test_phase15_acceptance.py`, **45/45** backend tests passing, **87%** coverage).
- Verified dark & light themes, 9-step flagship E2E (`2034.1 ms`), 8 core modules, and 6 responsive viewports (`0` overflow) with final screenshots in `docs/screenshots/final/`.
- Completed final documentation: `docs/FINAL_ACCEPTANCE_MATRIX.md`, `docs/PHASE_15_REPORT.md`, `docs/FINAL_RELEASE_REPORT.md`, `docs/RESUME_BULLETS.md`, `docs/INTERVIEW_GUIDE.md`, `docs/LINKEDIN_LAUNCH_POST.md`.

## [1.3.0-phase14] - 2026-12-26
### Added & Improved
- Phase 14 Enterprise Scalability, Performance Engineering, Infrastructure Resilience & Production Hardening:
  - Alembic migration `d4f8a21b9c34` adding `background_jobs`, `worker_heartbeats`, `retention_execution_history`, and 5 composite tenant-scoped indexes across `metrics`, `logs`, `trace_spans`, `anomalies`, and `incidents`.
  - Distributed background worker engine (`backend/app/workers/queue.py`, `runner.py`) with idempotency keys, exponential backoff retries, `dead_letter` handling, stale job recovery, and graceful shutdown.
  - Tenant-scoped Redis caching layer (`backend/app/core/cache.py`) with stampede protection and hit/miss telemetry; fail-closed `REQUIRE_SHARED_DEMO_STATE` and `TRUST_PROXY_HEADERS` guards.
  - Self-observability API (`backend/app/api/v1/platform.py`), System Health & Performance Center UI (`frontend/src/pages/SystemHealthPage.tsx` at `/system-health`), backup/restore verification (`scripts/backup_and_restore.py`), concurrent load test (`scripts/load_test.py`), and Kubernetes worker/PDB/NetworkPolicy manifests.

## [1.2.0-phase13] - 2026-12-26
### Added & Improved
- Phase 13 Real-World Integrations, Advanced Observability & Explainable Operational Intelligence:
  - Alembic migration `c7a1f3d90e12` adding `integration_configs`, `integration_check_history`, and `deployment_anomaly_correlations`.
  - OpenTelemetry Collector config (`infrastructure/otel/otel-collector-config.yaml`) and OTLP-compatible metrics/logs/traces ingestion (`backend/app/integrations/otel_ingest.py`) with secret redaction and `"instrumented_otel"` provenance.
  - Authorized read-only Prometheus connector (`backend/app/integrations/prometheus_connector.py`) with 9 allowlisted PromQL templates and SSRF protection, plus read-only PostgreSQL aggregate observability (`backend/app/integrations/postgres_connector.py`).
  - Temporal deployment-to-anomaly correlation (`backend/app/integrations/github_correlation.py`), UTC-normalized Unified Operational Timeline (`backend/app/incidents/timeline.py`), explainable Hybrid RCA enhancements (`evidence_source_ids`, `insufficient_evidence` guard), and Grounded Copilot integration awareness.
  - Integration Health Center UI (`frontend/src/pages/IntegrationsPage.tsx` at `/integrations`) and expanded noisy/drifting 180-sample ML benchmark (`scripts/eval_ml_and_rca.py`).

## [1.1.0-phase12] - 2026-12-26
### Added & Improved
- Phase 12 Secure Public Demo Deployment & Portfolio Readiness:
  - `PUBLIC_DEMO_MODE` with isolated ephemeral workspaces (`POST /api/v1/auth/demo-session`), `public-demo-%` orgs, 4 seeded demo services, 15-min access JWTs, and 24-hour `prune_expired_demo_orgs` retention cleanup.
  - Backend security guards blocking external monitoring targets, outbound webhook notification channels, and non-demo remediation in public demo mode, plus sliding-window per-IP rate limiting (`HTTP 429`).
  - Frontend **"Try Isolated Public Demo"** entry on `LandingPage.tsx` and `AuthPage.tsx`, `Public Demo Sandbox` topbar badge in `AppLayout.tsx`, fixed `/enterprise/notifications` polling path, and runbook approval step in `OnboardingPage.tsx` (9/9 Flagship E2E steps passing in `1321 ms`).
  - Free-tier deployment configs (`render.yaml`, `frontend/vercel.json`), CI `PUBLIC_DEMO_MODE=true` smoke validation, `docs/PUBLIC_DEMO_GUIDE.md`, and `docs/PHASE_12_REPORT.md`.

## [1.0.0-rc4] - 2026-12-26
### Added & Improved
- Phase 11 Final Release, Guided Demo, DX & Open-Source Adoption:
  - Route-level `React.lazy` + `Suspense` code splitting in `frontend/src/App.tsx`, reducing initial JS bundle size from `1,064.93 kB` to `286.09 kB` (-73.1%).
  - Guided onboarding & flagship interactive demo page (`frontend/src/pages/OnboardingPage.tsx` at `/getting-started`).
  - Optional read-only external adapter status endpoint (`GET /api/v1/organizations/{org_id}/enterprise/integrations/status` in `backend/app/enterprise/adapters.py`) with SSRF validation.
  - Local demo initializer (`scripts/init_demo.py`), public demo architecture evaluation (`docs/PUBLIC_DEMO_ARCHITECTURE.md`), PR template, and portfolio case study (`docs/PORTFOLIO_CASE_STUDY.md`).

## [1.0.0-rc3] - 2026-12-26
### Fixed & Improved
- Phase 10 Final Release Audit & Optimization:
  - Resolved dev-only `PYSEC-2026-1845` by upgrading `pytest>=9.0.3,<10.0.0` (`9.2.0`) and `pytest-asyncio>=1.0.0,<2.0.0` (`1.5.0`), removing `--ignore-vuln` from CI `pip-audit`.
  - Optimized `evaluate_slo` (`backend/app/enterprise/slo.py`) with SQL `COUNT`/`CASE` aggregation, reducing `/enterprise/slos` p99 latency from `460.565ms` to `65.731ms`.
  - Enhanced Hybrid RCA (`backend/app/incidents/rca.py`) with recent deployment correlation and missing-telemetry contradictory penalties, achieving `1.0` Top-1/Top-3/MRR across 30 labeled scenarios (`17.43ms` mean latency).
  - Verified interactive shell controls (theme toggle, sidebar collapse) and 0 horizontal overflow across 6 viewports via Playwright, plus complete release audit and launch documentation.

## [1.0.0-rc2] - 2026-12-26
### Added
- Phase 9 Final Product Integration & Release Validation:
  - 17-step flagship incident-to-recovery E2E integration test (`backend/tests/test_phase9_e2e_and_coverage.py`, 28 backend tests total).
  - Ephemeral Kubernetes Kind cluster smoke test job (`k8s-kind-smoke`) in `.github/workflows/ci.yml`.
  - Data freshness indicator on Executive Overview (`DashboardPage.tsx`) and 6-viewport Playwright verification (`1920x1080` down to `390x844`, 0 overflow) with 18 refreshed screenshots in `docs/screenshots/`.
  - Reproducible held-out ML & Hybrid RCA evaluation script (`scripts/eval_ml_and_rca.py`) and updated portfolio documentation (`docs/SYSTEM_DESIGN_GUIDE.md`, `docs/PROJECT_DEMO_SCRIPT.md`, `docs/PHASE_9_REPORT.md`).

## [1.0.0-rc1] - 2026-12-24
### Added
- Phase 8 Production-Oriented Infrastructure Hardening:
  - Alembic configuration (`backend/alembic.ini`, `backend/migrations/env.py`) and full initial schema migration (`218647d2b2b0_initial_schema_phases_1_to_7.py`).
  - PostgreSQL connection pooling and timeout settings in `backend/app/db/session.py` and `backend/app/core/config.py` with `psycopg[binary]`.
  - Multi-stage non-root `backend/Dockerfile`, `frontend/Dockerfile` (Nginx), `demo-services/Dockerfile`, `.dockerignore`, `docker-compose.yml`, and `docker-compose.prod.yml`.
  - Restricted Kubernetes manifests under `infrastructure/kubernetes/` (Namespace, ConfigMap, example Secret, Backend/Frontend Deployments with probes/limits, Services, HPA, Kustomization).
  - Request ID (`X-Request-ID`) middleware, structured JSON HTTP request logging, and security response headers in `backend/app/main.py`.
  - Expanded 5-job GitHub Actions CI pipeline (Backend + Alembic, PostgreSQL 16 integration, Frontend build/tests, Docker Compose smoke test, `pip-audit`/`npm audit`/Gitleaks/Trivy).
  - Operational scripts (`scripts/setup.py`, `scripts/validate_env.py`, `scripts/smoke_test.py`, `scripts/benchmark.py`, `scripts/backup_postgres.sh`) and Phase 8 release documentation.

## [0.7.0] - 2026-12-24
### Added
- Phase 7 Enterprise Intelligence: FinOps cloud inventory, exact-cent CSV billing import, rightsizing recommendations, chronological cost forecasting (MAE/RMSE), budget alerts, SLI/SLO/SLA & error budget engine, SSRF-safe notification center, prompt-injection-resistant Grounded AI Copilot, CSV/PDF executive report exports, and 5 new React dashboards.

## [0.6.0] - 2026-12-24
### Added
- Phase 6 Safe Remediation & Recovery Automation: versioned immutable runbooks, allowlisted demo-only action registry, zero-mutation dry-run planner with SHA-256 fingerprint binding, separation-of-duties human approvals, policy engine (production recommendation-only), circuit breakers, persistent emergency stop, automatic post-recovery verification, compensation, analytics, and 2 new React dashboards.

## [0.5.0] - 2026-12-24
### Added
- Phase 5 DevSecOps & Intelligent Software Testing: scanner availability registry, redacted secret detection, SAST pattern scanner, `pip-audit` dependency scanning, CycloneDX 1.5 & SPDX 2.3 SBOM generation, 7-state findings lifecycle with expiring exceptions, deployment security gates, XXE-safe `defusedxml` JUnit XML ingestion, alternation-based flaky test detection, regression analysis, and 3 new React dashboards.

## [0.4.0] - 2026-12-23
### Added
- Phase 4 Deployment Safety & GitHub Integration: GitHub integrations & authorized repositories, constant-time HMAC-SHA256 webhook engine with `delivery_id` deduplication, deployment lifecycle state machine, explainable 0–100 risk engine, pre-deployment validation, separation-of-duties approval workflow, local canary rollout simulator, post-deployment health verification, deployment-to-incident correlation, read-only rollback recommendations, feature flags, DORA metrics, and 4 new React dashboards.

## [0.3.0] - 2026-12-23
### Added
- Phase 3 AI Reliability & RCA: ML pipeline (6 models with chronological splits), hybrid anomaly detection with cooldowns, early failure warnings, fingerprinted alert deduplication & dependency-based correlation, full incident lifecycle, cycle-safe BFS/DFS Hybrid RCA, TF-IDF Historical Knowledge Base, MTTD/MTTA/MTTR analytics, 6 new React dashboards, and `docs/` engineering guides.
- Telemetry retention pruning (`POST /observability/retention/prune`) and `.gitignore` `/lib/` fix so `frontend/src/lib/api.ts` is tracked.

## [0.2.0] - 2026-12-23
### Added
- Phase 2 Observability: Prometheus `/metrics`, OpenTelemetry tracer, metrics ingestion/query, centralized logs with automatic secret redaction & fingerprint deduplication, distributed trace spans, automatic service dependency inference, `psutil` host infrastructure collection, 6 interconnected demo microservices, and TTL-bounded local fault injection.
- Phase 2 Frontend pages: Metrics Explorer, Logs Explorer, Trace Explorer, Service Dependency Map, and Infrastructure & Demo Mesh.
- Phase 1 Hardening tests (`test_phase1_hardening.py`) and Phase 2 tests (`test_phase2_observability.py`).

## [0.1.0] - 2026-12-23
### Added
- Phase 0 repository initialization, documentation suite, `.gitignore`, MIT `LICENSE`, `.env.example`, and GitHub Actions CI workflow.
