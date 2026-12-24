# Recovery Automation — OpsSentinel AI

```mermaid
flowchart LR
    I[Incident / RCA] --> REC[Runbook Recommendation]
    REC --> DR[Dry-Run Planner + Fingerprint]
    DR --> APP[Human Approval + Separation of Duties]
    APP --> POL[Policy, Circuit Breaker & Emergency Stop Check]
    POL --> EXEC[Scoped Local Demo / Simulation Executor]
    EXEC --> VER[Post-Recovery Telemetry Verification]
```
