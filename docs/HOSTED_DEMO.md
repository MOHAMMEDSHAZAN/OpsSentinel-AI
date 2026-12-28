# Single-service public demo

The `Dockerfile.demo` runs the existing React frontend, FastAPI backend and a background-job loop on the same origin. It is intended for a free, single-instance portfolio demonstration on Render, not a production deployment. Set `PUBLIC_DEMO_MODE=true`, `DEBUG=false`, and use `/api/v1/ready` as the readiness check. The default SQLite database and generated signing key are ephemeral: demo sessions and records can reset on restart, redeploy or free-tier inactivity. Do not enter real credentials or production data. External operations remain subject to the existing public-demo restrictions.

The frontend is built with `/api/v1` as its relative API URL. SPA deep links are supported. The runtime starts Alembic migrations before serving requests. A separate production worker and PostgreSQL configuration remain available through the existing deployment guides.
