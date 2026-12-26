# Project Roadmap — OpsSentinel AI

| Phase | Name | Key Deliverables | Status |
|---|---|---|---|
| **Phase 0** | Foundation | Environment check, Git/GitHub setup, docs, `.gitignore`, CI workflow, repo skeleton | VERIFIED |
| **Phase 1** | Core MVP | Auth (JWT + refresh), 10-role RBAC, multi-tenant orgs, audit logs, service registry, health monitoring, React SaaS shell | VERIFIED |
| **Phase 2** | Observability | Metrics collection, centralized logs with redaction, distributed tracing, demo microservices, dependency map | VERIFIED |
| **Phase 3** | AI & Reliability | Anomaly detection (6 models), early warnings, alert correlation, incident lifecycle, hybrid RCA, KB, analytics | VERIFIED |
| **Phase 4** | Deployment Safety | GitHub integration, HMAC webhooks, deployment lifecycle, 0-100 risk engine, approvals, canary demo, feature flags, DORA | VERIFIED |
| **Phase 5** | Security & Testing | Secret/SAST/dependency scanning (`pip-audit`), CycloneDX/SPDX SBOM, findings & exceptions, release gates, XXE-safe JUnit & flaky tests | VERIFIED |
| **Phase 6** | Recovery Automation | Versioned immutable runbooks, allowlisted actions, dry-run, separation-of-duties approvals, circuit breaker, emergency stop, verification | VERIFIED |
| **Phase 7** | Enterprise Features | FinOps exact-cent billing & forecasting, SLI/SLO/SLA & error budgets, SSRF-safe notifications, grounded AI copilot, CSV/PDF reports | VERIFIED |
| **Phase 8** | Production Prep | Alembic migrations, PostgreSQL pooling, Docker/Compose, K8s manifests, 5-job CI, benchmarks, security review, `v1.0.0-rc1` | VERIFIED |
| **Phase 9** | Final Product & Release | 17-step E2E workflow, 6-viewport UI/UX audit, 18 screenshots, Kind K8s CI job, ML/RCA eval, `v1.0.0-rc2` | VERIFIED |
| **Phase 10** | Release Audit & `v1.0.0` Prep | `pytest 9.2.0` CVE fix, SLO SQL optimization (`p99` 65.7ms), 30-scenario RCA eval, 6-model ML audit, `v1.0.0-rc3` | VERIFIED |
| **Phase 11** | Final Release & Adoption | `React.lazy` (-73.1% bundle), guided demo `/getting-started`, read-only adapters, `init_demo.py`, `v1.0.0` | VERIFIED |
| **Phase 12** | Public Demo & Portfolio | `PUBLIC_DEMO_MODE`, isolated ephemeral orgs, 429 rate limiting, Render/Vercel configs, 6-viewport E2E | VERIFIED (PR #4 Merged) |
| **Phase 13** | Real-World Integrations | OTLP ingestion, Prometheus/PostgreSQL connectors, unified timeline, Integration Health Center, noisy ML benchmark | VERIFIED (PR #5 Merged) |
| **Phase 14** | Enterprise Scalability | Distributed worker queue, Redis caching, composite DB indexes, backup/restore, load tests, System Health UI | VERIFIED (PR #6 Merged) |
| **Phase 15** | Final Release (`v1.1.0`) | Full 20-step acceptance matrix, multi-theme 6-viewport audit, final screenshots, portfolio & interview guides | VERIFIED |
