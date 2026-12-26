# Engineering Interview Guide — OpsSentinel AI

## 1. System Architecture & Modular Monolith Rationale
- **Choice:** Modular monolith in FastAPI with strict domain boundaries (`auth`, `monitoring`, `observability`, `ml`, `incidents`, `deployments`, `security`, `testing_intel`, `remediation`, `enterprise`) backed by SQLAlchemy 2.0 + Alembic.
- **Why:** Avoids premature distributed-systems overhead while preserving clean service seams (`app/ml`, `app/incidents`, `app/remediation`, `app/enterprise`) that can be extracted into independent workers/services when throughput demands it.

## 2. Multi-Tenant Isolation & Security Controls
- Every domain table carries `organization_id` and every protected endpoint resolves `OrgContext` via `require_org_permission(Permission.*)` in `backend/app/api/deps.py`.
- SSRF defense (`backend/app/core/ssrf.py`) blocks private/link-local/loopback IP ranges for external targets, separates demo targets from external targets, and validates redirects/DNS.
- JUnit XML ingestion uses `defusedxml` to prevent XXE and billion-laughs DoS attacks.
- Logs and test failure messages are scrubbed via `backend/app/core/redaction.py`.

## 3. Hybrid Root Cause Analysis (Phase 3)
- Combines **BFS/DFS cycle-safe dependency graph traversal**, **temporal correlation**, **error pattern classification**, **TF-IDF historical incident similarity**, and **evidence-weighted candidate ranking**—never relying on an LLM as the sole analyzer.

## 4. Safe Remediation & Human-in-the-Loop (Phase 6)
- Immutable versioned runbooks + allowlisted action registry (zero arbitrary shell commands) -> mandatory dry-run plan with SHA fingerprint -> human approval bound to commit/parameters -> deny-by-default policy engine -> circuit breaker & emergency stop -> post-recovery verification.
