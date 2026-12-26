# System Design Guide — OpsSentinel AI

## 1. Problem & Architectural Choice
Modern engineering organizations suffer from fragmented observability, noisy alerts, slow manual RCA, unsafe releases, and unverified cloud spend. OpsSentinel AI implements a **modular monolith** in FastAPI (`backend/app/`) with clear domain boundaries (`auth`, `monitoring`, `observability`, `ml`, `incidents`, `deployments`, `security`, `testing_intel`, `remediation`, `enterprise`) backed by PostgreSQL 16 (with Alembic migrations) and Redis.

## 2. Database & Multi-Tenancy
- Every organization-scoped table carries `organization_id` and enforces 10-role RBAC on every endpoint via `require_org_permission(Permission.*)`.
- SQLite (`StaticPool` / local file) supports lightweight local development; PostgreSQL 16 with connection pooling (`pool_size=10`, `max_overflow=20`, `pool_timeout=30`) powers Docker Compose and Kubernetes deployments.

## 3. Core Algorithms & ML
- **Anomaly Detection (`app/ml/pipeline.py`, `detector.py`):** Compares 6 approaches on chronological 70/30 splits (`static_threshold`, `moving_average`, `robust_zscore`, `isolation_forest`, `local_outlier_factor`, `random_forest`) with cooldowns and hysteresis.
- **Hybrid RCA (`app/incidents/rca.py`):** Combines cycle-safe BFS/DFS dependency graph traversal, temporal correlation, log/trace evidence scoring, and TF-IDF + cosine similarity historical incident retrieval.
- **Safe Remediation (`app/remediation/engine.py`):** Enforces immutable versioned runbooks, allowlisted demo-only actions, SHA-256 bound dry-run plans, separation-of-duties approvals, circuit breakers, and emergency stop.
- **FinOps & SLOs (`app/enterprise/`):** Stores billing in exact integer cents (`amount_cents`), evaluates chronological holdout forecasts (MAE/RMSE), and treats missing SLI telemetry as `Insufficient Data` rather than 100%.

## 4. Scalability & Known Limits
- Telemetry tables support organization-scoped retention pruning (`POST /observability/retention/prune`).
- Compute-heavy ML training or high-volume telemetry ingestion can be extracted from `app/ml/` and `app/observability/` into independent workers behind Redis/Kafka without changing API contracts.
