"""Phase 3 tests: ML pipeline, anomaly detection, correlation, incidents, RCA, KB, and analytics."""

import json
from datetime import UTC, datetime, timedelta

from app.ml.pipeline import load_model_artifact
from app.models.observability import MetricPoint


def _setup_org(client, email="phase3@opssentinel.dev", slug="phase3-org"):
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Phase3 SRE", "password": "StrongPassword123!"},
    )
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    org = client.post(
        "/api/v1/organizations",
        headers=headers,
        json={"name": "Phase3 Reliability Org", "slug": slug},
    ).json()
    return headers, org["id"]


def test_ml_training_evaluation_and_artifact_security(client):
    headers, org_id = _setup_org(client, "ml@opssentinel.dev", "ml-org")

    res = client.post(
        f"/api/v1/organizations/{org_id}/reliability/ml/train",
        headers=headers,
        json={"metric_name": "api_latency_ms", "version": "v1", "contamination": 0.1},
    )
    assert res.status_code == 200
    models = res.json()
    names = {m["model_name"] for m in models}
    assert {"static_threshold", "moving_average", "robust_zscore", "isolation_forest", "local_outlier_factor"}.issubset(
        names
    )

    listed = client.get(f"/api/v1/organizations/{org_id}/reliability/ml/models", headers=headers)
    assert listed.status_code == 200
    assert len(listed.json()) >= 5

    # Path traversal / invalid artifact rejected
    for bad_path in ("../etc/passwd", "nonexistent_model.joblib"):
        try:
            load_model_artifact(bad_path)
            raise AssertionError(f"Expected ValueError for {bad_path}")
        except ValueError:
            pass


def test_end_to_end_anomaly_correlation_incident_rca_kb_and_analytics(client):
    headers_a, org_a = _setup_org(client, "e2e@opssentinel.dev", "e2e-org")
    headers_b, _ = _setup_org(client, "other@opssentinel.dev", "other-org")

    # Seed historical knowledge base entry
    kb = client.post(
        f"/api/v1/organizations/{org_a}/reliability/knowledge-base",
        headers=headers_a,
        json={
            "title": "Payment Service 503 Outage",
            "service_name": "mock-payment-service",
            "error_pattern": "Service mock-payment-service unavailable (503)",
            "confirmed_root_cause": "Payment worker pool exhausted",
            "resolution_procedure": "Restart mock-payment-service and verify /health",
        },
    )
    assert kb.status_code == 201

    # Search KB via TF-IDF cosine similarity
    kb_search = client.get(
        f"/api/v1/organizations/{org_a}/reliability/knowledge-base/search?q=mock-payment-service+unavailable+503",
        headers=headers_a,
    )
    assert kb_search.status_code == 200
    assert len(kb_search.json()) == 1
    assert kb_search.json()[0]["similarity_score"] > 0.1

    # Run controlled fault injection + demo traffic + anomaly detection + correlation
    client.post(
        f"/api/v1/organizations/{org_a}/observability/demo/traffic",
        headers=headers_a,
        json={"requests": 5},
    )
    client.post(
        f"/api/v1/organizations/{org_a}/observability/demo/faults",
        headers=headers_a,
        json={"service_name": "mock-payment-service", "fault_type": "unavailable", "ttl_seconds": 60},
    )
    client.post(
        f"/api/v1/organizations/{org_a}/observability/demo/traffic",
        headers=headers_a,
        json={"requests": 4},
    )
    client.delete(
        f"/api/v1/organizations/{org_a}/observability/demo/faults/mock-payment-service",
        headers=headers_a,
    )

    detect = client.post(
        f"/api/v1/organizations/{org_a}/reliability/anomalies/detect",
        headers=headers_a,
        json={"min_observations": 3, "cooldown_seconds": 120, "z_threshold": 2.0, "auto_correlate": True},
    )
    assert detect.status_code == 200
    d_data = detect.json()
    assert d_data["anomalies_detected"] >= 1
    assert d_data["incidents_affected"] >= 1

    # Cooldown prevents duplicate anomaly spam on immediate re-run
    detect2 = client.post(
        f"/api/v1/organizations/{org_a}/reliability/anomalies/detect",
        headers=headers_a,
        json={"min_observations": 3, "cooldown_seconds": 120, "z_threshold": 2.0, "auto_correlate": True},
    )
    assert detect2.status_code == 200
    assert detect2.json()["anomalies_detected"] == 0

    incident_id = d_data["incidents"][0]["id"]

    # Run Hybrid RCA
    rca = client.post(
        f"/api/v1/organizations/{org_a}/reliability/incidents/{incident_id}/rca",
        headers=headers_a,
    )
    assert rca.status_code == 200
    candidates = json.loads(rca.json()["candidates_json"])
    assert len(candidates) >= 1
    assert any(c["service_name"] == "mock-payment-service" for c in candidates)

    # Valid state transition: Detected -> Acknowledged -> Resolved
    ack = client.patch(
        f"/api/v1/organizations/{org_a}/reliability/incidents/{incident_id}",
        headers=headers_a,
        json={"status": "Acknowledged"},
    )
    assert ack.status_code == 200
    assert ack.json()["acknowledged_at"] is not None

    # Invalid transition: Acknowledged -> Detected rejected
    bad_trans = client.patch(
        f"/api/v1/organizations/{org_a}/reliability/incidents/{incident_id}",
        headers=headers_a,
        json={"status": "Detected"},
    )
    assert bad_trans.status_code == 400

    res = client.patch(
        f"/api/v1/organizations/{org_a}/reliability/incidents/{incident_id}",
        headers=headers_a,
        json={"status": "Resolved", "resolution_notes": "Cleared fault and verified health"},
    )
    assert res.status_code == 200
    assert res.json()["resolved_at"] is not None

    # Add comment & inspect timeline
    cmt = client.post(
        f"/api/v1/organizations/{org_a}/reliability/incidents/{incident_id}/comments",
        headers=headers_a,
        json={"body": "Verified recovery across downstream services."},
    )
    assert cmt.status_code == 201

    timeline = client.get(
        f"/api/v1/organizations/{org_a}/reliability/incidents/{incident_id}/timeline",
        headers=headers_a,
    )
    assert timeline.status_code == 200
    assert len(timeline.json()) >= 3

    # Analytics
    analytics = client.get(f"/api/v1/organizations/{org_a}/reliability/analytics", headers=headers_a)
    assert analytics.status_code == 200
    assert analytics.json()["total_incidents"] >= 1
    assert analytics.json()["mttr_seconds"] is not None

    # Tenant isolation: Org B cannot read Org A incidents or knowledge base
    assert client.get(f"/api/v1/organizations/{org_a}/reliability/incidents", headers=headers_b).status_code == 403
    assert client.get(f"/api/v1/organizations/{org_a}/reliability/knowledge-base", headers=headers_b).status_code == 403


def test_early_warnings_alert_rules_experiments_and_retention(client):
    headers, org_id = _setup_org(client, "exp@opssentinel.dev", "exp-org")

    # Alert rule creation
    rule = client.post(
        f"/api/v1/organizations/{org_id}/reliability/alert-rules",
        headers=headers,
        json={
            "name": "High Latency",
            "service_name": "order-service",
            "metric_name": "api_latency_ms",
            "threshold": 300.0,
        },
    )
    assert rule.status_code == 201

    # Gradual latency growth -> Early Warning
    for i in range(8):
        client.post(
            f"/api/v1/organizations/{org_id}/observability/metrics",
            headers=headers,
            json={
                "service_name": "order-service",
                "metric_name": "api_latency_ms",
                "value": 180.0 + i * 20.0,
                "unit": "ms",
            },
        )
    ew = client.get(f"/api/v1/organizations/{org_id}/reliability/early-warnings", headers=headers)
    assert ew.status_code == 200
    assert any(w["service_name"] == "order-service" for w in ew.json())

    # Controlled 4-scenario experiment suite
    exp = client.post(f"/api/v1/organizations/{org_id}/reliability/experiments/run", headers=headers)
    assert exp.status_code == 200
    assert exp.json()["scenarios_run"] == 4
    assert exp.json()["top3_accuracy"] >= 0.5

    # Retention pruning
    prune = client.post(
        f"/api/v1/organizations/{org_id}/observability/retention/prune?retention_days=30",
        headers=headers,
    )
    assert prune.status_code == 200
    assert "metrics_deleted" in prune.json()

    # Keep unused imports referenced cleanly
    assert MetricPoint is not None and datetime.now(UTC) - timedelta(days=1) < datetime.now(UTC)
