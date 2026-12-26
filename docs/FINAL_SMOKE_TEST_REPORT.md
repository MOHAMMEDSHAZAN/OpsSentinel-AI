# Final Smoke Test Report — OpsSentinel AI (`v1.0.0-rc1`)

## Local End-to-End Smoke Verification

- **Script:** `scripts/smoke_test.py`
- **Status:** **PASSED** (`Smoke test PASSED all core Phases 1-8 checks in 2940.12 ms`)
- **Verified Flow:**
  1. Liveness probe (`GET /api/v1/health`) -> `200 OK`
  2. Readiness probe (`GET /api/v1/ready`) -> `200 OK`
  3. Prometheus metrics (`GET /metrics`) -> `200 OK`
  4. User registration & JWT login -> `201 Created` / `200 OK`
  5. Organization creation -> `201 Created`
  6. Service registration -> `201 Created`
  7. Demo microservices telemetry traffic generation -> `200 OK`
  8. Incident creation -> `201 Created`
  9. Grounded AI Operations Assistant query -> `200 OK`

## Automated Test Suites

- **Backend Ruff Lint (`ruff check app tests`):** `All checks passed!` (0 errors)
- **Backend Pytest (`pytest --cov=app --cov-report=term-missing`):** **26 passed, 0 failed**, **88% coverage** (5,005 statements, 600 missed)
- **Frontend TypeScript & Build (`tsc -b && vite build`):** **Passed** (`dist/` built cleanly)
- **Frontend Vitest (`vitest --run`):** **6 passed, 0 failed**
- **Environment Validator (`scripts/validate_env.py`):** **Passed**
- **Alembic Migration (`alembic upgrade head`):** **Verified** on clean SQLite DB and verified in CI against PostgreSQL 16.
