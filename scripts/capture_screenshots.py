"""Launch backend + frontend, seed real demo data, verify layouts, and capture 18 screenshots."""

from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path

import httpx
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / "backend"
FRONTEND_DIR = ROOT / "frontend"
SCREENSHOTS_DIR = ROOT / "docs" / "screenshots"
PUBLIC_SCREENSHOTS_DIR = FRONTEND_DIR / "public" / "screenshots"


def wait_for_url(url: str, timeout_s: float = 30.0) -> None:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        try:
            r = httpx.get(url, timeout=2.0)
            if r.status_code < 500:
                return
        except Exception:
            pass
        time.sleep(0.5)
    raise RuntimeError(f"Timed out waiting for {url}")


def seed_demo_data(api_base: str) -> tuple[str, str]:
    email = "shazan.demo@opssentinel.dev"
    password = "DemoPassword!123"
    httpx.post(
        f"{api_base}/auth/register",
        json={"email": email, "password": password, "full_name": "Mohammed Shazan"},
        timeout=10.0,
    )
    login = httpx.post(
        f"{api_base}/auth/login",
        json={"email": email, "password": password},
        timeout=10.0,
    )
    login.raise_for_status()
    token = login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    org_res = httpx.post(
        f"{api_base}/organizations",
        json={"name": "OpsSentinel Enterprise Demo", "slug": "opssentinel-demo"},
        headers=headers,
        timeout=10.0,
    )
    if org_res.status_code == 409:
        orgs = httpx.get(f"{api_base}/organizations", headers=headers, timeout=10.0)
        orgs.raise_for_status()
        org_id = orgs.json()[0]["id"]
    else:
        org_res.raise_for_status()
        org_id = org_res.json()["id"]

    svc_ids: list[str] = []
    for svc_name, svc_type in [
        ("api-gateway", "gateway"),
        ("order-service", "api"),
        ("payment-service", "api"),
        ("postgres-primary", "database"),
    ]:
        s = httpx.post(
            f"{api_base}/organizations/{org_id}/services",
            json={
                "name": svc_name,
                "service_type": svc_type,
                "environment": "production",
                "owner_team": "sre-platform",
            },
            headers=headers,
            timeout=10.0,
        )
        if s.status_code < 300:
            svc_ids.append(s.json()["id"])

    # Telemetry, infra, dependencies
    httpx.post(
        f"{api_base}/organizations/{org_id}/observability/demo/traffic",
        json={"requests": 15},
        headers=headers,
        timeout=15.0,
    )
    httpx.post(
        f"{api_base}/organizations/{org_id}/observability/infrastructure/collect",
        headers=headers,
        timeout=10.0,
    )

    # Anomaly detection & incident + RCA
    httpx.post(
        f"{api_base}/organizations/{org_id}/reliability/anomalies/detect",
        json={"service_name": "order-service", "metric_name": "latency_ms", "window_minutes": 60},
        headers=headers,
        timeout=10.0,
    )
    inc = httpx.post(
        f"{api_base}/organizations/{org_id}/reliability/incidents",
        json={
            "title": "Elevated Latency on Order Service",
            "description": "P95 latency spike observed following downstream payment-service timeouts.",
            "severity": "P2",
            "affected_service_ids": svc_ids[:2],
        },
        headers=headers,
        timeout=10.0,
    )
    if inc.status_code < 300:
        inc_id = inc.json()["id"]
        httpx.post(
            f"{api_base}/organizations/{org_id}/reliability/incidents/{inc_id}/rca",
            headers=headers,
            timeout=10.0,
        )

    # Deployment, DevSecOps, JUnit tests, Runbooks, FinOps, SLO, Copilot
    httpx.post(
        f"{api_base}/organizations/{org_id}/deployments",
        json={
            "environment": "staging",
            "branch": "develop",
            "commit_sha": "dc6afe1000000000000000000000000000000000",
            "release_version": "v1.0.0-rc1",
            "changed_services": ["api-gateway", "order-service"],
            "is_simulated": True,
        },
        headers=headers,
        timeout=10.0,
    )
    httpx.post(
        f"{api_base}/organizations/{org_id}/devsecops/scans/secrets",
        json={"target_path": "backend/app/core/config.py"},
        headers=headers,
        timeout=10.0,
    )
    httpx.post(
        f"{api_base}/organizations/{org_id}/devsecops/tests/junit",
        json={
            "suite_name": "pytest-core",
            "commit_sha": "dc6afe1",
            "environment": "ci",
            "xml_payload": (
                '<testsuite name="pytest" tests="3" failures="1" time="1.42">'
                '<testcase classname="auth" name="test_login" time="0.21"/>'
                '<testcase classname="slo" name="test_burn_rate" time="0.45"/>'
                '<testcase classname="rca" name="test_bfs_cycle" time="0.76">'
                '<failure message="timeout">Timeout</failure></testcase>'
                "</testsuite>"
            ),
        },
        headers=headers,
        timeout=10.0,
    )
    httpx.post(
        f"{api_base}/organizations/{org_id}/remediation/runbooks",
        json={
            "name": "Reset Demo Fault & Verify Health",
            "description": "Clears active demo fault and verifies HTTP health probe.",
            "incident_category": "latency",
            "supported_service_type": "api",
            "action_id": "reset_demo_fault",
            "risk_level": "low",
        },
        headers=headers,
        timeout=10.0,
    )
    httpx.post(
        f"{api_base}/organizations/{org_id}/enterprise/finops/resources",
        json={
            "resource_name": "prod-api-cluster-01",
            "category": "compute",
            "provider": "local_demo",
            "service_name": "api-gateway",
            "allocated_cpu": 8.0,
            "allocated_memory_gb": 32.0,
            "avg_cpu_utilization": 18.0,
            "monthly_cost_cents": 42050,
            "is_simulated": True,
        },
        headers=headers,
        timeout=10.0,
    )
    httpx.post(
        f"{api_base}/organizations/{org_id}/enterprise/slos",
        json={
            "name": "Order Service Availability",
            "service_name": "order-service",
            "sli_type": "availability",
            "target_percent": 99.9,
            "window_days": 30,
        },
        headers=headers,
        timeout=10.0,
    )
    httpx.post(
        f"{api_base}/organizations/{org_id}/enterprise/assistant/ask",
        json={"question": "Summarize active incidents, SLO status, and FinOps savings."},
        headers=headers,
        timeout=10.0,
    )
    return email, password


def main() -> int:
    SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)
    PUBLIC_SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)

    demo_db = BACKEND_DIR / f"opssentinel_ui_demo_{os.getpid()}.db"
    if demo_db.exists():
        demo_db.unlink()

    env = os.environ.copy()
    env["DATABASE_URL"] = f"sqlite:///{demo_db.as_posix()}"
    env["CORS_ORIGINS"] = (
        "http://127.0.0.1:4174,http://localhost:4174,http://127.0.0.1:4173,"
        "http://localhost:4173,http://localhost:5173,http://127.0.0.1:5173"
    )

    uvicorn_exe = BACKEND_DIR / ".venv" / "Scripts" / "uvicorn.exe"
    if not uvicorn_exe.exists():
        uvicorn_exe = BACKEND_DIR / ".venv" / "bin" / "uvicorn"

    backend_proc = subprocess.Popen(
        [str(uvicorn_exe), "app.main:app", "--host", "127.0.0.1", "--port", "8000"],
        cwd=BACKEND_DIR,
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    frontend_proc = subprocess.Popen(
        ["npm", "run", "preview", "--", "--host", "127.0.0.1", "--port", "4174", "--strictPort"],
        cwd=FRONTEND_DIR,
        shell=(os.name == "nt"),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    try:
        wait_for_url("http://127.0.0.1:8000/api/v1/ready", timeout_s=30.0)
        wait_for_url("http://127.0.0.1:4174/", timeout_s=30.0)

        email, password = seed_demo_data("http://127.0.0.1:8000/api/v1")

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(viewport={"width": 1440, "height": 900})
            page = context.new_page()

            # 01 Landing Page
            page.goto("http://127.0.0.1:4174/", wait_until="networkidle")
            page.wait_for_timeout(500)
            page.screenshot(path=str(SCREENSHOTS_DIR / "01-landing-page.png"), full_page=True)

            # Sign in
            page.goto("http://127.0.0.1:4174/login", wait_until="networkidle")
            page.fill('input[type="email"]', email)
            page.fill('input[type="password"]', password)
            page.click('button[type="submit"]')
            page.wait_for_url(
                lambda u: "/organizations" in u or "/dashboard" in u, timeout=15000
            )
            page.wait_for_timeout(1200)

            # Verify interactive shell controls: theme toggle, sidebar collapse, global search jump
            theme_btn = page.get_by_role("button", name="Toggle color theme")
            if theme_btn.count() > 0:
                theme_btn.click()
                page.wait_for_timeout(200)
                is_light = page.evaluate("!document.documentElement.classList.contains('dark')")
                print(f"Theme toggle to light verified: {is_light}")
                theme_btn.click()
                page.wait_for_timeout(200)

            collapse_btn = page.get_by_role("button", name="Collapse sidebar")
            if collapse_btn.count() > 0:
                collapse_btn.click()
                page.wait_for_timeout(200)
                expand_btn = page.get_by_role("button", name="Expand sidebar")
                print(f"Sidebar collapse/expand verified: {expand_btn.count() > 0}")
                if expand_btn.count() > 0:
                    expand_btn.click()
                    page.wait_for_timeout(200)

            pages_to_capture = [
                ("02-executive-overview.png", "/dashboard"),
                ("03-live-monitoring.png", "/monitoring"),
                ("04-logs-explorer.png", "/logs"),
                ("05-service-topology.png", "/dependencies"),
                ("06-distributed-traces.png", "/traces"),
                ("07-anomaly-detection.png", "/anomalies"),
                ("08-incident-management.png", "/incidents"),
                ("09-root-cause-analysis.png", "/incidents"),
                ("10-deployment-safety.png", "/deployments"),
                ("11-devsecops.png", "/security"),
                ("12-test-reliability.png", "/test-reliability"),
                ("13-recovery-automation.png", "/remediation"),
                ("14-finops.png", "/finops"),
                ("15-slo-management.png", "/slos"),
                ("16-ai-copilot.png", "/copilot"),
                ("17-enterprise-reports.png", "/reports"),
                ("19-guided-demo.png", "/getting-started"),
            ]

            for filename, route in pages_to_capture:
                page.goto(f"http://127.0.0.1:4174{route}", wait_until="networkidle")
                page.wait_for_timeout(900)
                if filename == "09-root-cause-analysis.png":
                    rca_btn = page.get_by_role("button", name="Root Cause").first
                    if rca_btn.count() > 0:
                        rca_btn.click()
                        page.wait_for_timeout(500)
                overflow = page.evaluate(
                    "document.documentElement.scrollWidth > window.innerWidth + 2"
                )
                if overflow:
                    print(f"[WARN] Horizontal overflow detected on {route} at 1440x900")
                page.screenshot(path=str(SCREENSHOTS_DIR / filename), full_page=False)

            # Copy executive overview to frontend/public/screenshots for LandingPage preview
            (PUBLIC_SCREENSHOTS_DIR / "02-executive-overview.png").write_bytes(
                (SCREENSHOTS_DIR / "02-executive-overview.png").read_bytes()
            )

            # Check all 6 responsive viewports for zero horizontal overflow
            for label, vp in [
                ("Desktop 1920x1080", {"width": 1920, "height": 1080}),
                ("Desktop 1440x900", {"width": 1440, "height": 900}),
                ("Laptop 1366x768", {"width": 1366, "height": 768}),
                ("Tablet Landscape 1024x768", {"width": 1024, "height": 768}),
                ("Tablet Portrait 768x1024", {"width": 768, "height": 1024}),
                ("Mobile 390x844", {"width": 390, "height": 844}),
            ]:
                page.set_viewport_size(vp)
                page.goto("http://127.0.0.1:4174/dashboard", wait_until="networkidle")
                page.wait_for_timeout(450)
                ov = page.evaluate("document.documentElement.scrollWidth > window.innerWidth + 2")
                print(f"{label} overflow: {ov}")

            # 18 Mobile Layout (390x844)
            page.set_viewport_size({"width": 390, "height": 844})
            page.goto("http://127.0.0.1:4174/dashboard", wait_until="networkidle")
            page.wait_for_timeout(700)
            page.screenshot(path=str(SCREENSHOTS_DIR / "18-mobile-layout.png"), full_page=False)

            browser.close()
        print(f"Captured all 18 screenshots in {SCREENSHOTS_DIR}")
        return 0
    finally:
        backend_proc.terminate()
        frontend_proc.terminate()
        backend_proc.wait(timeout=5)
        frontend_proc.wait(timeout=5)
        if demo_db.exists():
            try:
                demo_db.unlink()
            except OSError:
                pass


if __name__ == "__main__":
    raise SystemExit(main())

