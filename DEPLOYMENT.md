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
