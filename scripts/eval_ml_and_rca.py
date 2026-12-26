"""Reproducible held-out ML anomaly benchmark & Hybrid RCA accuracy evaluation."""

from __future__ import annotations

import json
import sys
import time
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
from app.models.organization import Organization  # noqa: E402
from app.models.reliability import Incident  # noqa: E402


def main() -> int:
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    with SessionLocal() as db:
        org = Organization(name="ML Eval Org", slug="ml-eval-org")
        db.add(org)
        db.commit()
        db.refresh(org)

        # Generate baseline & faulted telemetry for chronological held-out evaluation
        simulate_demo_traffic(db, org.id, requests_count=25)
        fault_registry.set_fault("order-service", "latency", latency_ms=950.0, error_rate=0.45, ttl_seconds=120)
        simulate_demo_traffic(db, org.id, requests_count=15)
        fault_registry.clear_fault("order-service")

        # Train & evaluate 6-model benchmark on chronological split
        df = _build_training_dataframe(db, org.id, "latency_ms", "order-service")
        evals, _ = train_and_evaluate_models(df, organization_id=org.id)
        print("ML Held-Out Benchmark Results:")
        for m in evals:
            print(
                f"- {m.model_name}: precision={m.precision}, recall={m.recall}, "
                f"f1={m.f1_score}, fpr={m.false_positive_rate}, latency_ms={m.detection_latency_ms}"
            )

        # Controlled RCA scenario evaluation (fault on mock-payment-service / order-service)
        top1_hits = 0
        top3_hits = 0
        scenarios = [
            ("mock-payment-service", "http_error"),
            ("order-service", "latency"),
        ]
        rca_latencies: list[float] = []
        for target_svc, ftype in scenarios:
            fault_registry.set_fault(target_svc, ftype, latency_ms=850.0, error_rate=0.6, ttl_seconds=60)
            simulate_demo_traffic(db, org.id, requests_count=8)
            inc = Incident(
                organization_id=org.id,
                title=f"Controlled {ftype} on {target_svc}",
                description=f"Simulated {ftype} failure",
                severity="P2",
                affected_services_json=f'["{target_svc}", "api-gateway"]',
            )
            db.add(inc)
            db.commit()
            db.refresh(inc)

            t0 = time.perf_counter()
            report = generate_root_cause_report(db, org.id, inc)
            rca_latencies.append((time.perf_counter() - t0) * 1000.0)
            fault_registry.clear_fault(target_svc)

            hyps = json.loads(report.candidates_json or "[]")
            ranked_services = [c.get("service_name", c.get("service", "")) for c in hyps]
            if ranked_services and target_svc in ranked_services[:1]:
                top1_hits += 1
            if target_svc in ranked_services[:3]:
                top3_hits += 1

        print(
            f"RCA Evaluation ({len(scenarios)} controlled scenarios): "
            f"Top-1={top1_hits}/{len(scenarios)}, Top-3={top3_hits}/{len(scenarios)}, "
            f"mean_rca_latency_ms={round(sum(rca_latencies)/len(rca_latencies), 2)}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
