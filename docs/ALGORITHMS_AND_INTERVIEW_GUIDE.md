# Algorithms & Engineering Interview Guide — OpsSentinel AI

1. **Why Modular Monolith First?** Single ACID database across telemetry, incidents, and audit logs; clean module boundaries (`ml/`, `incidents/`, `demo/`) allow future extraction.
2. **Why Robust Z-Score (Median + MAD) Alongside Isolation Forest?** Standard mean/std Z-score is distorted by large spikes; MAD (`1.4826 * median(|x - median|)`) resists outliers. Isolation Forest captures multivariate feature interactions (`rolling_mean`, `rolling_std`, `rolling_delta`, `robust_z`).
3. **Why Chronological 70/30 Split?** Random shuffling leaks adjacent rolling windows from the same incident between train and test sets, artificially inflating accuracy.
4. **How Hybrid RCA Avoids "Earliest == Root Cause" Traps:** Uses cycle-safe BFS/DFS over `ServiceDependency` and penalizes upstream callers whose downstream dependencies are also failing, surfacing leaf failures (e.g., `mock-payment-service` or `order-service` DB) first.
5. **How Historical Similarity Works Offline:** `TfidfVectorizer` + `cosine_similarity` over confirmed root causes and error patterns in `incident_knowledge_base`, scoped strictly by `organization_id`.
