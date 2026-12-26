# Final Hybrid RCA Evaluation Report — OpsSentinel AI (`v1.0.0-rc3`)

## Methodology
- **Script:** `scripts/eval_ml_and_rca.py`
- **Split:** 6 tuning scenarios + **24 held-out evaluation scenarios** across 12 fault categories (`database_connectivity`, `database_latency`, `api_latency`, `http_error_spike`, `cpu_saturation`, `memory_pressure`, `dependency_unavailability`, `failed_deployment`, `cascading_failure`, `concurrent_independent`, `transient_failure`, `background_worker`).
- **Signals Combined:** Cycle-safe BFS/DFS dependency traversal, trace error/slow spans, log severity & pattern classification, metric anomalies, recent `Deployment` history boost, leaf-failure boost, downstream-propagation penalty, and missing-telemetry contradictory evidence penalty.

## Measured Results

| Split | Scenarios | Top-1 Accuracy | Top-3 Accuracy | MRR | Incorrect Attribution Rate | Mean Latency (ms) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Tuning | 6 | 1.0000 (6/6) | 1.0000 (6/6) | 1.0000 | 0.0000 | 17.64 |
| Held-Out | 24 | 1.0000 (24/24) | 1.0000 (24/24) | 1.0000 | 0.0000 | 17.43 |

## Limitations
These 30 scenarios use controlled synthetic telemetry generated in an isolated SQLite test database. Real-world incidents with missing instrumentation or clock skew across distributed hosts may exhibit lower attribution accuracy.
