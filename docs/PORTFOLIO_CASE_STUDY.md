# Portfolio Case Study — OpsSentinel AI

## 1. Business Problem & Solution
Modern enterprise engineering teams face fragmented telemetry, noisy alerts, slow root cause investigation, risky deployments, and cloud overprovisioning. **OpsSentinel AI** unifies observability, 6-model anomaly detection, cycle-safe BFS/DFS Hybrid RCA, release risk gating, DevSecOps scanning, human-approved remediation, FinOps, and SLO error budgets inside a multi-tenant FastAPI + React/TypeScript platform.

## 2. Technical Architecture & Trade-offs
- **Modular Monolith (`backend/app/`):** Cleanly separates `auth`, `monitoring`, `observability`, `ml`, `incidents`, `deployments`, `security`, `testing_intel`, `remediation`, and `enterprise` domains over SQLAlchemy 2.0 + Alembic + PostgreSQL 16 (with SQLite for fast local dev).
- **Frontend Performance (`React.lazy` + `Suspense`):** Code-splitting reduced initial JS bundle size by **73.1%** (`1,064.93 kB` → `286.09 kB`).
- **Safety Boundaries:** Production remediation is disabled by default (recommendation-only); active actions require immutable runbooks, SHA-bound dry-run plans, separation-of-duties human approvals, circuit breakers, and an emergency stop.

## 3. Verified Engineering Outcomes
- **35 Backend Tests** (88% coverage) + **6 Frontend Tests** + **Isolated Public Demo Sandbox (`PUBLIC_DEMO_MODE`)** + **9-Step Flagship Browser E2E (`1321 ms`)** + **30-Scenario Hybrid RCA Evaluation** (1.0 Top-1/Top-3/MRR on controlled scenarios) + **6-Job GitHub Actions CI** (PostgreSQL 16, Docker Compose, Kind Kubernetes, `pip-audit`, Gitleaks, Trivy).
