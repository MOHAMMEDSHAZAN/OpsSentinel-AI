# Anomaly Detection & Early Warning Engine — OpsSentinel AI

## 1. Models Compared
1. **Static Threshold Baseline:** 95th percentile of normal training values.
2. **Moving Average Baseline:** Deviation from 5-sample rolling mean.
3. **Robust Z-Score:** Median + Median Absolute Deviation (MAD) with configurable `z_threshold` (default `2.8`).
4. **Isolation Forest:** Unsupervised tree-based isolation (`n_estimators=100`).
5. **Local Outlier Factor (LOF):** `novelty=True` density-based outlier detection.
6. **Random Forest (Supervised):** Trained only when sufficient labeled normal and anomalous samples exist.

## 2. Noise Reduction Controls (`backend/app/ml/detector.py`)
- **Minimum Observation Window:** Requires `min_observations` (default `5`) before scoring.
- **Cooldown / Hysteresis:** Suppresses duplicate open anomalies for the same `(service_name, metric_name)` within `cooldown_seconds` (default `120s`).
- **Uncalibrated Scores:** Anomaly scores are relative severity indicators, not calibrated probabilities.

## 3. Early Failure Indicator Engine
- Fits linear regression (`np.polyfit`) over recent rolling windows (`api_latency_ms`, `memory_percent`, `cpu_percent`, `http_error_rate`) to surface gradual upward saturation trends as **potential risks**, never guaranteed predictions.
