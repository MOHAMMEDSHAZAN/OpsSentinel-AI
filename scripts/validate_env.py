"""Environment configuration validator for OpsSentinel AI."""

from __future__ import annotations

import os
from pathlib import Path


def main() -> int:
    errors: list[str] = []
    warnings: list[str] = []

    app_env = os.getenv("APP_ENV", "development")
    secret_key = os.getenv("SECRET_KEY", "")
    db_url = os.getenv("DATABASE_URL", "sqlite:///./opssentinel.db")

    if app_env == "production":
        if len(secret_key) < 32 or "change-me" in secret_key or "dev-only" in secret_key:
            errors.append("SECRET_KEY must be a secure >=32 character random value in production.")
        if db_url.startswith("sqlite"):
            errors.append("Production mode requires PostgreSQL DATABASE_URL (not SQLite).")
    else:
        if not secret_key:
            warnings.append("SECRET_KEY not set in environment; backend will use dev fallback.")

    env_example = Path(__file__).resolve().parents[1] / ".env.example"
    if not env_example.exists():
        errors.append(".env.example is missing.")

    for w in warnings:
        print(f"[WARN] {w}")
    for e in errors:
        print(f"[ERROR] {e}")

    if errors:
        return 1
    db_kind = "sqlite" if db_url.startswith("sqlite") else "postgresql"
    print(f"Environment validation passed (APP_ENV={app_env}, DB={db_kind}).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
