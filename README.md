# OpsSentinel AI

[![OpsSentinel AI CI](https://github.com/MOHAMMEDSHAZAN/OpsSentinel-AI/actions/workflows/ci.yml/badge.svg?branch=develop)](https://github.com/MOHAMMEDSHAZAN/OpsSentinel-AI/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

**AI-Powered Enterprise IT Reliability, Incident Management, DevSecOps and Infrastructure Optimization Platform**

**Developer:** Mohammed Shazan  
**GitHub:** [https://github.com/MOHAMMEDSHAZAN/OpsSentinel-AI](https://github.com/MOHAMMEDSHAZAN/OpsSentinel-AI)  
**Release Candidate:** `v1.0.0-rc1` | **License:** MIT

---

## Overview

OpsSentinel AI is a modular, full-stack enterprise IT operations platform designed to address production outages, microservice failures, alert fatigue, slow root cause investigation, unsafe deployments, exposed secrets, flaky tests, and cloud resource waste.

It combines real-time telemetry collection, centralized log and trace correlation, statistical and ML-based anomaly detection, hybrid graph-based root cause analysis (RCA), deployment risk assessment, DevSecOps scanning, human-approved remediation runbooks, and multi-tenant RBAC in a unified architecture.

---

## System Architecture

```mermaid
flowchart TD
    Apps["Demo Microservices & Authorized Targets"] --> Collect["Telemetry Collection Layer (Metrics, Logs, Traces, Webhooks)"]
    Collect --> Store["PostgreSQL + Redis Event Processing & Storage"]
    Store --> Monitor["Monitoring & Analytics Engine"]
    Store --> ML["AI & Anomaly Detection Engine (Z-Score, Isolation Forest)"]
    Monitor --> RCA["Incident & Root Cause Analysis Engine (BFS/DFS + Correlation)"]
    ML --> RCA
    Store --> Sec["Deployment Safety & DevSecOps Engine"]
    RCA --> Rem["Human-Approved Remediation Engine (Dry-Run + Allowlist)"]
    Sec --> Rem
    Monitor --> API["FastAPI Enterprise API Gateway (/api/v1)"]
    RCA --> API
    Rem --> API
    API --> UI["React + TypeScript Management Dashboard"]
```

---

## Technology Stack

- **Backend:** Python 3.13, FastAPI, SQLAlchemy, Pydantic, Alembic
- **Frontend:** React, TypeScript, Vite, Tailwind CSS, TanStack Query, React Router, Recharts
- **Database & Cache:** PostgreSQL, Redis (with SQLite async/sync support for local development & isolated tests)
- **ML & Analytics:** Scikit-learn (Isolation Forest), NumPy, Pandas, SciPy
- **Observability:** OpenTelemetry, Prometheus, Structured JSON Logging
- **Security:** JWT (access + refresh rotation), bcrypt/Argon2 password hashing, 10-role RBAC, strict tenant isolation, SSRF protection, secret redaction
- **DevOps & CI/CD:** Docker, Docker Compose, Kubernetes manifests, GitHub Actions

---

## Quick Start (Local Development)

### Backend
```bash
cd backend
python -m venv .venv
.venv\Scripts\activate  # Windows
pip install -r requirements.txt
uvicorn app.main:app --reload
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```

### Docker Compose (when Docker is available)
```bash
cp .env.example .env
docker compose up --build
```

---

## Documentation

- [ARCHITECTURE.md](ARCHITECTURE.md) — Modular monolith design, data flows, ER diagram, and architectural trade-offs
- [PROJECT_ROADMAP.md](PROJECT_ROADMAP.md) — Phased implementation roadmap (Phases 0–8)
- [DEVELOPMENT_PROGRESS.md](DEVELOPMENT_PROGRESS.md) — Live engineering progress, test results, and commit history
- [API_DOCUMENTATION.md](API_DOCUMENTATION.md) — Versioned `/api/v1` endpoints and contracts
- [SECURITY.md](SECURITY.md) — Threat model, RBAC, tenant isolation, SSRF & secret redaction controls
- [TESTING.md](TESTING.md) — Test strategy, coverage targets, and benchmark methodology
- [DEPLOYMENT.md](DEPLOYMENT.md) — Local, Docker Compose, and Kubernetes deployment guide
- [CONTRIBUTING.md](CONTRIBUTING.md) — Branching, commit conventions, and PR checklist
- [CHANGELOG.md](CHANGELOG.md) — Release and milestone history

---

## Application Screenshots

All 18 verified desktop (`1440x900`), laptop (`1366x768`), and mobile (`390x844`) screenshots are stored under [`docs/screenshots/`](docs/screenshots/).

| Landing Page | Executive Overview |
|---|---|
| ![Landing Page](docs/screenshots/01-landing-page.png) | ![Executive Overview](docs/screenshots/02-executive-overview.png) |

| Service Topology (React Flow) | Incident Management & RCA |
|---|---|
| ![Service Topology](docs/screenshots/05-service-topology.png) | ![Incident Management](docs/screenshots/08-incident-management.png) |

| Cloud FinOps | Mobile Responsive (`390x844`) |
|---|---|
| ![Cloud FinOps](docs/screenshots/14-finops.png) | ![Mobile Layout](docs/screenshots/18-mobile-layout.png) |
