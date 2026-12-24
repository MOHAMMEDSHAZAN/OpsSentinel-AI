"""XXE-safe JUnit XML ingestion, flaky test detection, and regression analysis."""

from __future__ import annotations

from defusedxml import ElementTree as DefusedET
from defusedxml.common import DefusedXmlException
from sqlalchemy.orm import Session

from app.core.redaction import redact_sensitive_text
from app.models.devsecops import TestCaseResult, TestRun

MAX_JUNIT_XML_BYTES = 2_097_152  # 2 MiB


def ingest_junit_xml(
    db: Session,
    *,
    organization_id: str,
    xml_payload: str,
    suite_name: str = "junit-suite",
    commit_sha: str | None = None,
    environment: str = "ci",
) -> TestRun:
    """Safely parse JUnit XML (rejecting XXE, oversized payloads, malformed XML) and redact errors."""
    raw_bytes = xml_payload.encode("utf-8")
    if len(raw_bytes) > MAX_JUNIT_XML_BYTES:
        raise ValueError("JUnit XML payload exceeds 2 MiB limit.")

    try:
        root = DefusedET.fromstring(raw_bytes)
    except (DefusedXmlException, DefusedET.ParseError) as exc:
        raise ValueError(f"Unsafe or malformed JUnit XML: {exc}") from exc

    cases: list[dict] = []
    for tc in root.iter("testcase"):
        cls = tc.attrib.get("classname", "")
        name = tc.attrib.get("name", "unknown")
        ident = f"{cls}::{name}" if cls else name
        dur = float(tc.attrib.get("time", "0") or 0.0)

        failure_el = tc.find("failure")
        if failure_el is None:
            failure_el = tc.find("error")
        skipped_el = tc.find("skipped")
        if failure_el is not None:
            status = "failed"
            msg = redact_sensitive_text((failure_el.attrib.get("message") or failure_el.text or "Test failed")[:1000])
        elif skipped_el is not None:
            status = "skipped"
            msg = None
        else:
            status = "passed"
            msg = None
        cases.append(
            {"test_identifier": ident[:255], "status": status, "duration_seconds": dur, "failure_message": msg}
        )

    if not cases:
        raise ValueError("No <testcase> elements found in JUnit XML.")

    run = TestRun(
        organization_id=organization_id,
        suite_name=suite_name.strip(),
        commit_sha=commit_sha,
        environment=environment,
        total_tests=len(cases),
        passed_tests=sum(1 for c in cases if c["status"] == "passed"),
        failed_tests=sum(1 for c in cases if c["status"] == "failed"),
        skipped_tests=sum(1 for c in cases if c["status"] == "skipped"),
        duration_seconds=round(sum(c["duration_seconds"] for c in cases), 4),
    )
    db.add(run)
    db.flush()

    for c in cases:
        db.add(
            TestCaseResult(
                organization_id=organization_id,
                test_run_id=run.id,
                test_identifier=c["test_identifier"],
                status=c["status"],
                duration_seconds=c["duration_seconds"],
                failure_message=c["failure_message"],
            )
        )

    db.commit()
    db.refresh(run)
    return run


def analyze_flaky_tests(
    db: Session,
    *,
    organization_id: str,
    min_samples: int = 3,
) -> list[dict]:
    """Identify tests alternating between passed and failed (never classifies 100% failing tests as flaky)."""
    rows = (
        db.query(TestCaseResult)
        .filter(TestCaseResult.organization_id == organization_id)
        .order_by(TestCaseResult.created_at.asc())
        .all()
    )
    grouped: dict[str, list[TestCaseResult]] = {}
    for r in rows:
        if r.status in {"passed", "failed"}:
            grouped.setdefault(r.test_identifier, []).append(r)

    flaky_reports: list[dict] = []
    for ident, history in grouped.items():
        if len(history) < min_samples:
            continue
        statuses = [h.status for h in history]
        passes = statuses.count("passed")
        fails = statuses.count("failed")
        if passes == 0 or fails == 0:
            # Consistently passing or consistently failing -> NOT flaky
            continue

        transitions = sum(1 for i in range(1, len(statuses)) if statuses[i] != statuses[i - 1])
        flakiness_rate = round(transitions / (len(statuses) - 1), 4)
        reliability_score = round((passes / len(statuses)) * (1.0 - flakiness_rate * 0.5), 4)

        flaky_reports.append(
            {
                "test_identifier": ident,
                "executions": len(statuses),
                "passes": passes,
                "failures": fails,
                "transitions": transitions,
                "flakiness_score": flakiness_rate,
                "reliability_score": reliability_score,
                "recommendation": (
                    "Investigate race conditions, shared state, or timing sensitivity; "
                    "do not auto-ignore."
                ),
            }
        )

    flaky_reports.sort(key=lambda x: x["flakiness_score"], reverse=True)
    return flaky_reports


def analyze_test_regressions(db: Session, *, organization_id: str) -> dict:
    """Identify newly introduced regressions (passed previously, failed in latest run) and slow tests."""
    runs = (
        db.query(TestRun)
        .filter(TestRun.organization_id == organization_id)
        .order_by(TestRun.created_at.desc())
        .limit(10)
        .all()
    )
    if len(runs) < 2:
        return {"new_regressions": [], "slow_tests": []}

    latest_run = runs[0]
    latest_cases = db.query(TestCaseResult).filter(TestCaseResult.test_run_id == latest_run.id).all()
    prev_cases = (
        db.query(TestCaseResult)
        .filter(
            TestCaseResult.organization_id == organization_id,
            TestCaseResult.test_run_id != latest_run.id,
        )
        .all()
    )
    prev_passed = {c.test_identifier for c in prev_cases if c.status == "passed"}

    new_regressions = [
        {
            "test_identifier": c.test_identifier,
            "commit_sha": latest_run.commit_sha,
            "failure_message": c.failure_message,
        }
        for c in latest_cases
        if c.status == "failed" and c.test_identifier in prev_passed
    ]
    slow_tests = [
        {"test_identifier": c.test_identifier, "duration_seconds": c.duration_seconds}
        for c in sorted(latest_cases, key=lambda x: x.duration_seconds, reverse=True)[:5]
        if c.duration_seconds >= 1.0
    ]
    return {"new_regressions": new_regressions, "slow_tests": slow_tests}
