"""Reproducible 6-model ML validation & 30-scenario Hybrid RCA evaluation."""

from __future__ import annotations

import json
import sys
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.api.v1.reliability import _build_training_dataframe  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.demo.simulator import fault_registry, simulate_demo_traffic  # noqa: E402
from app.incidents.rca import generate_root_cause_report  # noqa: E402
from app.ml.pipeline import train_and_evaluate_models  # noqa: E402
from app.models.deployment import Deployment  # noqa: E402
from app.models.observability import LogEntry, ServiceDependency, TraceSpan  # noqa: E402
from app.models.organization import Organization  # noqa: E402
from app.models.reliability import AnomalyRecord, Incident  # noqa: E402

SCENARIO_TYPES = [
    ("database_connectivity", "postgres-primary", "Connection refused on :5432", 503, 450.0, "error_rate"),
    ("database_latency", "postgres-primary", "Slow SQL query on orders (890ms)", 200, 890.0, "latency_ms"),
    ("api_latency", "order-service", "High p95 latency on /orders", 200, 780.0, "latency_ms"),
    ("http_error_spike", "api-gateway", "502 Bad Gateway spike on route", 502, 120.0, "error_rate"),
    ("cpu_saturation", "order-service", "Worker CPU utilization at 98.4%", 200, 520.0, "cpu_percent"),
    ("memory_pressure", "product-service", "OOM warning: heap usage 94.2%", 500, 610.0, "memory_percent"),
    ("dependency_unavailability", "mock-payment-service", "Payment provider 503", 503, 950.0, "error_rate"),
    ("failed_deployment", "user-service", "Unhandled KeyError after v2.4.1", 500, 340.0, "error_rate"),
    ("cascading_failure", "mock-payment-service", "Downstream payment timeout", 504, 1100.0, "latency_ms"),
    ("concurrent_independent", "notification-service", "SMTP relay timeout", 500, 670.0, "error_rate"),
    ("transient_failure", "product-service", "Transient cache miss burst", 503, 410.0, "latency_ms"),
    ("background_worker", "notification-service", "Queue consumer dead-letter", 500, 820.0, "queue_lag"),
]


def _run_rca_scenarios(db, org_id: str, count: int, offset: int = 0) -> dict:
    top1 = 0
    top3 = 0
    mrr_sum = 0.0
    incorrect = 0
    latencies: list[float] = []

    edges = [
        ("api-gateway", "order-service"),
        ("order-service", "product-service"),
        ("order-service", "mock-payment-service"),
        ("order-service", "postgres-primary"),
        ("api-gateway", "user-service"),
        ("order-service", "notification-service"),
    ]
    for src, tgt in edges:
        exists = (
            db.query(ServiceDependency)
            .filter(
                ServiceDependency.organization_id == org_id,
                ServiceDependency.source_service == src,
                ServiceDependency.target_service == tgt,
            )
            .first()
        )
        if not exists:
            db.add(
                ServiceDependency(
                    organization_id=org_id,
                    source_service=src,
                    target_service=tgt,
                    dependency_type="http",
                )
            )
    db.commit()

    for idx in range(count):
        cat, true_svc, msg, status_code, dur_ms, metric = SCENARIO_TYPES[(idx + offset) % len(SCENARIO_TYPES)]
        now = datetime.now(UTC) + timedelta(minutes=(idx + offset) * 40)

        # Seed isolated scenario telemetry inside [now - 5m, now]
        db.add(
            TraceSpan(
                organization_id=org_id,
                trace_id=f"eval-tr-{offset}-{idx}",
                span_id=f"sp-{offset}-{idx}",
                service_name=true_svc,
                operation_name=f"{cat}.op",
                duration_ms=dur_ms,
                status_code=status_code,
                is_error=status_code >= 500,
                started_at=now - timedelta(seconds=30),
            )
        )
        db.add(
            LogEntry(
                organization_id=org_id,
                service_name=true_svc,
                level="ERROR" if status_code >= 500 else "WARNING",
                message=f"[{cat}] {msg}",
                fingerprint=f"fp-{offset}-{idx}",
                created_at=now - timedelta(seconds=20),
            )
        )
        db.add(
            AnomalyRecord(
                organization_id=org_id,
                service_name=true_svc,
                category=cat,
                metric_name=metric,
                observed_value=dur_ms,
                expected_baseline=100.0,
                anomaly_score=4.2 + (idx % 3) * 0.5,
                severity="high",
                model_version="eval",
                detected_at=now - timedelta(seconds=15),
            )
        )
        if cat == "failed_deployment":
            db.add(
                Deployment(
                    organization_id=org_id,
                    service_name=true_svc,
                    environment="production",
                    branch="main",
                    commit_sha=f"deadbeef{idx:04d}",
                    release_version=f"v2.4.{idx}",
                    status="Failed",
                    deployed_at=now - timedelta(minutes=10),
                )
            )
        if cat == "cascading_failure":
            # Upstream caller also shows secondary 502 span
            db.add(
                TraceSpan(
                    organization_id=org_id,
                    trace_id=f"eval-tr-{offset}-{idx}-up",
                    span_id=f"sp-{offset}-{idx}-up",
                    service_name="order-service",
                    operation_name="upstream.call",
                    duration_ms=dur_ms + 50,
                    status_code=502,
                    is_error=True,
                    started_at=now - timedelta(seconds=10),
                )
            )

        inc = Incident(
            organization_id=org_id,
            title=f"Scenario {offset + idx + 1}: {cat}",
            description=msg,
            severity="P2",
            affected_services_json=json.dumps([true_svc, "api-gateway", "order-service"]),
            fault_onset_at=now - timedelta(minutes=1),
            detected_at=now,
        )
        db.add(inc)
        db.commit()
        db.refresh(inc)

        t0 = time.perf_counter()
        report = generate_root_cause_report(db, org_id, inc)
        latencies.append((time.perf_counter() - t0) * 1000.0)

        hyps = json.loads(report.candidates_json or "[]")
        ranked = [c.get("service_name", "") for c in hyps]
        if ranked and ranked[0] == true_svc:
            top1 += 1
        else:
            incorrect += 1
        if true_svc in ranked[:3]:
            top3 += 1
            rank_pos = ranked.index(true_svc) + 1
            mrr_sum += 1.0 / rank_pos

    return {
        "scenarios": count,
        "top1_accuracy": round(top1 / count, 4),
        "top3_accuracy": round(top3 / count, 4),
        "mrr": round(mrr_sum / count, 4),
        "incorrect_attribution_rate": round(incorrect / count, 4),
        "mean_latency_ms": round(sum(latencies) / count, 2),
    }


def main() -> int:
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    with SessionLocal() as db:
        org = Organization(name="ML & RCA Eval Org", slug="ml-rca-eval")
        db.add(org)
        db.commit()
        db.refresh(org)

        # Scenario-grouped chronological ML dataset (baseline + 2 distinct fault bursts)
        simulate_demo_traffic(db, org.id, requests_count=30)
        fault_registry.set_fault("order-service", "latency", latency_ms=950.0, error_rate=0.45, ttl_seconds=120)
        simulate_demo_traffic(db, org.id, requests_count=15)
        fault_registry.clear_fault("order-service")

        df = _build_training_dataframe(db, org.id, "latency_ms", "order-service")
        pos = int((df["label"] == 1).sum())
        neg = int((df["label"] == 0).sum())
        print(f"ML Dataset: total={len(df)} samples (positive={pos}, negative={neg}, chronological 70/30 split)")
        evals, _ = train_and_evaluate_models(df, organization_id=org.id)
        for m in evals:
            print(
                f"- {m.model_name}: P={m.precision}, R={m.recall}, F1={m.f1_score}, "
                f"PR_AUC={m.pr_auc}, FPR={m.false_positive_rate}, latency_ms={m.detection_latency_ms}"
            )

        # Realistic noisy/drifting 180-sample operational series (chronological 70/30 split)
        import numpy as np
        import pandas as pd
        import psutil

        rng = np.random.default_rng(42)
        n = 180
        ts = [datetime.now(UTC) - timedelta(minutes=n - i) for i in range(n)]
        t_arr = np.arange(n, dtype=float)
        baseline = 95.0 + 18.0 * np.sin(t_arr / 14.0) + 0.22 * t_arr + rng.normal(0.0, 14.0, n)
        labels = np.zeros(n, dtype=int)
        for start, end in [(45, 58), (138, 154)]:
            baseline[start:end] += rng.uniform(75.0, 190.0, end - start)
            labels[start:end] = 1
        noisy_df = pd.DataFrame({"recorded_at": ts, "value": np.clip(baseline, 10.0, None), "label": labels})
        noisy_evals, _ = train_and_evaluate_models(noisy_df, organization_id=org.id)
        rss_mb = round(psutil.Process().memory_info().rss / (1024 * 1024), 2)
        print(
            f"Noisy/Drifting ML Dataset: total={n} "
            f"(positive={int(labels.sum())}, negative={int((labels == 0).sum())}), RSS={rss_mb} MB"
        )
        for m in noisy_evals:
            fnr = round(max(0.0, 1.0 - m.recall), 4)
            print(
                f"- {m.model_name}: P={m.precision}, R={m.recall}, F1={m.f1_score}, "
                f"PR_AUC={m.pr_auc}, FPR={m.false_positive_rate}, FNR={fnr}, latency_ms={m.detection_latency_ms}"
            )

        # Separate tuning (6 scenarios) vs held-out evaluation (24 scenarios)
        tuning_res = _run_rca_scenarios(db, org.id, count=6, offset=0)
        heldout_res = _run_rca_scenarios(db, org.id, count=24, offset=6)
        print(f"RCA Tuning (6 scenarios): {tuning_res}")
        print(f"RCA Held-Out (24 scenarios): {heldout_res}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
