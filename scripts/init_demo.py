"""Reproducible local demo workspace initializer for OpsSentinel AI.

Strictly intended for local development and demonstration environments.
Never use demo credentials in production.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))


def main() -> int:
    api_base = os.getenv("OPSSENTINEL_API_BASE", "http://127.0.0.1:8000/api/v1")
    email = os.getenv("DEMO_ADMIN_EMAIL", "demo.sre@opssentinel.local")
    password = os.getenv("DEMO_ADMIN_PASSWORD", "LocalDemoOnly!2026")

    if os.getenv("APP_ENV", "development") == "production":
        print("Refusing to initialize demo workspace when APP_ENV=production.", file=sys.stderr)
        return 1

    httpx.post(
        f"{api_base}/auth/register",
        json={"email": email, "password": password, "full_name": "Demo SRE"},
        timeout=10.0,
    )
    login = httpx.post(f"{api_base}/auth/login", json={"email": email, "password": password}, timeout=10.0)
    login.raise_for_status()
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    org_res = httpx.post(
        f"{api_base}/organizations",
        json={"name": "OpsSentinel Local Demo", "slug": f"demo-{os.getpid()}"},
        headers=headers,
        timeout=10.0,
    )
    org_res.raise_for_status()
    org_id = org_res.json()["id"]

    for svc_name, svc_type in [("api-gateway", "gateway"), ("order-service", "api"), ("postgres-primary", "database")]:
        httpx.post(
            f"{api_base}/organizations/{org_id}/services",
            json={"name": svc_name, "service_type": svc_type, "environment": "development", "owner_team": "sre"},
            headers=headers,
            timeout=10.0,
        )

    httpx.post(
        f"{api_base}/organizations/{org_id}/observability/demo/traffic",
        json={"requests": 12},
        headers=headers,
        timeout=15.0,
    )
    print(f"Initialized local demo organization {org_id} for {email}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
