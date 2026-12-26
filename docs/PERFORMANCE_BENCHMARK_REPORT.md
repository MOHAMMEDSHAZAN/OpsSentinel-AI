# Performance Benchmark Report — OpsSentinel AI (`v1.0.0-rc1`)

## Scope & Methodology

- **Harness:** `scripts/benchmark.py` using FastAPI `TestClient` (in-process ASGI) backed by SQLite in-memory database (`StaticPool`) on Windows 11 (Python 3.13.7).
- **Note:** In-process ASGI benchmarks isolate application routing, Pydantic serialization, RBAC checks, and SQLAlchemy query latency without network or reverse-proxy overhead. Multi-worker PostgreSQL + Uvicorn throughput in Docker/Kubernetes is verified separately via CI smoke tests.

## Measured Results (`2026-12-24`)

| Endpoint | Iterations | Mean (ms) | p50 (ms) | p95 (ms) | p99 (ms) | Throughput (req/s) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `GET /api/v1/health` | 100 | 9.787 | 8.772 | 13.835 | 30.116 | 102.2 |
| `GET /api/v1/ready` | 100 | 9.040 | 8.384 | 13.460 | 28.501 | 110.6 |
| `GET /metrics` | 50 | 8.611 | 8.234 | 11.512 | 12.696 | 116.1 |
| `GET /api/v1/organizations/{id}/services` | 50 | 17.871 | 16.782 | 25.908 | 37.401 | 56.0 |
| `GET /api/v1/organizations/{id}/reliability/incidents` | 50 | 17.980 | 14.880 | 24.932 | 102.786 | 55.6 |
| `GET /api/v1/organizations/{id}/enterprise/slos` | 50 | 46.231 | 29.824 | 58.118 | 700.458 | 21.6 |

## Reproducibility

```bash
./backend/.venv/Scripts/python.exe scripts/benchmark.py
```
