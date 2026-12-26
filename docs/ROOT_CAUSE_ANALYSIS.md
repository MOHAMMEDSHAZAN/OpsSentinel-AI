# Hybrid Root Cause Analysis (RCA) Engine — OpsSentinel AI

## Architecture (`backend/app/incidents/rca.py`)

```mermaid
flowchart TD
    I[Incident] --> G[ServiceDependency Graph]
    I --> T[Anomalies, Logs & TraceSpans]
    G --> BFS[Cycle-Safe BFS Blast Radius]
    G --> DFS[Cycle-Safe DFS Upstream Callers]
    T --> PAT[Error Pattern Classifier]
    T --> KB[TF-IDF + Cosine Similarity KB]
    BFS --> RANK[Weighted Evidence Ranker]
    DFS --> RANK
    PAT --> RANK
    KB --> RANK
    RANK --> RPT[RootCauseReport + Read-Only Recommendations]
```

## Key Design Decisions
- **Does Not Assume Earliest == Root Cause:** Upstream callers (e.g., `api-gateway`) often log errors milliseconds before or after a downstream dependency (`mock-payment-service` or `postgres-demo`) fails. The ranker penalizes services that have failing downstream dependencies so leaf failures rank higher.
- **Evidence Distinction:** Explicitly labels `confirmed_evidence` (matching error spans + error logs) vs `inferred_relationship`, and lists both `supporting_evidence` and `contradictory_evidence`.
- **No LLM Single-Source Dependency:** Works deterministically offline using graph algorithms, telemetry correlation, and TF-IDF similarity.
