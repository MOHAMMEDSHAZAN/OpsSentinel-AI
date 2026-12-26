# Technical Interview & System Design Q&A — OpsSentinel AI

## 30-Second Pitch
OpsSentinel AI is an enterprise reliability and DevSecOps control plane that unifies OpenTelemetry/Prometheus observability, 6-model anomaly detection, dependency-aware Hybrid Root Cause Analysis, deployment risk scoring, and human-approved remediation with strict multi-tenant RBAC.

## Key Engineering Tradeoffs & Q&A
1. **Why SQLite + PostgreSQL 16 dual support?**  
   SQLite enables zero-friction local development and fast unit testing, while Alembic migrations (`218647d2b2b0`, `c7a1f3d90e12`, `d4f8a21b9c34`) and `psycopg` connection pooling are verified against PostgreSQL 16 in CI.
2. **How is multi-tenant isolation enforced?**  
   Every operational table carries an indexed `organization_id` foreign key, every API route checks `OrganizationMember` + `Permission` via FastAPI dependencies, and `EnterpriseCache` namespaces every key by `organization_id`.
3. **Why separate `PUBLIC_DEMO_MODE` from production?**  
   Anonymous visitors receive ephemeral `public-demo-%` workspaces (`POST /auth/demo-session`) with `403` blocks on external monitoring targets, outbound webhooks, external integrations, host repo scans, and non-demo remediation, plus sliding-window rate limiting (`429`) and 24-hour retention cleanup.
4. **How does Hybrid RCA avoid blind correlation?**  
   It combines dependency graph leaf-failure weighting, trace/log/anomaly evidence, deployment temporal correlation (explicitly labeled as correlation, not causation), contradictory-evidence penalties, and an `insufficient_evidence` guard.
5. **How does background worker reliability work?**  
   Jobs persist in `background_jobs` with `idempotency_key` deduplication, bounded retries with `2^attempts` exponential backoff, `dead_letter` transition, worker heartbeats, stale-job recovery, and `SIGTERM` graceful shutdown.
