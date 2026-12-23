"""Anomaly Detection Engine (with debounce/cooldown) & Early Failure Indicator Engine."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from app.ml.pipeline import FEATURE_NAMES, extract_features, load_model_artifact
from app.models.observability import MetricPoint
from app.models.reliability import AnomalyModelVersion, AnomalyRecord

METRIC_TO_CATEGORY = {
    "cpu_percent": "cpu_spike",
    "memory_percent": "memory_growth",
    "disk_percent": "disk_saturation",
    "api_latency_ms": "high_latency",
    "http_error_rate": "error_spike",
    "request_throughput": "traffic_anomaly",
    "db_connected": "db_degradation",
    "availability": "availability_drop",
}


@dataclass
class EarlyWarning:
    service_name: str
    metric_name: str
    current_value: float
    slope_per_sample: float
    projected_value_next_5: float
    risk_level: str
    message: str


def _classify_severity(metric_name: str, observed: float, score: float) -> str:
    if metric_name in {"availability", "db_connected"} and observed == 0.0:
        return "P1"
    if score >= 5.0 or (metric_name == "http_error_rate" and observed >= 50.0):
        return "P1"
    if score >= 3.5 or (metric_name == "api_latency_ms" and observed >= 500.0):
        return "P2"
    if score >= 2.5:
        return "P3"
    return "P4"


def run_anomaly_detection(
    db: Session,
    organization_id: str,
    *,
    min_observations: int = 5,
    cooldown_seconds: int = 120,
    z_threshold: float = 2.8,
) -> list[AnomalyRecord]:
    """Evaluate recent metrics per (service_name, metric_name) using robust Z-score and active ML model."""
    since = datetime.now(UTC) - timedelta(hours=24)
    rows = (
        db.query(MetricPoint)
        .filter(MetricPoint.organization_id == organization_id, MetricPoint.recorded_at >= since)
        .order_by(MetricPoint.recorded_at.asc())
        .all()
    )
    if not rows:
        return []

    # Load active Isolation Forest artifact if trained for this organization
    active_model_row = (
        db.query(AnomalyModelVersion)
        .filter(
            AnomalyModelVersion.organization_id == organization_id,
            AnomalyModelVersion.model_name == "isolation_forest",
            AnomalyModelVersion.is_active.is_(True),
        )
        .order_by(AnomalyModelVersion.created_at.desc())
        .first()
    )
    model_bundle = None
    model_label = "robust_zscore_v1"
    if active_model_row and active_model_row.artifact_path:
        try:
            model_bundle = load_model_artifact(active_model_row.artifact_path)
            model_label = f"hybrid_zscore+iforest_{active_model_row.version}"
        except ValueError:
            model_bundle = None

    grouped: dict[tuple[str, str], list[MetricPoint]] = {}
    for r in rows:
        grouped.setdefault((r.service_name, r.metric_name), []).append(r)

    created_anomalies: list[AnomalyRecord] = []
    cooldown_cutoff = datetime.now(UTC) - timedelta(seconds=cooldown_seconds)

    for (svc_name, metric_name), pts in grouped.items():
        if len(pts) < min_observations:
            continue

        df = pd.DataFrame([{"recorded_at": p.recorded_at, "value": p.value} for p in pts])
        feats = extract_features(df)
        latest = feats.iloc[-1]
        observed = float(latest["value"])
        baseline = float(feats["rolling_mean"].iloc[:-1].median()) if len(feats) > 1 else observed
        robust_z = abs(float(latest["robust_z"]))

        is_hard_down = metric_name in {"availability", "db_connected"} and observed == 0.0
        is_high_err = metric_name == "http_error_rate" and observed >= 25.0
        ml_flagged = False
        ml_score = 0.0
        if model_bundle is not None:
            x_vec = feats[FEATURE_NAMES].iloc[[-1]].to_numpy()
            x_scaled = model_bundle["scaler"].transform(x_vec)
            ml_flagged = bool(model_bundle["model"].predict(x_scaled)[0] == -1)
            ml_score = float(-model_bundle["model"].decision_function(x_scaled)[0])

        is_anomalous = is_hard_down or is_high_err or (robust_z >= z_threshold) or (ml_flagged and robust_z >= 1.8)
        if not is_anomalous:
            continue

        # Cooldown / hysteresis check: avoid duplicate open anomalies within cooldown_seconds
        recent_open = (
            db.query(AnomalyRecord)
            .filter(
                AnomalyRecord.organization_id == organization_id,
                AnomalyRecord.service_name == svc_name,
                AnomalyRecord.metric_name == metric_name,
                AnomalyRecord.status == "open",
                AnomalyRecord.detected_at >= cooldown_cutoff,
            )
            .first()
        )
        if recent_open:
            continue

        combined_score = round(max(robust_z, 4.0 if is_hard_down else 0.0, ml_score * 5.0), 3)
        severity = _classify_severity(metric_name, observed, combined_score)
        evidence = {
            "sample_count": len(pts),
            "robust_z": round(robust_z, 3),
            "ml_flagged": ml_flagged,
            "ml_raw_score": round(ml_score, 4),
            "rolling_mean": round(float(latest["rolling_mean"]), 3),
            "rolling_std": round(float(latest["rolling_std"]), 3),
        }

        anomaly = AnomalyRecord(
            organization_id=organization_id,
            service_name=svc_name,
            category=METRIC_TO_CATEGORY.get(metric_name, "metric_anomaly"),
            metric_name=metric_name,
            observed_value=round(observed, 3),
            expected_baseline=round(baseline, 3),
            anomaly_score=combined_score,
            severity=severity,
            model_version=model_label,
            status="open",
            supporting_evidence_json=json.dumps(evidence),
        )
        db.add(anomaly)
        created_anomalies.append(anomaly)

    if created_anomalies:
        db.commit()
        for a in created_anomalies:
            db.refresh(a)
    return created_anomalies


def compute_early_warnings(
    db: Session,
    organization_id: str,
    min_samples: int = 6,
) -> list[EarlyWarning]:
    """Identify gradual upward trends (latency, memory, CPU, error rate) as potential developing risks."""
    since = datetime.now(UTC) - timedelta(hours=6)
    rows = (
        db.query(MetricPoint)
        .filter(
            MetricPoint.organization_id == organization_id,
            MetricPoint.metric_name.in_(["api_latency_ms", "memory_percent", "cpu_percent", "http_error_rate"]),
            MetricPoint.recorded_at >= since,
        )
        .order_by(MetricPoint.recorded_at.asc())
        .all()
    )
    grouped: dict[tuple[str, str], list[float]] = {}
    for r in rows:
        grouped.setdefault((r.service_name, r.metric_name), []).append(float(r.value))

    warnings: list[EarlyWarning] = []
    for (svc, metric), vals in grouped.items():
        if len(vals) < min_samples:
            continue
        recent = vals[-min(len(vals), 15) :]
        x = np.arange(len(recent), dtype=float)
        slope = float(np.polyfit(x, np.array(recent, dtype=float), 1)[0])
        current = recent[-1]
        projected = round(current + slope * 5.0, 2)

        # Thresholds for meaningful upward drift
        if metric == "api_latency_ms" and slope > 5.0 and projected > 250.0:
            warnings.append(
                EarlyWarning(
                    service_name=svc,
                    metric_name=metric,
                    current_value=round(current, 2),
                    slope_per_sample=round(slope, 2),
                    projected_value_next_5=projected,
                    risk_level="medium" if projected < 500 else "high",
                    message=f"Potential latency saturation trend (+{slope:.1f} ms/sample; projected {projected} ms).",
                )
            )
        elif metric in {"memory_percent", "cpu_percent"} and slope > 1.5 and projected > 75.0:
            warnings.append(
                EarlyWarning(
                    service_name=svc,
                    metric_name=metric,
                    current_value=round(current, 2),
                    slope_per_sample=round(slope, 2),
                    projected_value_next_5=min(100.0, projected),
                    risk_level="high" if projected >= 85.0 else "medium",
                    message=f"Gradual {metric} growth detected (+{slope:.1f}%/sample; potential saturation risk).",
                )
            )
        elif metric == "http_error_rate" and slope > 1.0 and projected > 10.0:
            warnings.append(
                EarlyWarning(
                    service_name=svc,
                    metric_name=metric,
                    current_value=round(current, 2),
                    slope_per_sample=round(slope, 2),
                    projected_value_next_5=min(100.0, projected),
                    risk_level="high",
                    message=f"Sustained error rate increase (+{slope:.1f}%/sample; elevated failure risk).",
                )
            )
    return warnings
