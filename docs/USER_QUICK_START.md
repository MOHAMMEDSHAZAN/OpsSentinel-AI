# User Quick Start Guide — OpsSentinel AI

## Prerequisites
- Python 3.13+, Node.js 22+, Git
- Optional: Docker & Docker Compose (for containerized PostgreSQL + Redis stack)

## 1. Clone & Configure
```bash
git clone https://github.com/MOHAMMEDSHAZAN/OpsSentinel-AI.git
cd OpsSentinel-AI
cp .env.example .env
```
> Update `SECRET_KEY` in `.env` before any non-local deployment. Never commit `.env`.

## 2. Start Backend & Frontend (Local Dev)
```bash
# Terminal 1 — Backend
cd backend
python -m venv .venv
.venv\Scripts\activate      # Windows (or source .venv/bin/activate on Linux/macOS)
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload

# Terminal 2 — Frontend
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`.

## 3. Run Flagship Demo Workflow
1. Register a user at `/register` and create an organization at `/organizations`.
2. Register local demo services in `/services` and generate demo telemetry in `/infrastructure`.
3. Inject a controlled local fault, detect anomalies in `/anomalies`, run Hybrid RCA in `/incidents`, and test dry-run + approved recovery in `/remediation`.

## Troubleshooting
- **CORS blocked:** Ensure `CORS_ORIGINS` in `.env` includes your frontend origin (`http://localhost:5173` or `http://localhost:8080`).
- **Migration error:** Run `alembic upgrade head` inside `backend/` before starting `uvicorn`.
