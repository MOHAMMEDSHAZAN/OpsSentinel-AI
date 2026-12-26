# Public Demonstration Environment Evaluation — OpsSentinel AI

## 1. Free / Low-Cost Hosting Evaluation

| Layer | Candidate Options | Free/Low-Cost Constraints | Security & Retention Notes |
| --- | --- | --- | --- |
| **Frontend** | Cloudflare Pages / Vercel Hobby | Static SPA hosting (`dist/`), global CDN, zero server cost | Configure `VITE_API_BASE_URL` over HTTPS; no secrets in bundle |
| **Backend** | Render Free / Fly.io Shared | Cold starts on free tier; 512 MB RAM cap (ML models stay lightweight) | Set `APP_ENV=demo`, `DEBUG=false`, strict `CORS_ORIGINS`, disable prod remediation |
| **PostgreSQL** | Neon Free / Supabase Free | 0.5 GB storage, auto-suspend on idle | Enforce `retention/prune` (7-day demo TTL) to stay well below quota |

## 2. Mandatory Guardrails Before Any Public Demo Deployment
- **Isolated Demo Data:** Dedicated ephemeral demo database with zero real customer/cloud credentials.
- **Read-Only / Scoped Access:** Public demo accounts restricted to demo organizations; active remediation & infrastructure mutations disabled outside local demo targets.
- **Abuse Controls:** Rate limiting at edge/reverse proxy, short JWT TTL (15–30 min), and scheduled nightly telemetry pruning (`POST /observability/retention/prune`).
- **Status:** Architecture evaluated; **no paid cloud infrastructure has been provisioned** without user approval.
