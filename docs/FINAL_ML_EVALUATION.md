# Final ML Evaluation Report — OpsSentinel AI (`v1.0.0-rc3`)

## Dataset & Split Audit
- **Script:** `scripts/eval_ml_and_rca.py`
- **Dataset:** 60 chronological telemetry samples (`positive=12`, `negative=48`) generated from baseline demo traffic followed by a controlled latency fault (`950ms`).
- **Leakage Audit:** Evaluated on a strict chronological 70/30 split (`train` = first 42 samples, `test` = last 18 samples). Ground-truth labels are never passed as input features.

## Measured Results

| Model | Precision | Recall | F1-Score | PR-AUC | FPR | Detection Latency (ms) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `static_threshold` | 0.875 | 1.000 | 0.9333 | 1.0000 | 0.0909 | 0.022 |
| `moving_average` | 0.500 | 0.2857 | 0.3636 | 0.6539 | 0.1818 | 0.302 |
| `robust_zscore` | 0.600 | 0.4286 | 0.5000 | 0.7206 | 0.1818 | 0.021 |
| `isolation_forest` | 0.700 | 1.000 | 0.8235 | 0.6854 | 0.2727 | 26.998 |
| `local_outlier_factor` | 0.6364 | 1.000 | 0.7778 | 1.0000 | 0.3636 | 2.883 |
| `random_forest` | 1.000 | 1.000 | 1.0000 | 1.0000 | 0.0000 | 22.886 |

## Interpretation & Operational Guidance
- `random_forest` achieves F1 `1.0000` on this controlled bimodal dataset because baseline (~40ms) and faulted (950ms) distributions are cleanly separated.
- **Limitation:** Controlled synthetic fault bursts do **not** represent noisy, drifting production telemetry. In production, `static_threshold` + `robust_zscore` + `isolation_forest` should be combined with continuous label auditing and periodic recalibration.
