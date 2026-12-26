"""Reproducible concurrent load test against in-process ASGI app (or live HTTP URL)."""

from __future__ import annotations

import os
import statistics
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import psutil

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from fastapi.testclient import TestClient  # noqa: E402

from app.main import create_app  # noqa: E402


def run_concurrent_load(concurrency: int = 8, total_requests: int = 80) -> dict:
    os.environ.setdefault("DATABASE_URL", "sqlite:///./load_test_tmp.db")
    app = create_app()
    latencies_ms: list[float] = []
    errors = 0

    with TestClient(app) as client:
        def _hit(idx: int) -> tuple[float, int]:
            path = ["/api/v1/health", "/api/v1/ready", "/metrics"][idx % 3]
            t0 = time.perf_counter()
            r = client.get(path)
            return (time.perf_counter() - t0) * 1000, r.status_code

        t_start = time.perf_counter()
        with ThreadPoolExecutor(max_workers=concurrency) as pool:
            for ms, code in pool.map(_hit, range(total_requests)):
                latencies_ms.append(ms)
                if code >= 400:
                    errors += 1
        total_sec = time.perf_counter() - t_start
    latencies_ms.sort()

    def pct(p: float) -> float:
        idx = min(len(latencies_ms) - 1, int(len(latencies_ms) * p))
        return round(latencies_ms[idx], 2)

    rss_mb = round(psutil.Process().memory_info().rss / (1024 * 1024), 2)
    return {
        "concurrency": concurrency,
        "total_requests": total_requests,
        "rps": round(total_requests / max(total_sec, 0.001), 2),
        "mean_ms": round(statistics.mean(latencies_ms), 2),
        "p50_ms": pct(0.50),
        "p95_ms": pct(0.95),
        "p99_ms": pct(0.99),
        "error_rate": round(errors / max(total_requests, 1), 4),
        "rss_mb": rss_mb,
    }


if __name__ == "__main__":
    for c in (4, 8):
        print(run_concurrent_load(concurrency=c, total_requests=60))
    tmp_db = ROOT / "backend" / "load_test_tmp.db"
    if tmp_db.exists():
        tmp_db.unlink()
