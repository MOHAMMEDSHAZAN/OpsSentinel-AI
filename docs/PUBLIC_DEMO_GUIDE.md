# OpsSentinel AI — Public Demo Guide

## Overview
OpsSentinel AI includes a dedicated **`PUBLIC_DEMO_MODE`** designed for safe, zero-cost portfolio demonstrations. Every visitor receives an **isolated ephemeral workspace** with synthetic telemetry, strict backend security boundaries, per-IP rate limiting, and automatic 24-hour retention cleanup.

## Security & Isolation Guarantees
When `PUBLIC_DEMO_MODE=true` (or `APP_ENV=public_demo`), the FastAPI backend enforces:
1. **Isolated Ephemeral Workspaces (`POST /api/v1/auth/demo-session`):**
   - Generates a unique `demo_<hex>@demo.opssentinel.example.com` user and a dedicated `public-demo-<hex>` organization with 4 pre-seeded demo services (`api-gateway`, `order-service`, `mock-payment-service`, `postgres-primary`).
   - Issues a short-lived 15-minute access JWT (`public_demo: true`) and a 24-hour refresh session.
   - Multi-tenant RBAC prevents visitors from viewing or modifying any other visitor's workspace (`403 Forbidden`).
2. **External Target & Webhook Restrictions:**
   - `POST /monitoring-targets` rejects non-demo external targets (`is_demo_target=False`) with `403 Forbidden`.
   - `POST /enterprise/notifications/channels` rejects outbound `webhook` channels with `403 Forbidden`.
3. **Safe Remediation Only:**
   - `POST /remediation/requests` and `POST /remediation/requests/{id}/execute` reject any request where `target_environment != "demo"` or `mode not in {"simulation", "local_demo"}` (`403 Forbidden`).
4. **Per-IP Sliding-Window Rate Limiting:**
   - Enforced in `observability_and_security_middleware` (`DEMO_RATE_LIMIT_PER_MINUTE=60` default), returning `HTTP 429` with `Retry-After: 60`.
5. **Automatic Expiration Cleanup:**
   - `prune_expired_demo_orgs(db, retention_hours=24)` removes `public-demo-%` organizations older than `DEMO_RETENTION_HOURS`.

## Free-Tier Hosting Architecture (Config-Ready)
| Layer | Recommended Free Provider | Config File | Notes |
|---|---|---|---|
| **Frontend SPA** | Vercel Free or Cloudflare Pages | `frontend/vercel.json` | Set `VITE_API_BASE_URL` to backend `/api/v1` URL |
| **Backend API** | Render Free Web Service | `render.yaml` | `preDeployCommand: alembic upgrade head`, health check `/api/v1/health`, cold starts after 15m idle |
| **PostgreSQL 16** | Neon Free Tier (0.5 GB) | `DATABASE_URL` env var | Persistent serverless PostgreSQL 16 |

## Deployment Steps (User-Authenticated)
1. Create a free PostgreSQL 16 database on **Neon** and copy the `postgresql+psycopg://...` connection string.
2. Connect the GitHub repository (`MOHAMMEDSHAZAN/OpsSentinel-AI`) in **Render** using `render.yaml`, set `DATABASE_URL` and `CORS_ORIGINS` (your Vercel URL), and deploy.
3. Connect `frontend/` in **Vercel** (`frontend/vercel.json`), set `VITE_API_BASE_URL=https://<your-render-app>.onrender.com/api/v1`, and deploy.
4. Verify `GET https://<your-render-app>.onrender.com/api/v1/health` returns `"public_demo_mode": true`.

## Rollback
- In Render: trigger **Rollback to previous deploy** from the Render Dashboard Events tab.
- In Vercel: promote the previous production deployment from the Deployments tab.
