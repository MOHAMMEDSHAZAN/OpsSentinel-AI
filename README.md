# OpsSentinel AI

[![OpsSentinel AI CI](https://github.com/MOHAMMEDSHAZAN/OpsSentinel-AI/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/MOHAMMEDSHAZAN/OpsSentinel-AI/actions/workflows/ci.yml)
[![Release](https://img.shields.io/badge/Release-v1.0.0-38BDF8.svg)](https://github.com/MOHAMMEDSHAZAN/OpsSentinel-AI/releases/tag/v1.0.0)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

**AI-Powered Enterprise IT Reliability, Incident Management, DevSecOps, FinOps & Safe Remediation Platform**

**Developer:** Mohammed Shazan  
**GitHub:** [https://github.com/MOHAMMEDSHAZAN/OpsSentinel-AI](https://github.com/MOHAMMEDSHAZAN/OpsSentinel-AI)  
**License:** MIT

---

## Overview & Real-World Problems Addressed

Modern software organizations struggle with fragmented monitoring, alert fatigue, slow manual root cause investigation, risky releases, exposed credentials, flaky test suites, unverified cloud spend, and error-prone manual incident recovery.

**OpsSentinel AI** unifies these workflows into a single multi-tenant, RBAC-enforced platform built with **FastAPI, SQLAlchemy 2.0, Alembic, PostgreSQL 16, React 18, TypeScript, Tailwind CSS, Recharts, and React Flow**:

- **Multi-Tenant Security & 10-Role RBAC:** Strict `organization_id` isolation, JWT + refresh token rotation, session revocation, audit logs, SSRF defense, `defusedxml` XXE protection, and automatic secret redaction.
- **Full-Stack Observability:** Real-time host metrics (`psutil`), Prometheus `/metrics`, OpenTelemetry tracing, redacted log search with fingerprint deduplication, and interactive React Flow service topology.
- **AI Anomaly Detection & Hybrid RCA:** Compares 6 anomaly models (`static_threshold`, `moving_average`, `robust_zscore`, `isolation_forest`, `local_outlier_factor`, `random_forest`) and runs cycle-safe BFS/DFS Hybrid Root Cause Analysis with TF-IDF historical incident retrieval.
- **Deployment Safety & DevSecOps:** HMAC-SHA256 GitHub webhooks, 0–100 explainable release risk scoring, canary rollout simulation, DORA metrics, CycloneDX/SPDX SBOMs, SAST/secret/dependency scanning, and flaky test analytics.
- **Safe Human-Approved Remediation:** Immutable versioned runbooks, allowlisted local demo actions (zero arbitrary shell execution), SHA-256 bound dry-run plans, separation-of-duties approvals, circuit breakers, and emergency stop.
- **FinOps, SLO/SLA & Grounded AI Copilot:** Exact-cent billing ingestion, chronological cost forecasting, burn-rate SLO/SLA error budgets (`Insufficient Data` on missing telemetry), CSV/PDF executive reports, and a read-only Operations Copilot with deterministic fallback.

> **Data & Environment Distinction:** Local demo traffic, fault injection, and active demo recovery operate strictly on explicitly registered local demonstration targets. Production environments remain recommendation-only. External cloud billing (AWS/Azure/GCP) and Prometheus remote-read adapters are optional read-only integrations and remain inactive unless configured.

---

## System Architecture

```mermaid
flowchart TD
    Apps["Authorized Targets & 6-Service Demo Mesh"] --> Collect["Telemetry & Webhook Layer (Prometheus, OTel, HMAC-SHA256)"]
    Collect --> Store["PostgreSQL 16 (Alembic) + Redis / SQLite Dev"]
    Store --> Monitor["Observability, Logs & Trace Engine"]
    Store --> ML["6-Model Anomaly & Forecasting Engine"]
    Monitor --> RCA["Hybrid RCA Engine (BFS/DFS + TF-IDF KB)"]
    ML --> RCA
    Store --> Sec["Deployment Risk & DevSecOps Gates"]
    RCA --> Rem["Human-Approved Remediation (Dry-Run + Allowlist + Emergency Stop)"]
    Sec --> Rem
    Store --> Fin["FinOps, SLO Error Budgets & Grounded AI Copilot"]
    Monitor --> API["FastAPI API Gateway (/api/v1)"]
    RCA --> API
    Rem --> API
    Fin --> API
    API --> UI["React 18 + TypeScript Dashboard (Code-Split)"]
```

---

## Technology Stack & Database Architecture

- **Backend:** Python 3.13, FastAPI, SQLAlchemy 2.0, Pydantic v2, Alembic (`218647d2b2b0_initial_schema_phases_1_to_7.py`), `psycopg[binary]`, `PyJWT`, `bcrypt`, `defusedxml`, `psutil`, `prometheus-client`, `opentelemetry-sdk`
- **ML & Analytics:** Scikit-learn, NumPy, Pandas, SciPy
- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS, TanStack Query, React Router (`React.lazy` + `Suspense`), Recharts, React Flow, Lucide Icons
- **Database:** PostgreSQL 16 (connection pooling & timeouts) for Docker/Kubernetes/CI; SQLite for lightweight local dev and isolated tests
- **Infrastructure & CI:** Multi-stage non-root Dockerfiles, Docker Compose, Kubernetes manifests (`infrastructure/kubernetes/`), 6-job GitHub Actions CI (Backend + Alembic, PostgreSQL 16, Frontend, Docker Compose Smoke, Kind Kubernetes Cluster Smoke, `pip-audit` + `npm audit` + Gitleaks + Trivy)

---

## Application Screenshots

All 19 verified desktop (`1920x1080`, `1440x900`), laptop (`1366x768`), tablet (`1024x768`, `768x1024`), and mobile (`390x844`) screenshots are stored under [`docs/screenshots/`](docs/screenshots/).

| Landing Page | Executive Overview |
|---|---|
| ![Landing Page](docs/screenshots/01-landing-page.png) | ![Executive Overview](docs/screenshots/02-executive-overview.png) |

| Service Topology (React Flow) | Incident Management & Hybrid RCA |
|---|---|
| ![Service Topology](docs/screenshots/05-service-topology.png) | ![Incident Management](docs/screenshots/08-incident-management.png) |

| Guided Flagship Demo (`/getting-started`) | Mobile Responsive (`390x844`) |
|---|---|
| ![Guided Demo](docs/screenshots/19-guided-demo.png) | ![Mobile Layout](docs/screenshots/18-mobile-layout.png) |

---

## Installation & Quick Start

### 1. Windows / Linux / macOS Native Setup
```bash
git clone https://github.com/MOHAMMEDSHAZAN/OpsSentinel-AI.git
cd OpsSentinel-AI
cp .env.example .env
python scripts/setup.py
```

**Start Backend (`http://127.0.0.1:8000`):**
```bash
cd backend
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# Linux / macOS:
# source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

**Start Frontend (`http://127.0.0.1:5173`):**
```bash
cd frontend
npm install
npm run dev
```

### 2. Docker Compose (PostgreSQL 16 + Redis + Backend + Frontend)
```bash
cp .env.example .env
docker compose up -d --build
# Frontend: http://localhost:8080 | Backend: http://localhost:8000/api/v1/health
```

### 3. Kubernetes Demonstration (`infrastructure/kubernetes/`)
```bash
kubectl apply -f infrastructure/kubernetes/namespace.yaml
# Create opssentinel-secrets (never commit real secrets)
kubectl apply -k infrastructure/kubernetes/
```

---

## Flagship Demonstration Workflow

1. Register at `/register` and create an organization at `/organizations` (or run `python scripts/init_demo.py`).
2. Open **Getting Started & Demo** (`/getting-started`) and click **Run Flagship E2E Demo** to execute:
   - Demo service registration → Baseline telemetry → Controlled local latency fault injection → Anomaly detection → Incident & alert correlation → Hybrid RCA & dependency inspection → Runbook creation → Dry-run plan → Local demo recovery → Post-recovery SLO & executive report verification.

---

## Verified Test, Benchmark & ML/RCA Results

### Automated Testing & CI (`v1.0.0-rc4` / PR #1)
- **Backend Lint (`ruff check app tests ../scripts`):** `0` errors
- **Backend Tests (`pytest 9.2.0 --cov=app --cov-report=term-missing`):** **29 passed, 0 failed**, **88% total coverage**
- **Frontend Build (`tsc -b && vite build`):** Passed (`index` chunk reduced `-73.1%` from `1,064.93 kB` to `286.09 kB` via `React.lazy`)
- **Frontend Tests (`vitest --run`):** **6 passed, 0 failed**
- **GitHub Actions CI (Run `51942398546`):** All **6 / 6 jobs passed** (Backend + Alembic, PostgreSQL 16 Integration, Frontend, Docker Compose Smoke, Kind Kubernetes Cluster Smoke, Supply Chain & Secret Scanning).

### Performance Benchmarks (`scripts/benchmark.py`, in-process ASGI + SQLite, RSS `217.1 MB`)
| Endpoint | Mean (ms) | p50 (ms) | p95 (ms) | p99 (ms) | Throughput (req/s) |
| --- | ---: | ---: | ---: | ---: | ---: |
| `GET /api/v1/health` | 13.921 | 13.698 | 15.974 | 24.172 | 71.8 |
| `GET /api/v1/ready` | 15.826 | 15.325 | 25.261 | 36.418 | 63.2 |
| `GET /metrics` | 13.965 | 13.694 | 17.169 | 18.860 | 71.6 |
| `GET /organizations/{id}/enterprise/slos` | 32.480 | 29.340 | 51.670 | 65.731 | 30.8 |

### ML & Hybrid RCA Evaluation (`scripts/eval_ml_and_rca.py`)
- **6-Model ML Validation (60 chronological samples, 70/30 split):** `static_threshold` (F1 `0.9333`), `moving_average` (F1 `0.3636`), `robust_zscore` (F1 `0.5000`), `isolation_forest` (F1 `0.8235`), `local_outlier_factor` (F1 `0.7778`), `random_forest` (F1 `1.0000` on clean bimodal synthetic burst; see [FINAL_ML_EVALUATION.md](docs/FINAL_ML_EVALUATION.md) for limitations).
- **Hybrid RCA (30 labeled scenarios across 12 fault categories):** Tuning (6): `1.0` Top-1/Top-3/MRR (`17.64ms`); Held-out (24): `1.0` Top-1/Top-3/MRR (`17.43ms`).

---

## Development Phases (0–11) & Documentation

All 11 phases are documented in [PROJECT_ROADMAP.md](PROJECT_ROADMAP.md) and [DEVELOPMENT_PROGRESS.md](DEVELOPMENT_PROGRESS.md):
- [ARCHITECTURE.md](ARCHITECTURE.md) • [API_DOCUMENTATION.md](API_DOCUMENTATION.md) • [SECURITY.md](SECURITY.md) • [TESTING.md](TESTING.md) • [DEPLOYMENT.md](DEPLOYMENT.md) • [CONTRIBUTING.md](CONTRIBUTING.md)
- [docs/USER_QUICK_START.md](docs/USER_QUICK_START.md) • [docs/FINAL_RELEASE_AUDIT.md](docs/FINAL_RELEASE_AUDIT.md) • [docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md) • [docs/PORTFOLIO_CASE_STUDY.md](docs/PORTFOLIO_CASE_STUDY.md)

---

## Known Limitations
- Local Windows host lacks Docker Desktop; Docker Compose and Kind Kubernetes verification run on GitHub Actions Ubuntu runners.
- Active remediation is restricted to explicitly registered local demo targets; production environments are recommendation-only.
- External cloud billing and LLM providers are optional and fall back to local/simulated/deterministic behavior when unconfigured.
- No live multi-node cloud production or public SaaS environment is currently hosted.

---

## License & Author
Licensed under the **MIT License** ([LICENSE](LICENSE)). Built by **Mohammed Shazan**.
