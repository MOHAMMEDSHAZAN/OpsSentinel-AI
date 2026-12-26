# ML Pipeline — OpsSentinel AI

## 1. Data Ingestion & Preprocessing (`backend/app/ml/pipeline.py`)
- **Inputs:** Time-series telemetry (`MetricPoint`: `cpu_percent`, `memory_percent`, `disk_percent`, `api_latency_ms`, `http_error_rate`, `request_throughput`, `db_connected`, `availability`).
- **Validation & Cleaning:** Timestamps are normalized to UTC (`pd.to_datetime(..., utc=True)`), invalid timestamps are dropped, and missing numeric values are forward/backward-filled (`ffill().bfill().fillna(0.0)`).
- **Feature Engineering (`window=5`):**
  - `value`: Raw observed metric
  - `rolling_mean`: 5-sample rolling mean
  - `rolling_std`: 5-sample rolling standard deviation
  - `rolling_delta`: First-order difference
  - `robust_z`: `(value - rolling_median) / (1.4826 * MAD + 1e-6)`
- **Leakage Prevention:** Chronological 70/30 train/test split (`iloc[:split_idx]`, `iloc[split_idx:]`), with `StandardScaler` fit strictly on the training split.
- **Persistence & Security:** Models are persisted to `ml/artifacts/` via `joblib.dump`. `load_model_artifact` rejects path traversal (`..`, `/`, `\`) and validates bundle keys (`model`, `scaler`).
