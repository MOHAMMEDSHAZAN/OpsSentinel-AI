# OpsSentinel AI — Complete User Guide

[Project README](../README.md) · [Architecture](../ARCHITECTURE.md) · [API reference](../API_DOCUMENTATION.md) · [Security](../SECURITY.md) · [Screenshots](screenshots/)

This guide explains how to install, explore, demonstrate, and validate OpsSentinel AI. Start with a dedicated local organization and synthetic demo traffic. Do not use the application to test or remediate systems you do not own or have permission to monitor.

## 1. Choose a running mode

| Mode | Requirements | Purpose |
|---|---|---|
| Native local development | Git, Python 3.13, Node.js 22+ and npm | Fastest way to run on Windows without Docker; uses SQLite. |
| Docker Compose | Docker Engine/Desktop and Compose v2 | Containerized backend, frontend, PostgreSQL 16 and Redis; optional demo and observability profiles. |
| Kubernetes | Working cluster, kubectl and appropriate images/secrets | Deployment demonstration; Kind smoke-tested in CI, not a verified production deployment. |

Optional external services are not required for the local demo. No cloud subscription or paid AI API is needed to run deterministic functionality.

## 2. Install and run locally (Windows PowerShell)

Open a terminal in the folder where you want to clone the project:

```powershell
git clone https://github.com/MOHAMMEDSHAZAN/OpsSentinel-AI.git
cd OpsSentinel-AI
git switch develop
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

The backend reads `.env` from its working directory. Create a local-only backend configuration with an explicit SQLite database and a fresh random secret:

```powershell
$secret = .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"
@"
APP_ENV=development
DEBUG=true
DATABASE_URL=sqlite:///./opssentinel.db
SECRET_KEY=$secret
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
"@ | Set-Content -Encoding ascii .env
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Do not overwrite an existing configured `.env`; adapt it instead. Leave the backend running. Open a second PowerShell terminal at the repository root:

```powershell
cd frontend
npm ci
npm run dev -- --host 127.0.0.1
```

Open http://localhost:5173 in a browser. If Vite chooses another port, update the backend CORS origins or free port 5173 and restart.

## 3. Native setup on Linux/macOS

```bash
git clone https://github.com/MOHAMMEDSHAZAN/OpsSentinel-AI.git
cd OpsSentinel-AI
git switch develop
cd backend
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
# Only create .env on a fresh local installation:
if [ ! -f .env ]; then
  printf 'APP_ENV=development\nDEBUG=true\nDATABASE_URL=sqlite:///./opssentinel.db\nSECRET_KEY=%s\nCORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173\n' "$(python -c 'import secrets; print(secrets.token_hex(32))')" > .env
fi
alembic upgrade head
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

In a second terminal, from the repository root:

```bash
cd frontend
npm ci
npm run dev -- --host 127.0.0.1
```

### Local endpoints

| Address | Use |
|---|---|
| http://localhost:5173 | React application |
| http://localhost:8000/api/v1/health | API health |
| http://localhost:8000/api/v1/ready | Backend readiness |
| http://localhost:8000/docs | Interactive FastAPI OpenAPI documentation |
| http://localhost:8000/metrics | Prometheus-format API metrics |

The frontend defaults to `http://localhost:8000/api/v1`; set `VITE_API_BASE_URL` in `frontend/.env.local` if a different API address is needed. Restart after changing configuration. Never commit local environment files or real credentials.

## 4. Docker Compose

From the repository root, copy `.env.example` to `.env` with `Copy-Item .env.example .env` in PowerShell or `cp .env.example .env` in Bash. Preserve existing configuration. Replace all placeholder credentials, including `SECRET_KEY` and `POSTGRES_PASSWORD`, with secure values. Compose constructs its PostgreSQL connection from its configured database variables.

```bash
docker compose up -d --build
docker compose ps
docker compose logs -f backend
```

Frontend: http://localhost:8080. API: http://localhost:8000/api/v1/health.

Optional: start the demo profile with `docker compose --profile demo up -d --build`, or the observability profile with `docker compose --profile observability up -d --build` (Prometheus at http://localhost:9090). Stop with `docker compose down`; named database volumes are preserved. See [deployment documentation](../DEPLOYMENT.md) for cluster configuration. Keep development ports private; do not expose this stack publicly without a separate security review.

## 5. Create your workspace

1. Open the landing page, select Register and create your own account.
2. Sign in at `/login` and go to Organizations (`/organizations`).
3. Create an organization for testing and select it using the organization switcher. Data and permissions are scoped to the active organization.
4. Open the Dashboard (`/dashboard`) to view executive reliability, incident and cost data.
5. Add team members and assign only the required role through Members (`/members`). View audit history at `/audit-logs`.
6. Use the sidebar search, environment selector, notification center, theme toggle and responsive navigation to find modules.

### Enterprise roles

| Role | Typical responsibility |
|---|---|
| super_admin | Platform administration |
| org_admin | Tenant administration and member management |
| sre | Reliability monitoring, incidents and recovery |
| devops_engineer | Deployment and infrastructure workflows |
| software_developer | Service, logs, traces and test visibility |
| security_engineer | Security findings and auditing |
| cloud_engineer | Cloud infrastructure and cost optimization |
| incident_manager | Incident coordination and remediation |
| qa_engineer | Test reliability and release verification |
| read_only_auditor | Read-only compliance and audit access |

The backend permission matrix, not the UI, determines which operations each role can perform. See [RBAC definitions](../backend/app/core/rbac.py). A different authorized approver may be required for formal recovery execution.

## 6. Recommended first demonstration (no external integration)

Use a dedicated local demo organization, preferably with no existing incidents or service records.

1. Navigate to **Getting Started & Guided Flagship Demo** at `/getting-started`.
2. Click **Run Flagship E2E Demo** and watch the nine stages report status, actual elapsed time and outcome.
3. The runner registers demo service records, generates baseline mesh telemetry, injects temporary local order-service latency, detects anomalies, creates an incident, runs Hybrid RCA, creates a recovery runbook record and request, generates a dry-run plan, clears the injected fault via the demo fault API, then generates post-recovery telemetry and reads SLO/report data.
4. Review the resulting data in Metrics, Logs, Traces, Dependencies, Anomalies, Alerts, Incidents, Runbooks, Remediation and Reports.
5. Use the status and actual API result displayed for each stage; a completed API call does not guarantee that an anomaly was found or every SLO is healthy. The guided runner is not the formal human-approved execution workflow: it performs direct local demo fault cleanup. Use Section 8 for separate approval and execution.

An alternative local-only initializer is `scripts/init_demo.py`. Start the backend first, run from the repository root with the backend venv's Python, and set unique local-only `DEMO_ADMIN_EMAIL` and `DEMO_ADMIN_PASSWORD` environment values before running (the script has built-in demo defaults, which must never be used for production). Sign in using the values you chose. The script seeds a demo organization, service records and telemetry; repeated runs can create extra demo data.

## 7. Day-to-day feature walkthrough

| Page / route | What to do | Result to inspect |
|---|---|---|
| Services — `/services` | Register services, type, environment and owning team. | Tenant-scoped service inventory. |
| Monitoring — `/monitoring` | Configure and check an authorized health target. | Status, availability and latency history. SSRF protections may reject private or disallowed URLs. |
| Infrastructure — `/infrastructure` | Collect host utilization, generate local demo traffic and optionally inject a temporary demo-only fault. | CPU, RAM, disk and controlled synthetic telemetry. |
| Metrics — `/metrics` | Select service/metric and examine trends using available data. | Latency, errors and other metric points. |
| Logs — `/logs` | Search by severity, service or trace ID; use deduplication. | Redacted, grouped log events. |
| Traces — `/traces` | Select a trace and inspect spans. | Request waterfall and duration bottlenecks. |
| Dependencies — `/dependencies` | Inspect inferred/manual service relationships. | Interactive topology and affected services. |
| ML Models — `/ml-models` | Inspect available models and evaluation results. | Six approaches with different tradeoffs. |
| Anomalies — `/anomalies` | Run detection after collecting sufficient telemetry. | Anomaly candidates and evidence. |
| Alerts — `/alerts` | Review correlated alerts and severity. | Prioritized signals; investigate rather than treating all alerts as incidents. |
| Incidents — `/incidents` | Open an incident, identify affected services, review evidence and run Hybrid RCA. | Ranked causes, supporting evidence and dependency impact. |
| Knowledge Base — `/knowledge-base` | Record known incident symptoms, resolution and lessons. | Historical context for future RCA. |
| Analytics — `/analytics` | Review recorded incident trends. | Reliability and response metrics derived from existing records. |
| GitHub — `/github` | Configure an authorized account/repository integration and HMAC webhook secret. | Verified incoming repository events; setup alone does not prove delivery. |
| Deployments — `/deployments` | Register/review deployment activity and risk; check release gates and canary results. | Explainable risk and rollout status; canaries are simulated. |
| Feature Flags — `/feature-flags` | Manage demo flags and rollout controls. | Scoped flag changes; no automatic changes to external infrastructure. |
| DORA — `/dora` | Review recorded deployment and incident history. | Deployment frequency, lead time, change failure rate and recovery time where data supports them. |
| Security — `/security` | Scan an authorized workspace and triage redacted findings; review approved exceptions. | Scanner availability, findings and gate outcomes. |
| SBOM — `/sbom` | Generate/view component inventories. | CycloneDX 1.5 or SPDX 2.3 documents based on supported manifests. |
| Test Reliability — `/test-reliability` | Ingest valid JUnit XML from your own tests; add multiple runs. | Test outcomes, flaky patterns and regressions. |
| Runbooks — `/runbooks` | Create versioned recovery instructions using an allowed action. | Immutable versions and approval state. |
| Remediation — `/remediation` | Review request, dry-run, approvals and verification. | Scoped recovery status and audit evidence. |
| FinOps — `/finops` | Register resource costs/utilization; use billing ingestion API for CSV where no UI importer is available. | Cost breakdown, budgets and advisory rightsizing; distinguish simulated/imported costs. |
| SLOs — `/slos` | Define service targets and evaluate observed metrics. | SLI, SLO, error budgets and burn rate; missing telemetry is insufficient data. |
| Notifications — `/notifications` | Configure authorized alert channels; review emitted events. | Deduplicated notifications; external delivery requires valid configuration. |
| Copilot — `/copilot` | Ask about existing incidents, findings, costs or SLOs. | Read-only, tenant-scoped answers with internal record references; validate cited evidence. |
| Reports — `/reports` | Review executive summary and export supported CSV/PDF reports. | Portable operational summaries. |

## 8. Human-approved remediation (manual workflow)

For a separate test of the formal control path, use a local demo target and appropriate accounts.

- Create a runbook with a supported action (for example `reset_demo_fault` or `verify_demo_health`), applicable incident category, service type and risk.
- Review and approve the runbook version through authorized controls.
- Create a remediation request tied to an incident and demo environment; generate a dry-run to inspect the exact target and planned action.
- Obtain approval from a distinct authorized user when separation of duties applies. Never bypass approval or change a plan after approval.
- Execute the approved plan only where the backend allows it; inspect the recovery verification, new telemetry and audit entries.
- If a circuit breaker or emergency stop blocks execution, investigate before attempting further recovery. Production actions remain recommendation-only; arbitrary shell commands are not supported.

## 9. API, integrations and data provenance

Use the running application's `/docs` for exact request schemas and authentication. Sign in, use your access token via the authorization control, then call organization-scoped endpoints with your actual organization ID. Do not paste tokens into issues or screenshots.

- **Telemetry:** API metrics and host sampling are real local measurements. The built-in six-service mesh generates synthetic metrics, logs and trace spans for demonstrations.
- **GitHub:** Use only repositories and secrets you control; HMAC validates webhook events. Configure the callback reachable by GitHub only in a properly secured environment.
- **Cloud and Prometheus:** Inspect `GET /api/v1/organizations/{org_id}/enterprise/integrations/status`. Configured-but-unverified is not live integration success. Use only authorized read-only credentials/endpoints; unconfigured adapters remain inactive.
- **FinOps:** The billing CSV endpoint is `POST /api/v1/organizations/{org_id}/enterprise/finops/billing/import-csv`. Consult OpenAPI for upload/request shape and required fields. Monetary values use exact-cent processing; forecast and savings estimates are advisory.
- **AI:** The deterministic copilot does not require an external LLM. Never send confidential logs or credentials to unapproved providers.
- **Security:** An unavailable scanner is not a clean scan. Check availability and results separately; redaction is defense-in-depth, not a license to collect secrets.

## 10. Validation commands

From the relevant directories after setup:

```bash
# backend/ (with its virtual environment active)
ruff check app tests ../scripts
pytest --cov=app --cov-report=term-missing

# frontend/
npm run build
npm test -- --run
```

Optional, from the repository root using the backend environment: `python scripts/benchmark.py`, `python scripts/eval_ml_and_rca.py` and `python scripts/smoke_test.py`. Review their inputs and prerequisites first. Benchmarks and synthetic ML/RCA evaluations are not production reliability guarantees.

## 11. Troubleshooting

| Symptom | Action |
|---|---|
| Backend fails to connect to PostgreSQL | Native mode should use `DATABASE_URL=sqlite:///./opssentinel.db` in backend/.env unless PostgreSQL is deliberately configured. |
| CORS / network error | Confirm API health, frontend origin matches CORS, and VITE_API_BASE_URL points to the running API. Restart both services after configuration changes. |
| Migration error | Activate the correct backend venv, inspect DATABASE_URL and run `alembic upgrade head` from backend/. |
| Empty dashboard / Insufficient Data | Select the correct organization and generate or ingest telemetry, tests or billing records first. |
| 401 / 403 | Re-authenticate if expired; confirm tenant membership and required permissions. Do not bypass RBAC. |
| Demo stage fails | Inspect its error and backend logs, check permissions and service state, and use a fresh dedicated organization if necessary. |
| Local scanner unavailable | Install and configure the supported scanner if needed, then verify availability; built-in scanners remain distinct from external ones. |
| Docker services unhealthy | Check `docker compose ps` and `docker compose logs backend`; verify credentials, ports and migrations. |
| UI not loading | Check Vite console, browser network requests and whether another process owns the port. |

Stop native servers with Ctrl+C. Keep SQLite data if you want to retain the demo; deleting the database removes its records. Do not delete data or run cleanup commands on a shared or production workspace.

## 12. Further reading

- [All development phases](../PROJECT_ROADMAP.md), [development progress](../DEVELOPMENT_PROGRESS.md) and [changelog](../CHANGELOG.md)
- [Architecture](../ARCHITECTURE.md), [security](../SECURITY.md), [testing](../TESTING.md), [API](../API_DOCUMENTATION.md), [deployment](../DEPLOYMENT.md)
- [Portfolio case study](PORTFOLIO_CASE_STUDY.md), [final ML evaluation](FINAL_ML_EVALUATION.md), [known limitations](KNOWN_LIMITATIONS.md)
