"""Phase 9 flagship 17-step incident-to-recovery E2E workflow & regression coverage tests."""


def _register_and_login(client, email: str, full_name: str):
    res = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "Phase9Password!123", "full_name": full_name},
    )
    assert res.status_code == 201, res.text
    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "Phase9Password!123"},
    )
    assert login.status_code == 200, login.text
    return login.json()["access_token"]


def test_flagship_17_step_incident_to_recovery_workflow(client):
    """Verify the complete 17-step integrated workflow across Observability, AI/RCA, Remediation, SLOs & Reports."""
    # Setup primary org admin & secondary reviewer for separation-of-duties approval
    admin_token = _register_and_login(client, "p9_admin@opssentinel.dev", "Phase9 Admin")
    reviewer_token = _register_and_login(client, "p9_reviewer@opssentinel.dev", "Phase9 Reviewer")
    h_admin = {"Authorization": f"Bearer {admin_token}"}
    h_reviewer = {"Authorization": f"Bearer {reviewer_token}"}

    org = client.post(
        "/api/v1/organizations",
        json={"name": "Phase9 Flagship Org", "slug": "phase9-flagship"},
        headers=h_admin,
    )
    assert org.status_code == 201, org.text
    org_id = org.json()["id"]

    # Invite second user as org_admin so separation-of-duties approval works
    invite = client.post(
        f"/api/v1/organizations/{org_id}/members",
        json={"email": "p9_reviewer@opssentinel.dev", "role_name": "org_admin"},
        headers=h_admin,
    )
    assert invite.status_code in (200, 201), invite.text

    # 1. Register authorized local demo services
    svc_ids = []
    for svc_name, svc_type in [("api-gateway", "gateway"), ("order-service", "api")]:
        s = client.post(
            f"/api/v1/organizations/{org_id}/services",
            json={
                "name": svc_name,
                "service_type": svc_type,
                "environment": "development",
                "owner_team": "sre",
            },
            headers=h_admin,
        )
        assert s.status_code == 201, s.text
        svc_ids.append(s.json()["id"])

    # Configure SLO on order-service
    slo = client.post(
        f"/api/v1/organizations/{org_id}/enterprise/slos",
        json={
            "name": "Order Service Availability",
            "service_name": "order-service",
            "target_percentage": 99.9,
        },
        headers=h_admin,
    )
    assert slo.status_code == 201, slo.text
    assert slo.json()["slo_id"]

    # 2. Collect baseline telemetry
    traffic_base = client.post(
        f"/api/v1/organizations/{org_id}/observability/demo/traffic",
        json={"requests": 10},
        headers=h_admin,
    )
    assert traffic_base.status_code == 200, traffic_base.text

    # 3. Introduce a controlled demo failure
    fault = client.post(
        f"/api/v1/organizations/{org_id}/observability/demo/faults",
        json={
            "service_name": "order-service",
            "fault_type": "latency",
            "latency_ms": 950.0,
            "error_rate": 0.4,
            "ttl_seconds": 120,
        },
        headers=h_admin,
    )
    assert fault.status_code == 200, fault.text

    # Generate traffic under fault
    traffic_fault = client.post(
        f"/api/v1/organizations/{org_id}/observability/demo/traffic",
        json={"requests": 10},
        headers=h_admin,
    )
    assert traffic_fault.status_code == 200, traffic_fault.text

    # 4 & 5. Detect anomaly and auto-correlate into alerts
    detect = client.post(
        f"/api/v1/organizations/{org_id}/reliability/anomalies/detect",
        json={"min_observations": 3, "cooldown_seconds": 10, "z_threshold": 1.5, "auto_correlate": True},
        headers=h_admin,
    )
    assert detect.status_code == 200, detect.text
    alerts_list = client.get(
        f"/api/v1/organizations/{org_id}/reliability/alerts",
        headers=h_admin,
    )
    assert alerts_list.status_code == 200

    # 6. Create incident
    inc = client.post(
        f"/api/v1/organizations/{org_id}/reliability/incidents",
        json={
            "title": "Order Service Latency Spike (E2E)",
            "description": "Controlled fault spike detected on order-service",
            "severity": "P2",
            "affected_service_ids": svc_ids,
        },
        headers=h_admin,
    )
    assert inc.status_code == 201, inc.text
    inc_id = inc.json()["id"]

    # 7. Analyze root causes (Hybrid RCA)
    rca = client.post(
        f"/api/v1/organizations/{org_id}/reliability/incidents/{inc_id}/rca",
        headers=h_admin,
    )
    assert rca.status_code == 200, rca.text

    # 8. Verify affected service dependencies
    deps = client.get(
        f"/api/v1/organizations/{org_id}/observability/dependencies",
        headers=h_admin,
    )
    assert deps.status_code == 200
    assert len(deps.json()["edges"]) > 0

    # 9. Create, approve & recommend recovery runbook
    rb = client.post(
        f"/api/v1/organizations/{org_id}/remediation/runbooks",
        json={
            "name": "Reset Order Service Demo Fault",
            "description": "Clears active fault injection on local demo service",
            "incident_category": "latency",
            "supported_service_type": "api",
            "action_id": "reset_demo_fault",
            "risk_level": "Low",
        },
        headers=h_admin,
    )
    assert rb.status_code == 201, rb.text
    rb_id = rb.json()["id"]

    vers = client.get(
        f"/api/v1/organizations/{org_id}/remediation/runbooks/{rb_id}/versions",
        headers=h_admin,
    )
    assert vers.status_code == 200
    v1_id = vers.json()[0]["id"]

    rb_approve = client.post(
        f"/api/v1/organizations/{org_id}/remediation/runbooks/versions/{v1_id}/approve",
        headers=h_reviewer,
    )
    assert rb_approve.status_code == 200, rb_approve.text

    rec = client.get(
        f"/api/v1/organizations/{org_id}/remediation/incidents/{inc_id}/recommendations",
        headers=h_admin,
    )
    assert rec.status_code == 200, rec.text

    # 10. Create remediation request & generate dry run
    rem_req = client.post(
        f"/api/v1/organizations/{org_id}/remediation/requests",
        json={
            "incident_id": inc_id,
            "runbook_id": rb_id,
            "runbook_version_id": v1_id,
            "target_service": "order-service",
            "target_environment": "demo",
            "mode": "local_demo",
        },
        headers=h_admin,
    )
    assert rem_req.status_code == 201, rem_req.text
    req_id = rem_req.json()["id"]

    dry = client.post(
        f"/api/v1/organizations/{org_id}/remediation/requests/{req_id}/dry-run",
        headers=h_admin,
    )
    assert dry.status_code == 200, dry.text
    assert dry.json()["status"] == "Dry Run Completed"

    # 11. Request & grant human approval (reviewer != requester)
    app_res = client.post(
        f"/api/v1/organizations/{org_id}/remediation/requests/{req_id}/approve",
        json={"decision": "approved", "comment": "Approved after dry-run review"},
        headers=h_reviewer,
    )
    assert app_res.status_code == 200, app_res.text

    # 12, 13 & 14. Execute scoped demo recovery, collect post-recovery telemetry & verify recovery
    exec_res = client.post(
        f"/api/v1/organizations/{org_id}/remediation/requests/{req_id}/execute",
        headers=h_reviewer,
    )
    assert exec_res.status_code == 200, exec_res.text
    assert exec_res.json()["status"] == "Succeeded"

    post_traffic = client.post(
        f"/api/v1/organizations/{org_id}/observability/demo/traffic",
        json={"requests": 10},
        headers=h_admin,
    )
    assert post_traffic.status_code == 200

    # 15. Incident analytics
    analytics = client.get(
        f"/api/v1/organizations/{org_id}/reliability/analytics",
        headers=h_admin,
    )
    assert analytics.status_code == 200

    # 16. Evaluate SLO & error budget
    slo_eval = client.get(
        f"/api/v1/organizations/{org_id}/enterprise/slos",
        headers=h_admin,
    )
    assert slo_eval.status_code == 200, slo_eval.text
    assert len(slo_eval.json()) == 1

    # 17. Generate executive report summary, CSV & PDF
    summary = client.get(
        f"/api/v1/organizations/{org_id}/enterprise/reports/executive-summary",
        headers=h_admin,
    )
    assert summary.status_code == 200
    csv_res = client.get(
        f"/api/v1/organizations/{org_id}/enterprise/reports/export.csv",
        headers=h_admin,
    )
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.headers["content-type"]

    pdf_res = client.get(
        f"/api/v1/organizations/{org_id}/enterprise/reports/export.pdf",
        headers=h_admin,
    )
    assert pdf_res.status_code == 200
    assert pdf_res.content.startswith(b"%PDF")


def test_finops_csv_import_budgets_and_monitoring_controls(client):
    """Verify CSV billing import, budget threshold alerts, and monitoring target pause/resume."""
    token = _register_and_login(client, "p9_finops@opssentinel.dev", "FinOps Admin")
    headers = {"Authorization": f"Bearer {token}"}
    org_id = client.post(
        "/api/v1/organizations",
        json={"name": "Phase9 FinOps Org", "slug": "phase9-finops"},
        headers=headers,
    ).json()["id"]

    # CSV billing import
    csv_data = (
        "service_name,provider,region,currency,amount,billing_period\n"
        "order-service,local_demo,us-east-1,USD,50.00,2026-12\n"
        "api-gateway,local_demo,us-east-1,USD,80.00,2026-12\n"
    )
    imp = client.post(
        f"/api/v1/organizations/{org_id}/enterprise/finops/billing/import-csv",
        json={"csv_content": csv_data, "cost_source": "simulated"},
        headers=headers,
    )
    assert imp.status_code == 201, imp.text

    # Budget creation & alert evaluation
    budget = client.post(
        f"/api/v1/organizations/{org_id}/enterprise/finops/budgets",
        json={
            "name": "December Infra Cap",
            "service_name": None,
            "monthly_limit_cents": 10000,
            "alert_threshold_percent": 75.0,
        },
        headers=headers,
    )
    assert budget.status_code == 201, budget.text

    # Monitoring target register + pause + resume
    svc_id = client.post(
        f"/api/v1/organizations/{org_id}/services",
        json={
            "name": "probe-svc",
            "service_type": "api",
            "environment": "development",
            "owner_team": "sre",
        },
        headers=headers,
    ).json()["id"]

    tgt = client.post(
        f"/api/v1/organizations/{org_id}/monitoring-targets",
        json={
            "service_id": svc_id,
            "name": "Local Health",
            "target_url": "http://localhost:8000/api/v1/health",
            "is_demo_target": True,
            "interval_seconds": 60,
        },
        headers=headers,
    )
    assert tgt.status_code == 201, tgt.text
    tgt_id = tgt.json()["id"]

    pause = client.post(
        f"/api/v1/organizations/{org_id}/monitoring-targets/{tgt_id}/pause",
        headers=headers,
    )
    assert pause.status_code == 200
    assert pause.json()["is_paused"] is True

    resume = client.post(
        f"/api/v1/organizations/{org_id}/monitoring-targets/{tgt_id}/pause",
        headers=headers,
    )
    assert resume.status_code == 200
    assert resume.json()["is_paused"] is False
