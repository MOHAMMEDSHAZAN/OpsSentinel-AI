# ML & Hybrid RCA Benchmark Report (Phase 13)

**Script:** `scripts/eval_ml_and_rca.py`  
**Process Memory (RSS):** `208.7 MB`  
**Evaluation Protocol:** Strictly chronological 70/30 split with zero future-data or target leakage.

## 1. Clean Synthetic Burst Dataset (60 samples: 12 positive, 48 negative)
| Model | Precision | Recall | F1 | PR-AUC | FPR | Latency (ms) |
|---|---:|---:|---:|---:|---:|---:|
| `static_threshold` | 0.8750 | 1.0000 | 0.9333 | 1.0000 | 0.0909 | 0.017 |
| `moving_average` | 0.5000 | 0.2857 | 0.3636 | 0.6539 | 0.1818 | 0.211 |
| `robust_zscore` | 0.6000 | 0.4286 | 0.5000 | 0.7206 | 0.1818 | 0.013 |
| `isolation_forest` | 0.7000 | 1.0000 | 0.8235 | 0.6854 | 0.2727 | 25.638 |
| `local_outlier_factor` | 0.6364 | 1.0000 | 0.7778 | 1.0000 | 0.3636 | 1.823 |
| `random_forest` | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 0.0000 | 26.342 |

## 2. Realistic Noisy & Drifting Series (180 samples: 29 positive, 151 negative)
| Model | Precision | Recall | F1 | PR-AUC | FPR | FNR | Latency (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `static_threshold` | 0.8421 | 1.0000 | 0.9143 | 1.0000 | 0.0769 | 0.0000 | 0.013 |
| `moving_average` | 0.5714 | 0.2500 | 0.3478 | 0.5335 | 0.0769 | 0.7500 | 0.189 |
| `robust_zscore` | 0.7500 | 0.1875 | 0.3000 | 0.4285 | 0.0256 | 0.8125 | 0.013 |
| `isolation_forest` | 0.6154 | 1.0000 | 0.7619 | 0.7777 | 0.2564 | 0.0000 | 29.727 |
| `local_outlier_factor` | 0.6667 | 1.0000 | 0.8000 | 0.9738 | 0.2051 | 0.0000 | 4.602 |
| `random_forest` | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 0.0000 | 0.0000 | 22.710 |

**Takeaway:** Under gradual baseline drift and Gaussian noise, unsupervised statistical baselines (`moving_average`, `robust_zscore`) suffer high false-negative rates (`0.75` and `0.8125`) as rolling statistics adapt to drift, while `isolation_forest` exhibits higher false-positive rates (`0.2564`). `random_forest` achieves `1.0` on labeled burst amplitudes, which reflects clean label separation in controlled data rather than guaranteed production accuracy.

## 3. Hybrid RCA Evaluation (30 Labeled Scenarios)
- **Tuning Split (6 scenarios):** Top-1 `1.0`, Top-3 `1.0`, MRR `1.0`, Incorrect Attribution `0.0`, Mean Latency `13.14 ms`.
- **Held-Out Split (24 scenarios):** Top-1 `1.0`, Top-3 `1.0`, MRR `1.0`, Incorrect Attribution `0.0`, Mean Latency `9.98 ms`.
