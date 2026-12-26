# OpsSentinel AI — Phase 13 Integration Guide

Covers OpenTelemetry Collector ingestion, read-only Prometheus, read-only PostgreSQL observability, and GitHub operational intelligence.

## 1. OpenTelemetry (OTLP)
- **Collector Config:** `infrastructure/otel/otel-collector-config.yaml` (OTLP gRPC `:4317`, HTTP `:4318`, Prometheus exporter `:8889`).
- **Ingestion Endpoints (Tenant-Isolated, Redacted, Max 500 items/batch):**
  - `POST /api/v1/organizations/{org_id}/integrations/otel/metrics`
  - `POST /api/v1/organizations/{org_id}/integrations/otel/logs`
  - `POST /api/v1/organizations/{org_id}/integrations/otel/traces`
- Telemetry ingested via these endpoints is tagged `"telemetry_source": "instrumented_otel"` to distinguish it from `"simulated_demo"` traffic.

## 2. Read-Only Prometheus Connector
- **Allowlisted Templates:** `cpu_utilization`, `memory_utilization`, `disk_usage`, `request_rate`, `error_rate`, `latency_p95`, `service_availability`, `jvm_heap_used`, `postgres_connections`.
- **Security:** URL validated via `validate_monitoring_url(..., is_demo_target=False)` (SSRF & private-IP guard), 5s timeout, 2 MB response limit, blocked in `PUBLIC_DEMO_MODE`.
- **Endpoints:** `GET /integrations/prometheus/templates`, `POST /integrations/prometheus/query`.

## 3. Read-Only PostgreSQL Observability
- **Collector:** `backend/app/integrations/postgres_connector.py` (`collect_postgresql_health`).
- **Queries:** Aggregate `pg_stat_activity`, `pg_database_size`, `pg_stat_database`, `pg_locks`, and optional `pg_stat_statements` with `statement_timeout = 3000ms`. Never exposes SQL parameters or table rows.
- **Endpoint:** `POST /api/v1/organizations/{org_id}/integrations/postgresql/inspect` (blocked in `PUBLIC_DEMO_MODE`).

## 4. GitHub Operational Intelligence
- **Correlation Engine:** `POST /api/v1/organizations/{org_id}/integrations/deployments/correlate` links deployments with post-deployment anomalies within a configurable window (`5-240` min) and records `DeploymentAnomalyCorrelation` with `is_temporal_correlation_only = True`.
