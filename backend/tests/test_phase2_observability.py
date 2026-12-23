"""Phase 2 Observability tests: metrics, log redaction, traces, dependencies, host collection, and fault injection."""


def _setup_org(client, email="obs@opssentinel.dev", slug="obs-org"):
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Obs Engineer", "password": "StrongPassword123!"},
    )
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    org = client.post(
        "/api/v1/organizations",
        headers=headers,
        json={"name": "Observability Org", "slug": slug},
    ).json()
    return headers, org["id"]


def test_prometheus_metrics_endpoint(client):
    res = client.get("/metrics")
    assert res.status_code == 200
    assert "opssentinel_http_requests_total" in res.text


def test_metrics_logs_redaction_and_tenant_isolation(client):
    headers_a, org_a = _setup_org(client, "obsa@opssentinel.dev", "obs-a")
    headers_b, _ = _setup_org(client, "obsb@opssentinel.dev", "obs-b")

    # Ingest metric
    m = client.post(
        f"/api/v1/organizations/{org_a}/observability/metrics",
        headers=headers_a,
        json={"service_name": "order-service", "metric_name": "cpu_percent", "value": 42.5, "unit": "percent"},
    )
    assert m.status_code == 201

    # Ingest log containing sensitive tokens -> must be redacted
    log_res = client.post(
        f"/api/v1/organizations/{org_a}/observability/logs",
        headers=headers_a,
        json={
            "service_name": "user-service",
            "level": "ERROR",
            "message": (
                "Auth failed with password=SuperSecret123! and "
                "Authorization: Bearer eyJhbGciOiJIUzI1NiJ9.payload12345.sig12345"
            ),
            "trace_id": "trace-abc-12345",
            "request_id": "req-001",
        },
    )
    assert log_res.status_code == 201
    body = log_res.json()
    assert "SuperSecret123!" not in body["message"]
    assert "eyJhbGciOiJIUzI1NiJ9" not in body["message"]
    assert "[REDACTED]" in body["message"]

    # Duplicate log detection via fingerprint
    dup = client.post(
        f"/api/v1/organizations/{org_a}/observability/logs",
        headers=headers_a,
        json={
            "service_name": "user-service",
            "level": "ERROR",
            "message": "Auth failed with password=OtherSecret999! and Authorization: Bearer abcdef123456",
            "trace_id": "trace-abc-99999",
        },
    )
    assert dup.status_code == 201
    assert dup.json()["fingerprint"] == body["fingerprint"]

    dedup_logs = client.get(
        f"/api/v1/organizations/{org_a}/observability/logs?deduplicate=true",
        headers=headers_a,
    )
    assert dedup_logs.status_code == 200
    assert len(dedup_logs.json()) == 1

    # Tenant isolation: Org B user cannot read Org A telemetry
    assert client.get(f"/api/v1/organizations/{org_a}/observability/metrics", headers=headers_b).status_code == 403
    assert client.get(f"/api/v1/organizations/{org_a}/observability/logs", headers=headers_b).status_code == 403


def test_demo_traffic_traces_dependencies_and_fault_injection(client):
    headers, org_id = _setup_org(client, "mesh@opssentinel.dev", "mesh-org")

    # External service rejected by fault injection allowlist
    bad_fault = client.post(
        f"/api/v1/organizations/{org_id}/observability/demo/faults",
        headers=headers,
        json={"service_name": "external-prod-db", "fault_type": "unavailable"},
    )
    assert bad_fault.status_code == 400

    # Inject controlled fault into mock-payment-service
    fault = client.post(
        f"/api/v1/organizations/{org_id}/observability/demo/faults",
        headers=headers,
        json={"service_name": "mock-payment-service", "fault_type": "unavailable", "ttl_seconds": 60},
    )
    assert fault.status_code == 200

    # Simulate traffic across the 6 demo microservices
    traffic = client.post(
        f"/api/v1/organizations/{org_id}/observability/demo/traffic",
        headers=headers,
        json={"requests": 3},
    )
    assert traffic.status_code == 200
    t_data = traffic.json()
    assert t_data["requests_executed"] == 3
    assert t_data["errors_observed"] >= 3
    assert len(t_data["trace_ids"]) == 3

    # Clear fault
    clr = client.delete(
        f"/api/v1/organizations/{org_id}/observability/demo/faults/mock-payment-service",
        headers=headers,
    )
    assert clr.status_code == 204

    # Verify traces & spans
    traces = client.get(f"/api/v1/organizations/{org_id}/observability/traces", headers=headers)
    assert traces.status_code == 200
    assert len(traces.json()) == 3
    tid = traces.json()[0]["trace_id"]

    spans = client.get(f"/api/v1/organizations/{org_id}/observability/traces/{tid}", headers=headers)
    assert spans.status_code == 200
    assert len(spans.json()) == 6

    # Verify inferred service dependency graph
    deps = client.get(f"/api/v1/organizations/{org_id}/observability/dependencies", headers=headers)
    assert deps.status_code == 200
    graph = deps.json()
    assert "api-gateway" in graph["nodes"]
    assert "mock-payment-service" in graph["nodes"]
    assert any(e["is_inferred"] is True for e in graph["edges"])

    # Collect real local infrastructure metrics via psutil
    host = client.post(
        f"/api/v1/organizations/{org_id}/observability/infrastructure/collect",
        headers=headers,
    )
    assert host.status_code == 200
    assert 0.0 <= host.json()["cpu_percent"] <= 100.0
    assert 0.0 <= host.json()["memory_percent"] <= 100.0
