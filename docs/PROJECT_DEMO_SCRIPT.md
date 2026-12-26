# 3-Minute Project Demonstration Script — OpsSentinel AI

## 0:00 – 0:30 | Problem & Architecture Overview
- Open the Landing Page (`/`) and Executive Overview (`/dashboard`).
- Highlight the multi-tenant 10-role RBAC shell, dark navy/cyan enterprise design system, real FastAPI + PostgreSQL 16 + React 18 stack, and live KPIs (Availability, Active Incidents, Monitored Services, Critical Findings).

## 0:30 – 1:15 | Observability, Fault Injection & Service Topology
- Navigate to **Service Topology** (`/dependencies`) showing the interactive React Flow dependency graph (`api-gateway` -> `order-service` -> `mock-payment-service`).
- Trigger local demo traffic and inject a controlled latency fault on `order-service` via **Infrastructure** (`/infrastructure`).
- Show real-time latency & error-rate spikes in **Live Monitoring** (`/monitoring`), redacted logs in **Logs Explorer** (`/logs`), and span waterfalls in **Distributed Traces** (`/traces`).

## 1:15 – 2:00 | AI Anomaly Detection & Hybrid Root Cause Analysis
- Open **AI Anomaly Detection** (`/anomalies`) and **ML Training & Eval** (`/ml-models`) to compare the 6-model chronological benchmark.
- Open **Incidents & RCA** (`/incidents`), run Hybrid RCA, and show ranked root cause hypotheses with supporting trace/log evidence and blast radius.

## 2:00 – 2:40 | Safe Human-Approved Remediation & DevSecOps
- Open **Recovery Automation** (`/remediation`) and show the immutable runbook, mandatory dry-run plan, separation-of-duties approval, and scoped execution on the local demo service followed by post-recovery verification.
- Briefly show **Deployment Safety** (`/deployments`), **DevSecOps** (`/security`), and **Test Reliability** (`/test-reliability`).

## 2:40 – 3:00 | FinOps, SLOs, AI Copilot & Release Readiness
- Show **Cloud FinOps** (`/finops`), **SLO/SLA Management** (`/slos`), and **AI Operations Copilot** (`/copilot`) citing real database records in read-only mode.
- Conclude with **Enterprise Reports** (`/reports`) CSV/PDF export and the 6-job GitHub Actions CI pipeline.
