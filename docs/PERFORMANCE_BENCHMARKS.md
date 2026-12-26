# Performance & Scalability Benchmarks (Phase 14)

**Script:** `scripts/load_test.py` (in-process ASGI + SQLite, Python 3.13.7 on Windows)  
**Endpoints Exercised:** `GET /api/v1/health`, `GET /api/v1/ready`, `GET /metrics`

| Concurrency | Total Requests | Throughput (req/s) | Mean (ms) | p50 (ms) | p95 (ms) | p99 (ms) | Error Rate | RSS Memory (MB) |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 4 | 60 | 117.49 | 33.29 | 30.36 | 57.89 | 72.98 | 0.0000 | 211.55 |
| 8 | 60 | 122.25 | 60.85 | 59.59 | 79.50 | 89.40 | 0.0000 | 212.23 |

**Limitations:** Measured in-process against SQLite on a single Windows laptop; multi-replica production throughput with PostgreSQL 16 + Redis depends on hosted CPU, network RTT, and connection pool sizing.
