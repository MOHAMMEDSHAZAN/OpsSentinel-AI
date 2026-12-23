# Experimental Evaluation — OpsSentinel AI (Phase 3)

## 1. ML Anomaly Detection Benchmark (Chronological 70/30 Split, n=60)
Dataset: Controlled 60-minute `api_latency_ms` benchmark (`rng=42`, normal ~32ms, injected fault windows ~420ms).

| Model | Precision | Recall | F1-Score | PR-AUC | FPR | Latency (ms) |
|---|---|---|---|---|---|---|
| `static_threshold` | 0.8750 | 1.0000 | 0.9333 | 1.0000 | 0.0909 | 0.030 |
| `moving_average` | 0.5000 | 0.2857 | 0.3636 | 0.6539 | 0.1818 | 0.191 |
| `robust_zscore` | 0.6000 | 0.4286 | 0.5000 | 0.7206 | 0.1818 | 0.015 |
| `isolation_forest` | 0.7000 | 1.0000 | 0.8235 | 0.6854 | 0.2727 | 62.995 |
| `local_outlier_factor` | 0.6364 | 1.0000 | 0.7778 | 1.0000 | 0.3636 | 3.670 |
| `random_forest` | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 0.0000 | 76.200 |

**Limitations:** This benchmark uses a clean, stationary 60-sample controlled latency-spike series; real production workloads exhibit seasonality, concept drift, and multi-metric noise, so `random_forest` 1.0 F1 reflects the separability of the controlled benchmark rather than a production guarantee.

## 2. Controlled 4-Scenario RCA Experiment Suite (`POST /reliability/experiments/run`)
- Scenarios tested in `test_phase3_reliability.py`: `mock-payment-service` (`unavailable`), `order-service` (`db_failure`), `user-service` (`latency`), `product-service` (`http_error`).
- Verified `top3_accuracy >= 0.5` in automated CI/pytest runs.
