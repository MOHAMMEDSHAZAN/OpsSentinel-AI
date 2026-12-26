# Deployment Guide — OpsSentinel AI

## Local Development (Without Docker)
1. Copy `.env.example` to `.env`.
2. Start Backend:
   ```bash
   cd backend
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   uvicorn app.main:app --reload --port 8000
   ```
3. Start Frontend:
   ```bash
   cd frontend
   npm install
   npm run dev
   ```

## Docker Compose (Recommended Full Stack)
```bash
cp .env.example .env
docker compose up --build
```
Services: PostgreSQL, Redis, FastAPI Backend (`:8000`), React Frontend (`:5173`).

## Public Demo Mode (Zero-Cost Hosting Config)
OpsSentinel AI provides `PUBLIC_DEMO_MODE=true` with isolated ephemeral workspaces (`POST /api/v1/auth/demo-session`), per-IP rate limiting, 24-hour retention cleanup, and strict backend boundaries.
- **Backend (Render Free):** `render.yaml` (`alembic upgrade head` pre-deploy, `/api/v1/health` check).
- **Frontend (Vercel Free):** `frontend/vercel.json` (SPA rewrites, `VITE_API_BASE_URL` env var).
- **Database (Neon Free PostgreSQL 16):** Set `DATABASE_URL` in Render environment variables.
- See [docs/PUBLIC_DEMO_GUIDE.md](docs/PUBLIC_DEMO_GUIDE.md) for step-by-step setup and rollback instructions.
