"""Phase 13 tests: OTel OTLP ingestion, Prometheus/PostgreSQL connectors, timeline, RCA, and demo guards."""

from datetime import UTC, datetime, timedelta

from app.core.config import get_settings
from app.core.demo_guard import demo_rate_limiter
from app.integrations.prometheus_connector import check_prometheus_connection, query_prometheus_template


def _register_and_create_org(client, email: str, org_name: str):
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Phase13 SRE", "password": "StrongPassword123!"},
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    org = client.post(
        "/api/v1/organizations",
        headers=headers,
        json={"name": org_name, "slug": org_name.lower().replace(" ", "-"), "description": "Phase 13 integration org"},
    )
    assert org.status_code == 201
    return headers, org.json()["id"]


def test_otel_ingestion_redaction_and_unified_timeline(client):
    """OTLP ingestion stores instrumented telemetry, redacts secrets, and feeds the unified timeline."""
    headers, org_id = _register_and_create_org(client, "p13_otel@example.com", "P13 OTel Org")

    # 1. Ingest OTLP metrics
    m_res = client.post(
        f"/api/v1/organizations/{org_id}/integrations/otel/metrics",
        headers=headers,
        json={
            "items": [
                {
                    "service_name": "checkout-api",
                    "metric_name": "api_latency_ms",
                    "value": 845.2,
                    "unit": "ms",
                    "environment": "production",
                    "version": "v2.4.1",
                }
            ]
        },
    )
    assert m_res.status_code == 201
    assert m_res.json()["provenance"] == "instrumented_otel"

    # 2. Ingest OTLP logs with sensitive credential that must be redacted
    synthetic_tok = "ghp_" + ("1234567890abcdef" * 2) + "1234"
    l_res = client.post(
        f"/api/v1/organizations/{org_id}/integrations/otel/logs",
        headers=headers,
        json={
            "items": [
                {
                    "service_name": "checkout-api",
                    "severity": "ERROR",
                    "message": f"Upstream timeout using token {synthetic_tok}",
                    "trace_id": "trace-p13-001",
                    "span_id": "span-root-01",
                }
            ]
        },
    )
    assert l_res.status_code == 201

    logs = client.get(f"/api/v1/organizations/{org_id}/observability/logs", headers=headers).json()
    assert len(logs) == 1
    assert "ghp_" not in logs[0]["message"]
    assert "instrumented_otel" in logs[0]["metadata_json"]

    # 3. Ingest OTLP distributed trace spans (parent -> child propagation)
    t_res = client.post(
        f"/api/v1/organizations/{org_id}/integrations/otel/traces",
        headers=headers,
        json={
            "items": [
                {
                    "trace_id": "trace-p13-001",
                    "span_id": "span-root-01",
                    "service_name": "api-gateway",
                    "operation_name": "POST /checkout",
                    "duration_ms": 910.0,
                    "status_code": 503,
                },
                {
                    "trace_id": "trace-p13-001",
                    "span_id": "span-child-02",
                    "parent_span_id": "span-root-01",
                    "service_name": "checkout-api",
                    "operation_name": "SELECT orders",
                    "duration_ms": 880.0,
                    "status_code": 503,
                },
            ]
        },
    )
    assert t_res.status_code == 201
    assert t_res.json()["ingested"] == 2

    # 4. Unified timeline aggregates OTLP logs and failing trace spans
    tl = client.get(f"/api/v1/organizations/{org_id}/integrations/timeline", headers=headers)
    assert tl.status_code == 200
    events = tl.json()
    sources = {e["source"] for e in events}
    assert "centralized_logs" in sources
    assert "distributed_traces" in sources
    assert all(e["fact_type"] in {"observed_fact", "inferred_relationship", "recommended_action"} for e in events)


def test_integration_health_center_prometheus_and_postgres(client, monkeypatch):
    """Integration Health Center tracks real verification state and blocks SSRF targets."""
    headers, org_id = _register_and_create_org(client, "p13_health@example.com", "P13 Health Org")

    # Initial status must not falsely claim connected
    status_res = client.get(f"/api/v1/organizations/{org_id}/integrations/status", headers=headers)
    assert status_res.status_code == 200
    providers = {c["provider"]: c for c in status_res.json()["integrations"]}
    assert providers["prometheus"]["status"] == "not_configured"
    assert providers["postgresql"]["status"] == "not_configured"

    # SSRF guard blocks loopback/private Prometheus URL
    ssrf_res = client.post(
        f"/api/v1/organizations/{org_id}/integrations/configs",
        headers=headers,
        json={
            "provider": "prometheus",
            "display_name": "Local Prom",
            "endpoint_url": "http://127.0.0.1:9090",
        },
    )
    assert ssrf_res.status_code == 400

    # Configure OpenTelemetry & verify
    cfg_otel = client.post(
        f"/api/v1/organizations/{org_id}/integrations/configs",
        headers=headers,
        json={"provider": "opentelemetry", "display_name": "OTLP Collector"},
    )
    assert cfg_otel.status_code == 201
    assert cfg_otel.json()["status"] == "configured_unverified"

    ver_otel = client.post(
        f"/api/v1/organizations/{org_id}/integrations/configs/opentelemetry/verify",
        headers=headers,
    )
    assert ver_otel.status_code == 200
    assert ver_otel.json()["status"] == "connected"

    # Check history recorded
    checks = client.get(f"/api/v1/organizations/{org_id}/integrations/checks", headers=headers)
    assert checks.status_code == 200
    assert len(checks.json()) == 1

    # Prometheus SSRF check & mocked query
    prom_ssrf = check_prometheus_connection("http://169.254.169.254")
    assert prom_ssrf["status"] == "unavailable"

    class _FakeResp:
        status_code = 200
        content = b'{"status":"success","data":{"result":[]}}'

        def raise_for_status(self):
            return None

        def json(self):
            return {"status": "success", "data": {"result": []}}

    monkeypatch.setattr(
        "app.integrations.prometheus_connector.validate_monitoring_url",
        lambda u, is_demo_target=False: u,
    )
    monkeypatch.setattr("httpx.Client.get", lambda self, url, **kwargs: _FakeResp())
    q_res = query_prometheus_template("https://prom.example.com", "cpu_utilization")
    assert q_res["status"] == "success"
    assert q_res["template"] == "cpu_utilization"

    # PostgreSQL invalid DSN returns unavailable safely
    pg_res = client.post(
        f"/api/v1/organizations/{org_id}/integrations/postgresql/inspect",
        headers=headers,
        json={"dsn": "sqlite:///./invalid.db"},
    )
    assert pg_res.status_code == 200
    assert pg_res.json()["status"] == "unavailable"


def test_deployment_correlation_rca_and_copilot(client):
    """Deployment correlation links post-deploy anomalies and feeds Hybrid RCA and Copilot."""
    headers, org_id = _register_and_create_org(client, "p13_rca@example.com", "P13 RCA Org")

    # Create a deployment and an anomaly shortly after
    dep = client.post(
        f"/api/v1/organizations/{org_id}/delivery/deployments",
        headers=headers,
        json={
            "service_name": "payment-api",
            "commit_sha": "abcdef1234567890",
            "branch": "main",
            "release_version": "v3.1.0",
            "environment": "production",
        },
    )
    assert dep.status_code == 201

    # Inject metrics so anomaly detection triggers on payment-api
    now = datetime.now(UTC)
    for idx in range(12):
        val = 45.0 if idx < 10 else 950.0
        client.post(
            f"/api/v1/organizations/{org_id}/observability/metrics",
            headers=headers,
            json={
                "service_name": "payment-api",
                "metric_name": "api_latency_ms",
                "value": val,
                "unit": "ms",
                "recorded_at": (now - timedelta(minutes=12 - idx)).isoformat(),
            },
        )
    anom = client.post(
        f"/api/v1/organizations/{org_id}/reliability/anomalies/detect",
        headers=headers,
        json={"service_name": "payment-api", "metric_name": "api_latency_ms", "method": "static_threshold"},
    )
    assert anom.status_code == 200

    corr = client.post(
        f"/api/v1/organizations/{org_id}/integrations/deployments/correlate",
        headers=headers,
    )
    assert corr.status_code == 200
    assert len(corr.json()) >= 1
    assert corr.json()[0]["is_temporal_correlation_only"] is True

    # Copilot references deployment correlations
    ask = client.post(
        f"/api/v1/organizations/{org_id}/enterprise/assistant/ask",
        headers=headers,
        json={"question": "Which deployment preceded recent anomalies?"},
    )
    assert ask.status_code == 200
    assert "Temporal correlation" in ask.json()["answer"]


def test_public_demo_blocks_external_integrations_and_repo_scans(client, monkeypatch):
    """Public demo visitors cannot configure external integrations, GitHub, or host repo scans."""
    monkeypatch.setenv("PUBLIC_DEMO_MODE", "true")
    monkeypatch.setenv("DEMO_RATE_LIMIT_PER_MINUTE", "60")
    get_settings.cache_clear()
    demo_rate_limiter.reset()
    try:
        sess = client.post("/api/v1/auth/demo-session").json()
        headers = {"Authorization": f"Bearer {sess['access_token']}"}
        org_id = client.get("/api/v1/organizations", headers=headers).json()[0]["id"]

        r1 = client.post(
            f"/api/v1/organizations/{org_id}/integrations/configs",
            headers=headers,
            json={"provider": "prometheus", "display_name": "Blocked Prom"},
        )
        assert r1.status_code == 403

        r2 = client.post(
            f"/api/v1/organizations/{org_id}/delivery/github/integrations",
            headers=headers,
            json={
                "installation_name": "BlockedGH",
                "account_login": "attacker",
                "webhook_secret": "supersecret123456",
            },
        )
        assert r2.status_code == 403

        r3 = client.post(
            f"/api/v1/organizations/{org_id}/devsecops/scans",
            headers=headers,
            json={"scan_type": "secret", "target_path": "."},
        )
        assert r3.status_code == 403
    finally:
        demo_rate_limiter.reset()
        get_settings.cache_clear()
