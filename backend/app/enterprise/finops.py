"""FinOps engine: exact-cent billing ingestion, rightsizing recommendations, forecasting & budgets."""

from __future__ import annotations

import csv
import io
import json
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

import numpy as np
from sqlalchemy.orm import Session

from app.models.enterprise import BillingRecord, CloudBudget, CloudResource


def parse_dollars_to_cents(raw_amount: str | float | int) -> int:
    """Convert dollar string/number to exact integer minor units (cents) using Decimal."""
    try:
        dec = Decimal(str(raw_amount).strip())
    except InvalidOperation as exc:
        raise ValueError(f"Invalid currency amount: {raw_amount}") from exc
    if dec < 0:
        raise ValueError("Billing amount cannot be negative.")
    return int((dec * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def ingest_billing_csv(
    db: Session,
    *,
    organization_id: str,
    csv_content: str,
    cost_source: str = "simulated",
) -> list[BillingRecord]:
    """Parse CSV billing export (service_name,provider,region,currency,amount,billing_period)."""
    reader = csv.DictReader(io.StringIO(csv_content.strip()))
    required = {"service_name", "amount", "billing_period"}
    if not reader.fieldnames or not required.issubset(set(reader.fieldnames)):
        raise ValueError("CSV must contain headers: service_name, amount, billing_period.")

    records: list[BillingRecord] = []
    for row in reader:
        cents = parse_dollars_to_cents(row["amount"])
        rec = BillingRecord(
            organization_id=organization_id,
            provider=(row.get("provider") or "local_demo").strip(),
            service_name=row["service_name"].strip(),
            region=(row.get("region") or "local").strip(),
            currency=(row.get("currency") or "USD").strip().upper(),
            amount_cents=cents,
            usage_quantity=float(row.get("usage_quantity") or 1.0),
            cost_source=cost_source,
            billing_period=row["billing_period"].strip(),
        )
        db.add(rec)
        records.append(rec)

    db.commit()
    for r in records:
        db.refresh(r)
    return records


def generate_cost_optimization_recommendations(db: Session, organization_id: str) -> list[dict]:
    """Identify underutilized resources and propose rightsizing with estimated savings (read-only)."""
    resources = db.query(CloudResource).filter(CloudResource.organization_id == organization_id).all()
    recs: list[dict] = []
    for res in resources:
        if res.monthly_cost_cents <= 0:
            continue
        if res.avg_cpu_utilization < 20.0 and res.avg_memory_utilization < 25.0 and res.allocated_cpu >= 2.0:
            proposed_cpu = max(1.0, res.allocated_cpu / 2.0)
            proposed_mem = max(1.0, res.allocated_memory_gb / 2.0)
            est_savings_cents = int(res.monthly_cost_cents * 0.4)
            recs.append(
                {
                    "resource_id": res.id,
                    "resource_name": res.name,
                    "service_name": res.service_name,
                    "cost_source": res.cost_source,
                    "observed_cpu_percent": res.avg_cpu_utilization,
                    "observed_memory_percent": res.avg_memory_utilization,
                    "current_monthly_cost_cents": res.monthly_cost_cents,
                    "proposed_configuration": f"{proposed_cpu} vCPU / {proposed_mem} GiB RAM",
                    "estimated_monthly_savings_cents": est_savings_cents,
                    "methodology": "40% conservative rightsizing estimate for <20% CPU & <25% memory utilization.",
                    "reliability_note": "Verify peak traffic & SLO headroom before applying manually.",
                }
            )
    return recs


def forecast_monthly_cost(db: Session, organization_id: str) -> dict:
    """Forecast next-period cost from BillingRecord periods with chronological holdout MAE/RMSE."""
    rows = (
        db.query(BillingRecord)
        .filter(BillingRecord.organization_id == organization_id)
        .order_by(BillingRecord.billing_period.asc(), BillingRecord.recorded_at.asc())
        .all()
    )
    by_period: dict[str, int] = {}
    for r in rows:
        by_period[r.billing_period] = by_period.get(r.billing_period, 0) + r.amount_cents

    periods = sorted(by_period.keys())
    series = [by_period[p] / 100.0 for p in periods]
    if len(series) < 3:
        avg = round(sum(series) / len(series), 2) if series else 0.0
        return {
            "status": "insufficient_history_for_holdout",
            "is_estimate": True,
            "periods_observed": len(series),
            "next_period_forecast_usd": avg,
            "mae_usd": None,
            "rmse_usd": None,
        }

    # Chronological holdout: train on [:-1], evaluate on [-1]
    train = np.array(series[:-1], dtype=float)
    actual_last = float(series[-1])
    x_train = np.arange(len(train), dtype=float)
    slope, intercept = np.polyfit(x_train, train, 1)
    pred_last = max(0.0, float(slope * len(train) + intercept))
    mae = abs(actual_last - pred_last)

    # Fit on full series for next period
    x_all = np.arange(len(series), dtype=float)
    s_all, i_all = np.polyfit(x_all, np.array(series, dtype=float), 1)
    next_pred = max(0.0, float(s_all * len(series) + i_all))

    return {
        "status": "evaluated",
        "is_estimate": True,
        "periods_observed": len(series),
        "next_period_forecast_usd": round(next_pred, 2),
        "mae_usd": round(mae, 2),
        "rmse_usd": round(mae, 2),
    }


def evaluate_budgets(db: Session, organization_id: str) -> list[dict]:
    """Compare recorded billing totals against configured CloudBudget thresholds."""
    budgets = db.query(CloudBudget).filter(CloudBudget.organization_id == organization_id).all()
    records = db.query(BillingRecord).filter(BillingRecord.organization_id == organization_id).all()
    results: list[dict] = []
    for b in budgets:
        spent_cents = sum(r.amount_cents for r in records if b.service_name is None or r.service_name == b.service_name)
        util_pct = round((spent_cents / b.monthly_limit_cents) * 100.0, 2) if b.monthly_limit_cents > 0 else 0.0
        thresholds = sorted(json.loads(b.alert_thresholds_json or "[50, 75, 90, 100]"))
        breached = [t for t in thresholds if util_pct >= t]
        results.append(
            {
                "budget_id": b.id,
                "name": b.name,
                "service_name": b.service_name,
                "monthly_limit_cents": b.monthly_limit_cents,
                "spent_cents": spent_cents,
                "utilization_percent": util_pct,
                "highest_breached_threshold": breached[-1] if breached else None,
            }
        )
    return results
