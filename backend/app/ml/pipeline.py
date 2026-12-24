"""ML data preprocessing, feature engineering, training, persistence, and evaluation."""

from __future__ import annotations

import json
import os
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest, RandomForestClassifier
from sklearn.metrics import average_precision_score, f1_score, precision_score, recall_score
from sklearn.neighbors import LocalOutlierFactor
from sklearn.preprocessing import StandardScaler


def _resolve_artifacts_dir() -> Path:
    env_dir = os.getenv("ML_ARTIFACTS_DIR")
    candidates = [
        Path(env_dir) if env_dir else Path(__file__).resolve().parents[3] / "ml" / "artifacts",
        Path(__file__).resolve().parents[2] / "ml_artifacts",
        Path(tempfile.gettempdir()) / "opssentinel_ml_artifacts",
    ]
    for candidate in candidates:
        try:
            candidate.mkdir(parents=True, exist_ok=True)
            return candidate
        except OSError:
            continue
    return Path(tempfile.gettempdir())


ARTIFACTS_DIR = _resolve_artifacts_dir()

FEATURE_NAMES = ["value", "rolling_mean", "rolling_std", "rolling_delta", "robust_z"]


@dataclass
class EvaluationMetrics:
    model_name: str
    precision: float
    recall: float
    f1_score: float
    pr_auc: float | None
    false_positive_rate: float
    detection_latency_ms: float
    training_samples: int
    test_samples: int


def extract_features(df: pd.DataFrame, window: int = 5) -> pd.DataFrame:
    """Validate, clean, normalize timestamps, and engineer rolling window features."""
    if df.empty:
        return pd.DataFrame(columns=FEATURE_NAMES)

    work = df.copy()
    work["recorded_at"] = pd.to_datetime(work["recorded_at"], utc=True, errors="coerce")
    work = work.dropna(subset=["recorded_at"]).sort_values("recorded_at").reset_index(drop=True)
    work["value"] = pd.to_numeric(work["value"], errors="coerce").ffill().bfill().fillna(0.0)

    rolling_mean = work["value"].rolling(window=window, min_periods=1).mean()
    rolling_std = work["value"].rolling(window=window, min_periods=1).std().fillna(0.0)
    rolling_delta = work["value"].diff().fillna(0.0)

    median = work["value"].rolling(window=max(window, 7), min_periods=1).median()
    mad = (work["value"] - median).abs().rolling(window=max(window, 7), min_periods=1).median()
    robust_z = (work["value"] - median) / (1.4826 * mad + 1e-6)

    features = pd.DataFrame(
        {
            "value": work["value"].astype(float),
            "rolling_mean": rolling_mean.astype(float),
            "rolling_std": rolling_std.astype(float),
            "rolling_delta": rolling_delta.astype(float),
            "robust_z": robust_z.astype(float),
        }
    )
    if "label" in work.columns:
        features["label"] = work["label"].astype(int)
    return features


def _compute_metrics(
    model_name: str,
    y_true: np.ndarray,
    y_pred: np.ndarray,
    scores: np.ndarray | None,
    latency_ms: float,
    train_n: int,
) -> EvaluationMetrics:
    prec = float(precision_score(y_true, y_pred, zero_division=0))
    rec = float(recall_score(y_true, y_pred, zero_division=0))
    f1 = float(f1_score(y_true, y_pred, zero_division=0))
    tn = int(np.sum((y_true == 0) & (y_pred == 0)))
    fp = int(np.sum((y_true == 0) & (y_pred == 1)))
    fpr = float(fp / (fp + tn)) if (fp + tn) > 0 else 0.0
    pr_auc = None
    if scores is not None and len(np.unique(y_true)) > 1:
        pr_auc = round(float(average_precision_score(y_true, scores)), 4)

    return EvaluationMetrics(
        model_name=model_name,
        precision=round(prec, 4),
        recall=round(rec, 4),
        f1_score=round(f1, 4),
        pr_auc=pr_auc,
        false_positive_rate=round(fpr, 4),
        detection_latency_ms=round(latency_ms, 3),
        training_samples=train_n,
        test_samples=len(y_true),
    )


def train_and_evaluate_models(
    df: pd.DataFrame,
    organization_id: str,
    version: str = "v1",
    contamination: float = 0.1,
) -> tuple[list[EvaluationMetrics], dict[str, str]]:
    """Chronologically split telemetry (70/30), train baselines + ML models, and persist artifacts."""
    feat_df = extract_features(df)
    if len(feat_df) < 20 or "label" not in feat_df.columns:
        raise ValueError("At least 20 labeled telemetry samples are required for training and evaluation.")

    split_idx = int(len(feat_df) * 0.7)
    train_df = feat_df.iloc[:split_idx].reset_index(drop=True)
    test_df = feat_df.iloc[split_idx:].reset_index(drop=True)

    X_train = train_df[FEATURE_NAMES].to_numpy()
    y_train = train_df["label"].to_numpy()
    X_test = test_df[FEATURE_NAMES].to_numpy()
    y_test = test_df["label"].to_numpy()

    scaler = StandardScaler()
    X_train_scaled = scaler.fit_transform(X_train)
    X_test_scaled = scaler.transform(X_test)

    results: list[EvaluationMetrics] = []
    artifact_paths: dict[str, str] = {}

    # 1. Static threshold baseline (train 95th percentile of normal values)
    normal_vals = train_df.loc[train_df["label"] == 0, "value"]
    static_thresh = (
        float(np.percentile(normal_vals, 95)) if len(normal_vals) > 0 else float(np.percentile(X_train[:, 0], 95))
    )
    t0 = time.perf_counter()
    static_pred = (X_test[:, 0] > static_thresh).astype(int)
    results.append(
        _compute_metrics(
            "static_threshold", y_test, static_pred, X_test[:, 0], (time.perf_counter() - t0) * 1000, len(train_df)
        )
    )

    # 2. Moving average deviation baseline
    t0 = time.perf_counter()
    ma_diff = np.abs(X_test[:, 0] - X_test[:, 1])
    ma_thresh = float(np.percentile(np.abs(X_train[:, 0] - X_train[:, 1]), 95)) + 1e-6
    ma_pred = (ma_diff > ma_thresh).astype(int)
    results.append(
        _compute_metrics("moving_average", y_test, ma_pred, ma_diff, (time.perf_counter() - t0) * 1000, len(train_df))
    )

    # 3. Robust Z-score baseline
    t0 = time.perf_counter()
    z_scores = np.abs(X_test[:, 4])
    z_pred = (z_scores > 3.0).astype(int)
    results.append(
        _compute_metrics("robust_zscore", y_test, z_pred, z_scores, (time.perf_counter() - t0) * 1000, len(train_df))
    )

    # 4. Isolation Forest (trained on normal/unlabeled training window)
    normal_train = X_train_scaled[y_train == 0] if np.sum(y_train == 0) >= 10 else X_train_scaled
    iso = IsolationForest(n_estimators=100, contamination=contamination, random_state=42)
    iso.fit(normal_train)
    t0 = time.perf_counter()
    iso_raw = iso.predict(X_test_scaled)
    iso_pred = (iso_raw == -1).astype(int)
    iso_scores = -iso.decision_function(X_test_scaled)
    results.append(
        _compute_metrics(
            "isolation_forest", y_test, iso_pred, iso_scores, (time.perf_counter() - t0) * 1000, len(normal_train)
        )
    )

    iso_path = ARTIFACTS_DIR / f"{organization_id}_isolation_forest_{version}.joblib"
    joblib.dump({"model": iso, "scaler": scaler, "features": FEATURE_NAMES}, iso_path)
    artifact_paths["isolation_forest"] = str(iso_path.name)

    # 5. Local Outlier Factor (novelty=True)
    lof = LocalOutlierFactor(
        n_neighbors=min(10, max(2, len(normal_train) - 1)), novelty=True, contamination=contamination
    )
    lof.fit(normal_train)
    t0 = time.perf_counter()
    lof_pred = (lof.predict(X_test_scaled) == -1).astype(int)
    lof_scores = -lof.decision_function(X_test_scaled)
    results.append(
        _compute_metrics(
            "local_outlier_factor", y_test, lof_pred, lof_scores, (time.perf_counter() - t0) * 1000, len(normal_train)
        )
    )

    lof_path = ARTIFACTS_DIR / f"{organization_id}_lof_{version}.joblib"
    joblib.dump({"model": lof, "scaler": scaler, "features": FEATURE_NAMES}, lof_path)
    artifact_paths["local_outlier_factor"] = str(lof_path.name)

    # 6. Supervised Random Forest (only when both classes are present in training split)
    if len(np.unique(y_train)) >= 2 and np.sum(y_train == 1) >= 3:
        rf = RandomForestClassifier(n_estimators=100, random_state=42, class_weight="balanced")
        rf.fit(X_train_scaled, y_train)
        t0 = time.perf_counter()
        rf_pred = rf.predict(X_test_scaled)
        rf_prob = rf.predict_proba(X_test_scaled)[:, 1]
        results.append(
            _compute_metrics(
                "random_forest", y_test, rf_pred, rf_prob, (time.perf_counter() - t0) * 1000, len(train_df)
            )
        )

        rf_path = ARTIFACTS_DIR / f"{organization_id}_random_forest_{version}.joblib"
        joblib.dump({"model": rf, "scaler": scaler, "features": FEATURE_NAMES}, rf_path)
        artifact_paths["random_forest"] = str(rf_path.name)

    return results, artifact_paths


def load_model_artifact(artifact_filename: str) -> dict:
    """Safely load a persisted model artifact from ARTIFACTS_DIR (prevents path traversal)."""
    if "/" in artifact_filename or "\\" in artifact_filename or ".." in artifact_filename:
        raise ValueError("Invalid artifact path.")
    path = (ARTIFACTS_DIR / artifact_filename).resolve()
    if path.parent != ARTIFACTS_DIR.resolve() or not path.exists():
        raise ValueError("Model artifact not found.")
    bundle = joblib.load(path)
    if not isinstance(bundle, dict) or "model" not in bundle or "scaler" not in bundle:
        raise ValueError("Corrupted or invalid model artifact structure.")
    return bundle


def serialize_feature_names() -> str:
    return json.dumps(FEATURE_NAMES)
