# Architecture — OpsSentinel AI

## 1. Architectural Style: Modular Monolith

OpsSentinel AI starts as a **modular monolith** with strict domain boundaries inside `backend/app/`, backed by PostgreSQL and Redis. This avoids premature distributed-systems overhead while keeping clean interfaces so compute-heavy modules (e.g., ML inference or telemetry ingestion) can be extracted into independent services if scaling requires it.

### Core Design Principles
- **Tenant Isolation by Default:** Every organization-scoped table carries `organization_id`, and repository/service queries enforce membership verification.
- **Backend-Enforced RBAC:** Permissions are validated on every API route via dependency injection, never solely in the UI.
- **Deterministic Core + Optional AI:** Anomaly detection, RCA, and remediation work deterministically without requiring external LLM APIs.
- **Safe-by-Default Remediation:** Remediation executes in dry-run/simulation mode by default and enforces allowlists, human approval, and audit logging.

---

## 2. Data Flow

```mermaid
flowchart LR
    T[Telemetry / Webhooks] --> V[Validation & Redaction]
    V --> DB[(PostgreSQL)]
    V --> R[(Redis Cache / Queue)]
    DB --> A[Anomaly & Rule Engine]
    A --> I[Incident Manager]
    I --> RCA[Hybrid RCA Engine]
    RCA --> REM[Remediation Proposal]
    REM -->|Human Approval| EXEC[Scoped Executor]
    EXEC --> AUD[(Audit Logs)]
```

---

## 3. Core Entity Relationship Diagram (Phase 1+)

```mermaid
erDiagram
    ORGANIZATIONS ||--o{ ORGANIZATION_MEMBERS : has
    USERS ||--o{ ORGANIZATION_MEMBERS : belongs_to
    ROLES ||--o{ ORGANIZATION_MEMBERS : assigns
    ORGANIZATIONS ||--o{ SERVICES : owns
    SERVICES ||--o{ MONITORING_TARGETS : has
    SERVICES ||--o{ HEALTH_CHECKS : records
    ORGANIZATIONS ||--o{ AUDIT_LOGS : tracks
    USERS ||--o{ USER_SESSIONS : holds
```

---

## 4. Incident & RCA Workflow

```mermaid
sequenceDiagram
    participant S as Service / Target
    participant M as Monitoring Engine
    participant I as Incident Manager
    participant R as RCA Engine
    participant E as Engineer

    S->>M: Metrics / Health Check
    M->>M: Evaluate Thresholds & Anomaly Score
    M->>I: Trigger / Deduplicate Incident
    I->>R: Correlate Logs, Traces, Deps & Deploys
    R-->>I: Ranked Hypotheses + Evidence
    I-->>E: Alert + Investigation View
    E->>I: Acknowledge & Approve Safe Runbook
```

---

## 5. Key Trade-offs

| Decision | Choice | Rationale |
|---|---|---|
| Initial Topology | Modular Monolith | Faster iteration, ACID transactions across incidents/audit logs, simple local Docker footprint. |
| Local Test DB | SQLite (`aiosqlite`) + PostgreSQL prod | Enables fast, zero-dependency CI/local test runs while keeping SQLAlchemy models PostgreSQL-ready. |
| Auth Tokens | Short-lived JWT + rotating Refresh tokens | Stateless API auth with revocable session tracking in `user_sessions`. |
