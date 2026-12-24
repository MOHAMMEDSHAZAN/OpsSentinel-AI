"""Phase 5 tests: DevSecOps scanners, secret redaction, SBOM, security gates, JUnit XML, and flaky tests."""

import json


def _register(client, email: str, name: str = "Sec Eng") -> dict:
    res = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": name, "password": "StrongPassword123!"},
    )
    assert res.status_code == 201
    return res.json()


def test_scanners_secret_redaction_dedup_sbom_exceptions_and_gates(client):
    alice = _register(client, "secalice@opssentinel.dev", "Alice Sec")
    bob = _register(client, "secbob@opssentinel.dev", "Bob Outsider")
    headers_a = {"Authorization": f"Bearer {alice['access_token']}"}
    headers_b = {"Authorization": f"Bearer {bob['access_token']}"}

    org = client.post("/api/v1/organizations", headers=headers_a, json={"name": "Sec Org", "slug": "sec-org"}).json()
    org_id = org["id"]

    # 1. Scanner availability check
    scanners = client.get(f"/api/v1/organizations/{org_id}/devsecops/scanners", headers=headers_a)
    assert scanners.status_code == 200
    by_name = {s["name"]: s["status"] for s in scanners.json()}
    assert by_name["builtin-secret-scanner"] == "available"
    assert by_name["pip-audit"] == "available"

    # 2. Path traversal rejected
    bad_path = client.post(
        f"/api/v1/organizations/{org_id}/devsecops/scans",
        headers=headers_a,
        json={"scan_type": "secret", "target_path": "../etc/passwd"},
    )
    assert bad_path.status_code == 400

    # 3. Synthetic secret scan + redaction + deduplication
    synthetic_secret = "AWS_ACCESS_KEY_ID=AKIAIOSFODNN7EXAMPLE\nTOKEN=ghp_1234567890abcdef1234567890abcdef1234"
    s1 = client.post(
        f"/api/v1/organizations/{org_id}/devsecops/scans",
        headers=headers_a,
        json={"scan_type": "secret", "inline_content": synthetic_secret},
    )
    assert s1.status_code == 201
    assert s1.json()["findings_count"] == 2

    # Repeat scan -> findings deduplicated (occurrence_count == 2)
    s2 = client.post(
        f"/api/v1/organizations/{org_id}/devsecops/scans",
        headers=headers_a,
        json={"scan_type": "secret", "inline_content": synthetic_secret},
    )
    assert s2.status_code == 201

    findings = client.get(f"/api/v1/organizations/{org_id}/devsecops/findings", headers=headers_a).json()
    assert len(findings) == 2
    for f in findings:
        assert "AKIAIOSFODNN7EXAMPLE" not in f["description"]
        assert "ghp_1234567890abcdef" not in f["description"]
        assert "[REDACTED]" in f["description"]
        assert f["occurrence_count"] == 2

    # 4. SAST inline scan
    sast = client.post(
        f"/api/v1/organizations/{org_id}/devsecops/scans",
        headers=headers_a,
        json={"scan_type": "sast", "inline_content": "result = eval(user_input)"},
    )
    assert sast.status_code == 201
    assert sast.json()["findings_count"] >= 1

    # 5. Container scan reports unavailable honestly when Trivy/Docker missing
    container = client.post(
        f"/api/v1/organizations/{org_id}/devsecops/scans",
        headers=headers_a,
        json={"scan_type": "container", "image_ref": "opssentinel:latest"},
    )
    assert container.status_code == 201
    assert container.json()["status"] == "unavailable"

    # 6. SBOM generation (CycloneDX & SPDX)
    sbom_cdx = client.post(
        f"/api/v1/organizations/{org_id}/devsecops/sbom",
        headers=headers_a,
        json={"manifest_path": "backend/requirements.txt", "sbom_format": "CycloneDX"},
    )
    assert sbom_cdx.status_code == 201
    assert sbom_cdx.json()["component_count"] >= 10

    sbom_spdx = client.post(
        f"/api/v1/organizations/{org_id}/devsecops/sbom",
        headers=headers_a,
        json={"manifest_path": "frontend/package.json", "sbom_format": "SPDX"},
    )
    assert sbom_spdx.status_code == 201

    # 7. Deployment Security Gate: Blocked on unresolved Critical finding
    dep = client.post(
        f"/api/v1/organizations/{org_id}/delivery/deployments",
        headers=headers_a,
        json={"service_name": "api-gateway", "commit_sha": "sec12345", "release_version": "v1.0.1"},
    ).json()

    gate_blocked = client.post(
        f"/api/v1/organizations/{org_id}/devsecops/deployments/{dep['id']}/security-gate",
        headers=headers_a,
    )
    assert gate_blocked.status_code == 200
    assert gate_blocked.json()["decision"] == "Blocked"

    # Grant active exceptions for all Critical/High findings -> Gate Passes
    all_findings = client.get(f"/api/v1/organizations/{org_id}/devsecops/findings", headers=headers_a).json()
    for f in all_findings:
        ex = client.post(
            f"/api/v1/organizations/{org_id}/devsecops/exceptions",
            headers=headers_a,
            json={"finding_id": f["id"], "reason": "Synthetic test fixture", "expires_days": 7},
        )
        assert ex.status_code == 201

    gate_passed = client.post(
        f"/api/v1/organizations/{org_id}/devsecops/deployments/{dep['id']}/security-gate",
        headers=headers_a,
    )
    assert gate_passed.status_code == 200
    assert gate_passed.json()["decision"] == "Passed"

    # 8. Cross-tenant isolation
    assert client.get(f"/api/v1/organizations/{org_id}/devsecops/findings", headers=headers_b).status_code == 403
    assert client.get(f"/api/v1/organizations/{org_id}/devsecops/sbom", headers=headers_b).status_code == 403


def test_junit_xxe_protection_flaky_detection_and_regressions(client):
    alice = _register(client, "qaalice@opssentinel.dev", "Alice QA")
    headers = {"Authorization": f"Bearer {alice['access_token']}"}
    org = client.post("/api/v1/organizations", headers=headers, json={"name": "QA Org", "slug": "qa-org"}).json()
    org_id = org["id"]

    # XXE attack payload rejected
    xxe = (
        '<?xml version="1.0"?><!DOCTYPE foo [<!ENTITY xxe SYSTEM "file:///etc/passwd">]>'
        '<testsuite><testcase name="t1"/></testsuite>'
    )
    bad_xxe = client.post(
        f"/api/v1/organizations/{org_id}/devsecops/tests/junit",
        headers=headers,
        json={"suite_name": "xxe", "xml_payload": xxe},
    )
    assert bad_xxe.status_code == 400

    # Malformed XML rejected
    bad_xml = client.post(
        f"/api/v1/organizations/{org_id}/devsecops/tests/junit",
        headers=headers,
        json={"suite_name": "bad", "xml_payload": "<testsuite><broken"},
    )
    assert bad_xml.status_code == 400

    # Ingest 4 runs:
    # - test_flaky alternates pass/fail/pass/fail -> MUST be detected as flaky
    # - test_always_fails fails 4/4 -> MUST NOT be classified as flaky
    # - test_regressed passes in runs 1-3, fails in run 4 -> MUST appear in new_regressions
    runs = [
        ("sha1", "pass", "fail", "pass"),
        ("sha2", "fail", "fail", "pass"),
        ("sha3", "pass", "fail", "pass"),
        ("sha4", "fail", "fail", "fail"),
    ]
    for sha, flaky_st, const_st, reg_st in runs:

        def _tag(name: str, st: str) -> str:
            if st == "fail":
                return (
                    f'<testcase classname="suite" name="{name}" time="0.2">'
                    '<failure message="Error password=SecretPass123">fail</failure></testcase>'
                )
            return f'<testcase classname="suite" name="{name}" time="0.1"/>'

        xml = (
            f"<testsuite>{_tag('test_flaky', flaky_st)}"
            f"{_tag('test_always_fails', const_st)}"
            f"{_tag('test_regressed', reg_st)}</testsuite>"
        )
        res = client.post(
            f"/api/v1/organizations/{org_id}/devsecops/tests/junit",
            headers=headers,
            json={"suite_name": "unit", "commit_sha": sha, "xml_payload": xml},
        )
        assert res.status_code == 201

    flaky = client.get(f"/api/v1/organizations/{org_id}/devsecops/tests/flaky?min_samples=3", headers=headers).json()
    flaky_names = {f["test_identifier"] for f in flaky}
    assert "suite::test_flaky" in flaky_names
    assert "suite::test_always_fails" not in flaky_names

    reg = client.get(f"/api/v1/organizations/{org_id}/devsecops/tests/regressions", headers=headers).json()
    reg_names = {r["test_identifier"] for r in reg["new_regressions"]}
    assert "suite::test_regressed" in reg_names
    assert "SecretPass123" not in json.dumps(reg)
