"""Phase 15 final acceptance tests: full 20-step workflow, cross-tenant isolation, and repo integrity."""

from pathlib import Path


def _register_and_org(client, email: str, name: str):
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Phase15 Principal", "password": "StrongPassword123!"},
    )
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    org = client.post(
        "/api/v1/organizations",
        headers=headers,
        json={"name": name, "slug": name.lower().replace(" ", "-")},
    )
    assert org.status_code == 201
    return headers, org.json()["id"]


def test_phase15_flagship_acceptance_and_cross_tenant_isolation(client):
    """Verify full end-to-end reliability, integration, worker, report, and tenant isolation."""
    h1, org1 = _register_and_org(client, "p15_org1@example.com", "P15 Org One")
    h2, _org2 = _register_and_org(client, "p15_org2@example.com", "P15 Org Two")

    # 1. Register service & generate baseline demo traffic
    svc = client.post(
        f"/api/v1/organizations/{org1}/services",
        headers=h1,
        json={"name": "checkout-svc", "service_type": "backend", "environment": "demo", "owner_team": "core"},
    )
    assert svc.status_code == 201

    traffic = client.post(
        f"/api/v1/organizations/{org1}/observability/demo/traffic",
        headers=h1,
        json={"requests": 10},
    )
    assert traffic.status_code == 200

    # 2. Enqueue & process telemetry_aggregate worker job
    job = client.post(
        f"/api/v1/organizations/{org1}/platform/jobs",
        headers=h1,
        json={"job_type": "telemetry_aggregate", "idempotency_key": "p15-agg"},
    )
    assert job.status_code == 201
    step = client.post(f"/api/v1/organizations/{org1}/platform/jobs/process-next", headers=h1)
    assert step.status_code == 200 and step.json()["status"] == "completed"

    # 3. Inject local demo fault, detect anomaly, correlate alerts, and open incident
    fault = client.post(
        f"/api/v1/organizations/{org1}/observability/demo/faults",
        headers=h1,
        json={
            "service_name": "order-service",
            "fault_type": "latency",
            "latency_ms": 920.0,
            "error_rate": 0.4,
            "ttl_seconds": 120,
        },
    )
    assert fault.status_code == 200
    client.post(f"/api/v1/organizations/{org1}/observability/demo/traffic", headers=h1, json={"requests": 6})

    anom = client.post(
        f"/api/v1/organizations/{org1}/reliability/anomalies/detect",
        headers=h1,
        json={"service_name": "order-service", "metric_name": "latency_ms", "method": "static_threshold"},
    )
    assert anom.status_code == 200

    inc = client.post(
        f"/api/v1/organizations/{org1}/reliability/incidents",
        headers=h1,
        json={
            "title": "P15 Order Service Latency Spike",
            "description": "Acceptance test incident",
            "severity": "P2",
            "affected_services": ["order-service"],
        },
    )
    assert inc.status_code == 201
    inc_id = inc.json()["id"]

    # 4. Unified timeline, Hybrid RCA & Grounded Copilot
    tl = client.get(f"/api/v1/organizations/{org1}/integrations/timeline", headers=h1)
    assert tl.status_code == 200 and len(tl.json()) >= 1

    rca = client.post(f"/api/v1/organizations/{org1}/reliability/incidents/{inc_id}/rca", headers=h1)
    assert rca.status_code == 200

    copilot = client.post(
        f"/api/v1/organizations/{org1}/enterprise/assistant/ask",
        headers=h1,
        json={"question": "Summarize active incidents and root cause"},
    )
    assert copilot.status_code == 200 and "Active/Recent Incidents" in copilot.json()["answer"]

    # 5. Clear local demo fault, evaluate SLO, export executive CSV report, check platform health
    clr = client.delete(f"/api/v1/organizations/{org1}/observability/demo/faults/order-service", headers=h1)
    assert clr.status_code == 204

    slo = client.post(
        f"/api/v1/organizations/{org1}/enterprise/slos",
        headers=h1,
        json={
            "name": "Order Availability",
            "service_name": "order-service",
            "sli_type": "availability",
            "target_percentage": 99.5,
            "window_days": 30,
        },
    )
    assert slo.status_code == 201

    csv_rep = client.get(
        f"/api/v1/organizations/{org1}/enterprise/reports/export.csv",
        headers=h1,
    )
    assert csv_rep.status_code == 200 and "text/csv" in csv_rep.headers["content-type"]

    health = client.get(f"/api/v1/organizations/{org1}/platform/health-summary", headers=h1)
    assert health.status_code == 200 and health.json()["database"]["status"] == "healthy"

    # 6. Cross-tenant isolation across Phase 13 & Phase 14 endpoints
    assert client.get(f"/api/v1/organizations/{org1}/integrations/status", headers=h2).status_code == 403
    assert client.get(f"/api/v1/organizations/{org1}/platform/health-summary", headers=h2).status_code == 403
    assert client.get(f"/api/v1/organizations/{org1}/platform/jobs", headers=h2).status_code == 403


def test_release_artifacts_and_migrations_present():
    """Verify required release configs, OTel collector, K8s manifests, and Alembic migrations exist."""
    root = Path(__file__).resolve().parents[2]
    required = [
        "render.yaml",
        "frontend/vercel.json",
        "docker-compose.yml",
        "infrastructure/otel/otel-collector-config.yaml",
        "infrastructure/kubernetes/kustomization.yaml",
        "infrastructure/kubernetes/worker-deployment.yaml",
        "backend/migrations/versions/218647d2b2b0_initial_schema_phases_1_to_7.py",
        "backend/migrations/versions/c7a1f3d90e12_phase13_integrations_and_correlations.py",
        "backend/migrations/versions/d4f8a21b9c34_phase14_workers_retention_and_indexes.py",
    ]
    for rel in required:
        assert (root / rel).exists(), f"Missing release artifact: {rel}"
