# OpsSentinel AI

[![OpsSentinel AI CI](https://github.com/MOHAMMEDSHAZAN/OpsSentinel-AI/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/MOHAMMEDSHAZAN/OpsSentinel-AI/actions/workflows/ci.yml)
[![Release](https://img.shields.io/badge/Release-v1.1.1-34D399.svg)](https://github.com/MOHAMMEDSHAZAN/OpsSentinel-AI/releases/tag/v1.1.1)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

**AI-Powered Enterprise IT Reliability, Incident Management, DevSecOps, FinOps & Safe Remediation Platform**

**Developer:** Mohammed Shazan  
**GitHub:** [https://github.com/MOHAMMEDSHAZAN/OpsSentinel-AI](https://github.com/MOHAMMEDSHAZAN/OpsSentinel-AI)  
**License:** MIT  
**Release status:** Stable **`v1.1.1`** published on `main` (`v1.0.0` and `v1.1.0` preserved), completing all **16 numbered phases (Phase 0–15)** with full acceptance matrix, final audit report, multi-theme screenshots, and portfolio guides.

[Complete User Guide](docs/COMPLETE_USER_GUIDE.md) · [Quick Start](#installation--quick-start) · [All Features](#feature-catalog) · [Development Phases](#development-phases-015) · [Screenshots](#application-screenshots) · [Results](#verified-test-benchmark--mlrca-results)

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

## Feature Catalog

| Module | Features and practical value | UI route |
|---|---|---|
| Executive dashboard | Service health, operational summaries, trends and incident visibility for engineering leads | `/dashboard` |
| Workspace & access control | Registration, JWT sessions, rotating refresh tokens, logout, password change, organization isolation and ten backend-enforced roles | `/organizations`, `/members`, `/audit-logs` |
| Service registry & monitoring | Service ownership, environment labels, authorized HTTP health checks, availability and latency | `/services`, `/monitoring` |
| Metrics & infrastructure | Real API and host telemetry (CPU, memory, disk), metrics exploration and local demo fault controls | `/metrics`, `/infrastructure` |
| Log intelligence | Centralized log search, credential redaction, fingerprints and trace correlation | `/logs` |
| Trace & topology analysis | Distributed trace waterfall, dependency graph and downstream impact exploration | `/traces`, `/dependencies` |
| AI anomaly detection | Six statistical/ML algorithms, anomaly evidence and alert correlation | `/ml-models`, `/anomalies`, `/alerts` |
| Incident management | Incident severity and lifecycle, Hybrid RCA, historical knowledge retrieval and reliability analytics | `/incidents`, `/knowledge-base`, `/analytics` |
| DevOps & delivery intelligence | HMAC-verified GitHub webhooks, deployment history, risk score, approvals, simulated canaries and feature flags, DORA metrics | `/github`, `/deployments`, `/feature-flags`, `/dora` |
| DevSecOps | Secret detection, SAST, dependency scanning, scanner availability, findings, expiring exceptions, policy and release gates | `/security` |
| Software supply chain | CycloneDX 1.5 and SPDX 2.3 SBOM generation from supported dependency manifests | `/sbom` |
| QA reliability | XXE-safe JUnit XML ingestion, test run history, flaky tests and regressions | `/test-reliability` |
| Safe remediation | Versioned runbooks, dry-run, separation of duties, allowlisted local execution, emergency stop, verification | `/runbooks`, `/remediation` |
| Cloud FinOps | Resource inventory, exact-cent billing import API, budgets, utilization-based rightsizing and chronological forecasts | `/finops` |
| SLO & SLA | Availability, latency and error-rate SLIs, error budget consumption, burn rate, advisory SLA evaluation | `/slos` |
| Notification center | Authorized Slack/Teams/webhook channel configuration, SSRF controls and alert deduplication | `/notifications` |
| Operations Copilot | Read-only deterministic assistant with internal record citations and redaction safeguards | `/copilot` |
| Reporting | Executive summaries, CSV/PDF exports and report schedules | `/reports` |
| Integration Health Center | OTLP ingestion status, read-only Prometheus/PostgreSQL checks and unified UTC timeline | `/integrations` |
| System Health & Workers | Self-observability for DB, Redis cache, API process, background workers and retention history | `/system-health` |
| Guided demo & UX | Nine-stage local demo, isolated `PUBLIC_DEMO_MODE`, light/dark themes, global module search and code-split routes | `/getting-started` |

### Who can use it?

Site Reliability Engineers, DevOps Engineers, software developers, security teams, QA engineers, cloud engineers, incident managers, organization administrators and auditors. Each role receives a limited set of backend-enforced permissions. See the [complete user guide](docs/USER_QUICK_START.md#5-create-your-workspace) and [role definitions](backend/app/core/rbac.py).

### Example use case: service reliability incident

An SRE registers an order API, generates or ingests telemetry, observes elevated latency and an anomaly, inspects logs and request traces, correlates alerts into an incident, and reviews ranked root-cause candidates. A separate authorized reviewer can approve a scoped dry-run recovery plan in a **local demo** environment. Post-recovery telemetry and reports provide evidence of the outcome. External production recovery remains advisory.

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

## Midnight Signal visual refresh

An original design refresh introduces a midnight-blue and cyan theme, geometric workflow illustration,
consistent display typography, redesigned login and registration surfaces, and shared cards, navigation,
tables, chart labels and form controls across the protected application routes. Light and dark workspace
modes remain supported. Existing screenshots below are historical until a refreshed browser capture is
available. The design draws on general modern AI/SaaS visual conventions, not copied commercial template assets.
All existing service, reliability, security, FinOps and recovery workflows remain connected to the original API.

See [Visual design and verification](docs/VISUAL_REFRESH.md) for the scope and testing status.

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

**Recommended:** follow the [complete user guide](docs/USER_QUICK_START.md) for exact Windows PowerShell and Linux/macOS commands, configuration, Docker, all UI modules, and troubleshooting.

Requirements: Git, Python 3.13, Node.js 22+ and npm. Docker is optional for native SQLite development.

```bash
git clone https://github.com/MOHAMMEDSHAZAN/OpsSentinel-AI.git
cd OpsSentinel-AI
```

### Native setup (Windows without Docker)
1. Follow [Windows setup](docs/USER_QUICK_START.md#2-install-and-run-locally-windows-powershell) or [Complete User Guide](docs/COMPLETE_USER_GUIDE.md) to create the backend virtual environment, install requirements, set `SECRET_KEY`, run `alembic upgrade head`, and start Uvicorn (`127.0.0.1:8000`).
2. Start the background worker in a second terminal: `.\.venv\Scripts\python.exe -m app.workers.runner`.
3. In a third terminal, enter `frontend/`, run `npm ci` and `npm run dev`, then open **http://127.0.0.1:5173**.

For macOS/Linux, follow the [native Bash instructions](docs/USER_QUICK_START.md#3-native-setup-on-linuxmacos).

### Docker Compose
Copy `.env.example` to `.env` in the repository root and replace placeholder secrets and database credentials before starting.

```bash
docker compose up -d --build
docker compose ps
```

Frontend: http://localhost:8080. API: http://localhost:8000/api/v1/health. Optional demo or observability profiles are described in the [Docker guide](docs/USER_QUICK_START.md#4-docker-compose).

### Kubernetes
See [deployment documentation](DEPLOYMENT.md) and [Kubernetes manifests](infrastructure/kubernetes/). Configure authorized images and secrets before applying manifests. The cluster integration has been smoke-tested in an ephemeral Kind cluster, not a live production environment.

| Local endpoint | Purpose |
|---|---|
| http://localhost:5173 | Native frontend |
| http://localhost:8080 | Containerized frontend |
| http://localhost:8000/docs | Interactive OpenAPI documentation |
| http://localhost:8000/api/v1/health | API health |
| http://localhost:8000/api/v1/ready | Readiness |
| http://localhost:8000/metrics | Prometheus metrics |

---

## Flagship Demonstration Workflow

1. Register at `/register`; create and select a dedicated local organization at `/organizations`.
2. Open **Getting Started & Guided Flagship Demo** (`/getting-started`) and click **Run Flagship E2E Demo**.
3. Follow the nine live API stages: demo service registration → baseline telemetry → controlled order-service latency fault → anomaly detection → incident and alert inspection → Hybrid RCA and dependencies → runbook creation → dry-run and direct local demo fault cleanup → post-recovery telemetry and SLO/report inspection.
4. Open the related dashboard modules to inspect the actual results. Missing data and unsuccessful steps must not be treated as successful recovery.
5. To demonstrate formal human approvals and separation of duties, follow the [manual remediation workflow](docs/USER_QUICK_START.md#8-human-approved-remediation-manual-workflow). The guided demo uses direct demo-fault cleanup; it does not itself exercise formal approval and execution.

See [the complete walkthrough](docs/USER_QUICK_START.md#6-recommended-first-demonstration-no-external-integration) for details. The separate Phase 9 automated end-to-end test covers the 17-step incident-to-recovery workflow including human-approved recovery.

---

## Verified Test, Benchmark & ML/RCA Results

### Automated Testing & CI (Phase 15 Local Verification + Phase 14 `main` CI)
- **Backend Lint (`ruff check app tests ../scripts`):** `0` errors
- **Backend Tests (`pytest 9.2.0 --cov=app --cov-report=term-missing`):** **45 passed, 0 failed**, **87% total coverage** (across all 16 phases)
- **Frontend Build (`tsc -b && vite build`):** Passed (`16.48s`, initial `index` chunk `288.77 kB` / `88.75 kB` gzip via `React.lazy`)
- **Frontend Tests (`vitest --run`):** **6 passed, 0 failed**
- **Concurrent Load Test (`scripts/load_test.py`):** `117.49` req/s (`c=4`, `p99=72.98 ms`) and `122.25` req/s (`c=8`, `p99=89.40 ms`), `0.0` error rate, `212.23 MB` RSS
- **Browser E2E & 6-Viewport Audit (Playwright):** 9/9 Flagship E2E (`2034.1 ms`), 8 modules + dark/light themes verified (`0` page errors), `0` horizontal overflow across `1920x1080` down to `390x844` (screenshots in `docs/screenshots/final/`)
- **GitHub Actions CI (Phase 14 PR #6 Run `51978796315`):** All **6 / 6 jobs passed** (Backend + Alembic, PostgreSQL 16 Integration, Frontend, Docker Compose Smoke, Kind Kubernetes Cluster Smoke, Supply Chain & Secret Scanning).

### Performance Benchmarks (`scripts/benchmark.py`, in-process ASGI + SQLite, RSS `217.1 MB`)
| Endpoint | Mean (ms) | p50 (ms) | p95 (ms) | p99 (ms) | Throughput (req/s) |
| --- | ---: | ---: | ---: | ---: | ---: |
| `GET /api/v1/health` | 13.921 | 13.698 | 15.974 | 24.172 | 71.8 |
| `GET /api/v1/ready` | 15.826 | 15.325 | 25.261 | 36.418 | 63.2 |
| `GET /metrics` | 13.965 | 13.694 | 17.169 | 18.860 | 71.6 |
| `GET /api/v1/organizations/{id}/enterprise/slos` | 32.480 | 29.340 | 51.670 | 65.731 | 30.8 |

### ML & Hybrid RCA Evaluation (`scripts/eval_ml_and_rca.py`)
- **6-Model ML Validation (60 chronological samples, 70/30 split):** `static_threshold` (F1 `0.9333`), `moving_average` (F1 `0.3636`), `robust_zscore` (F1 `0.5000`), `isolation_forest` (F1 `0.8235`), `local_outlier_factor` (F1 `0.7778`), `random_forest` (F1 `1.0000` on clean bimodal synthetic burst; see [FINAL_ML_EVALUATION.md](docs/FINAL_ML_EVALUATION.md) for limitations).
- **Hybrid RCA (30 labeled scenarios across 12 fault categories):** Tuning (6): `1.0` Top-1/Top-3/MRR (`17.64ms`); Held-out (24): `1.0` Top-1/Top-3/MRR (`17.43ms`). These are controlled synthetic experiments, not measured accuracy on production incidents.

---

## Development Phases (0–15)

All **16 phases** (numbered 0 through 15) are implemented and documented. Historical results are recorded in [PROJECT_ROADMAP.md](PROJECT_ROADMAP.md) and [DEVELOPMENT_PROGRESS.md](DEVELOPMENT_PROGRESS.md).

| Phase | Milestone | Implemented functionality |
|---:|---|---|
| 0 | Foundation | Project structure, Git branches, architecture, environment templates, contribution and security documentation, CI baseline. |
| 1 | Core MVP | Authentication, session rotation/revocation, 10-role RBAC, tenant isolation, service CRUD, SSRF-safe monitoring and audit logs. |
| 2 | Observability | Prometheus metrics, OpenTelemetry tracing, redacted logs, dependencies, host sampling, 6-service demo mesh and TTL-limited faults. |
| 3 | AI reliability & incident management | Six anomaly models, alert correlation, early warning, incident lifecycle, Hybrid RCA, knowledge base and analytics. |
| 4 | DevOps intelligence | GitHub webhook validation, deployment lifecycle, 0–100 release risk, approvals, simulated canary and flags, DORA analytics. |
| 5 | DevSecOps & testing | Secret/SAST/dependency scans, scanner availability, SBOM, findings lifecycle, exceptions, gates, safe JUnit XML parsing and flaky test detection. |
| 6 | Safe recovery | Versioned runbooks, scoped allowlisted actions, bound dry-run, human approval, circuit breaker, emergency stop and verification. |
| 7 | Enterprise intelligence | FinOps inventory/billing/forecast/budgets, SLO/SLA budgets, notifications, grounded Copilot, CSV/PDF reporting. |
| 8 | Production-oriented foundations | Alembic, PostgreSQL pooling, Dockerfiles/Compose, Kubernetes, wider CI, security audit, benchmarks and RC1. |
| 9 | Complete product integration | Premium responsive design, interactive charts/topology, 17-step E2E acceptance, six viewport audit, 18 screenshots, Kind CI and RC2. |
| 10 | Release validation | Dev dependency advisory resolved, SQL aggregation optimization, expanded six-model benchmark and 30 RCA scenarios, RC3. |
| 11 | Developer experience & adoption | Guided demo, initializer and setup scripts, optional integration status, lazy-loaded routes, 19 screenshots, portfolio/open-source docs and `v1.0.0` |
| 12 | Public demo & portfolio readiness | `PUBLIC_DEMO_MODE`, isolated ephemeral workspaces, per-IP rate limiting, 24h cleanup, Render/Vercel configs (`render.yaml`, `frontend/vercel.json`) — merged in PR #4 |
| 13 | Real-world integrations & explainability | OTLP ingestion (`otel-collector-config.yaml`), read-only Prometheus/PostgreSQL connectors, unified timeline, Integration Health Center (`/integrations`), noisy ML benchmark — merged in PR #5 |
| 14 | Enterprise scalability & hardening | Distributed worker queue, Redis caching, composite DB indexes (`d4f8a21b9c34`), backup/restore, load tests, K8s worker/PDB/NetworkPolicy, System Health Center (`/system-health`) — merged in PR #6 |
| 15 | Final release & portfolio launch (`v1.1.0` / `v1.1.1`) | Full 20-step acceptance matrix, multi-theme 6-viewport audit, final screenshots (`docs/screenshots/final-audit/`), resume/interview/launch guides |

**Release tracking:** [main](https://github.com/MOHAMMEDSHAZAN/OpsSentinel-AI/tree/main) is the default branch hosting stable [`v1.1.1`](https://github.com/MOHAMMEDSHAZAN/OpsSentinel-AI/releases/tag/v1.1.1) (preserving [`v1.0.0`](https://github.com/MOHAMMEDSHAZAN/OpsSentinel-AI/releases/tag/v1.0.0) and [`v1.1.0`](https://github.com/MOHAMMEDSHAZAN/OpsSentinel-AI/releases/tag/v1.1.0)); `develop` is synchronized with `main`.

## Documentation & Developer Resources

| Document | Contents |
|---|---|
| [Complete User Guide](docs/COMPLETE_USER_GUIDE.md) / [Quick Start](docs/USER_QUICK_START.md) | OS-specific installation, workspace setup, every module, worker startup, troubleshooting |
| [Final Product Audit](docs/FINAL_PRODUCT_AUDIT.md) / [Acceptance Matrix](docs/FINAL_ACCEPTANCE_MATRIX.md) | Final defect register, regression evidence & release readiness verdicts |
| [Architecture](ARCHITECTURE.md) | Components, services and design decisions |
| [API documentation](API_DOCUMENTATION.md) | REST interfaces and API usage |
| [Security](SECURITY.md) | Security mechanisms and reporting |
| [Testing](TESTING.md) | Automated tests and validation strategy |
| [Deployment](DEPLOYMENT.md) | Container and cluster instructions |
| [Roadmap](PROJECT_ROADMAP.md) / [Progress](DEVELOPMENT_PROGRESS.md) | All 16 milestones (Phase 0–15) and historical verification |
| [Final Release Report](docs/FINAL_RELEASE_REPORT.md) / [Phase 15 Report](docs/PHASE_15_REPORT.md) / [Acceptance Matrix](docs/FINAL_ACCEPTANCE_MATRIX.md) | `v1.1.0` release & functional acceptance evidence |
| [Resume Bullets](docs/RESUME_BULLETS.md) / [Interview Guide](docs/INTERVIEW_GUIDE.md) / [LinkedIn Post](docs/LINKEDIN_LAUNCH_POST.md) | Portfolio & technical interview preparation |
| [Worker Architecture](docs/BACKGROUND_WORKER_ARCHITECTURE.md) / [Performance Benchmarks](docs/PERFORMANCE_BENCHMARKS.md) | Background workers, DB indexes, backups & load benchmarks |
| [Integration Guide](docs/INTEGRATION_GUIDE.md) / [ML Benchmark](docs/ML_BENCHMARK_REPORT.md) | OTLP, Prometheus, PostgreSQL setup & noisy/drifting ML benchmark |
| [Public Demo Guide](docs/PUBLIC_DEMO_GUIDE.md) | `PUBLIC_DEMO_MODE` security boundaries & Render/Neon/Vercel deployment |
| [ML Evaluation](docs/FINAL_ML_EVALUATION.md) | Synthetic experiments, methodology and limitations |
| [Case Study](docs/PORTFOLIO_CASE_STUDY.md) | Portfolio narrative and engineering tradeoffs |
| [Known Limitations](docs/KNOWN_LIMITATIONS.md) | Unsupported and unverified capabilities |
| [Contributing](CONTRIBUTING.md) / [Changelog](CHANGELOG.md) | Contribution process and change history |

### Repository structure

```text
OpsSentinel-AI/
├── backend/                   FastAPI, SQLAlchemy, Alembic, tests
├── frontend/                  React, TypeScript, Vite, UI tests
├── demo-services/             Local demonstration services
├── infrastructure/kubernetes/ Kubernetes manifests
├── observability/prometheus/  Prometheus configuration
├── scripts/                   Setup, demo, evaluation and benchmarking
├── docs/                      User guides, audits and screenshots
├── .github/workflows/         Automated CI and security checks
├── docker-compose.yml         Containerized development stack
└── README.md                  Project entry point
```

### Run the verification suite

With dependencies installed and the backend virtual environment active:

```bash
# backend/
ruff check app tests ../scripts
pytest --cov=app --cov-report=term-missing

# frontend/
npm run build
npm test -- --run
```

See the [verification history](https://github.com/MOHAMMEDSHAZAN/OpsSentinel-AI/actions) and [`v1.1.1` passing `main` CI run](https://github.com/MOHAMMEDSHAZAN/OpsSentinel-AI/actions/runs/51988719255) (6/6 jobs passed).

---

## Known Limitations
- Controlled synthetic and local benchmarks do not establish live multi-node cloud production SLAs or real-world ML accuracy.
- Benchmark measurements are in-process ASGI + SQLite; production load, multi-node reliability and real-world ML accuracy are not established.
- External scanner and adapter availability depends on configuration. Unavailable or configured-but-unverified does not mean successful integration.
- Local Windows host lacks Docker Desktop; Docker Compose and Kind Kubernetes verification run on GitHub Actions Ubuntu runners.
- Active remediation is restricted to explicitly registered local demo targets; production environments are recommendation-only.
- External cloud billing and LLM providers are optional and fall back to local/simulated/deterministic behavior when unconfigured.
- No live multi-node cloud production or public SaaS environment is currently hosted.

---

## License & Author
Licensed under the **MIT License** ([LICENSE](LICENSE)). Built by **Mohammed Shazan**.
