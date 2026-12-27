# OpsSentinel AI — Complete User Guide (v1.1.1)

## 1. Prerequisites & Download
- **Git**, **Python 3.13+**, **Node.js 22+**, and optionally **Docker Desktop** / **PostgreSQL 16** / **Redis**.
- Clone the repository:
  ```powershell
  git clone https://github.com/MOHAMMEDSHAZAN/OpsSentinel-AI.git
  cd OpsSentinel-AI
  ```

## 2. Environment Setup & Database Migrations
1. Copy `.env.example` to `.env` and set a strong `SECRET_KEY` (at least 32 characters).
2. Create the Python virtual environment and run Alembic migrations:
   ```powershell
   cd backend
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   .\.venv\Scripts\alembic.exe upgrade head
   ```
3. Install frontend dependencies:
   ```powershell
   cd ..\frontend
   npm install
   ```

## 3. Starting All Components (Windows PowerShell)
- **Backend API (`http://127.0.0.1:8000`, Swagger `/docs`):**
  ```powershell
  cd backend
  .\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000
  ```
- **Background Worker:**
  ```powershell
  cd backend
  .\.venv\Scripts\python.exe -m app.workers.runner
  ```
- **Frontend (`http://127.0.0.1:5173`):**
  ```powershell
  cd frontend
  npm run dev
  ```
- **Public Demo Mode (Optional):** Set `$env:PUBLIC_DEMO_MODE="true"` before launching `uvicorn` to enable the one-click **"Try Isolated Public Demo"** sandbox.

## 4. Core Workflows
1. **Authentication & Organizations (`/login`, `/register`, `/organizations`, `/members`):** Register an account, create an organization, and assign any of the 10 RBAC roles.
2. **Guided Flagship Demo (`/getting-started`):** Click **Run Flagship E2E Demo** to execute the 9-stage incident-to-recovery walkthrough against your active organization.
3. **Observability (`/monitoring`, `/infrastructure`, `/metrics`, `/logs`, `/traces`, `/dependencies`, `/services`):** Register services, inspect live CPU/RAM/disk telemetry, search redacted logs, inspect OpenTelemetry trace waterfalls, and explore the interactive dependency graph.
4. **AI & Reliability (`/anomalies`, `/ml-models`, `/alerts`, `/incidents`, `/knowledge-base`, `/analytics`):** Train and compare 6 anomaly detection models, correlate alerts, triage incidents, and review Hybrid RCA evidence.
5. **DevSecOps & Delivery (`/deployments`, `/github`, `/feature-flags`, `/dora`, `/security`, `/sbom`, `/test-reliability`):** Score deployment risk, validate HMAC webhooks, generate CycloneDX/SPDX SBOMs, and detect flaky tests from JUnit XML.
6. **Recovery & FinOps (`/runbooks`, `/remediation`, `/finops`, `/slos`, `/copilot`, `/reports`):** Approve immutable runbooks, preview dry-run plans, track exact-cent cloud costs and SLO error budgets, query the grounded AI Copilot, and export CSV/PDF reports.
7. **Integrations & System Health (`/integrations`, `/system-health`, `/audit-logs`):** Verify OpenTelemetry/Prometheus/PostgreSQL connector health, inspect the unified UTC operational timeline, monitor worker heartbeats, and enqueue/retry background jobs.

## 5. Backup, Restore & Shutdown
- Run `python scripts/backup_and_restore.py` for SHA-256 verified SQLite backup/restore checks, or `scripts/backup_postgres.sh` for PostgreSQL `pg_dump`.
- Stop services cleanly with `Ctrl+C` in each terminal (`runner.py` handles `SIGTERM`/`SIGINT` gracefully).
