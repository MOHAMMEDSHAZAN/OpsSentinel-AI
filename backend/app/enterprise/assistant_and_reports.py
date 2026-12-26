"""Grounded AI Operations Assistant (prompt-injection-safe) & Enterprise CSV/PDF Reporting."""

from __future__ import annotations

import csv
import io
import json
import re
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.core.redaction import redact_sensitive_text
from app.enterprise.finops import generate_cost_optimization_recommendations
from app.enterprise.slo import evaluate_slo
from app.models.deployment import Deployment
from app.models.devsecops import SecurityFinding
from app.models.enterprise import (
    AssistantConversation,
    AssistantMessage,
    BillingRecord,
    ServiceLevelObjective,
)
from app.models.observability import LogEntry
from app.models.reliability import Incident, RootCauseReport
from app.models.remediation import RecoveryRunbook

_INJECTION_PATTERNS = [
    re.compile(r"(?i)ignore\s+(all\s+)?previous\s+instructions"),
    re.compile(r"(?i)system\s+prompt"),
    re.compile(r"(?i)execute\s+shell|rm\s+-rf|bypass\s+approval"),
]


def sanitize_untrusted_text(text: str) -> str:
    """Strip prompt-injection attempts and redact credentials from untrusted telemetry."""
    cleaned = redact_sensitive_text(text)
    for pat in _INJECTION_PATTERNS:
        cleaned = pat.sub("[UNTRUSTED_INSTRUCTION_STRIPPED]", cleaned)
    return cleaned


def answer_grounded_question(
    db: Session,
    *,
    organization_id: str,
    user_id: str,
    question: str,
    conversation_id: str | None = None,
) -> tuple[AssistantConversation, AssistantMessage]:
    """Answer an operations question grounded strictly in tenant-scoped database records."""
    if conversation_id:
        conv = (
            db.query(AssistantConversation)
            .filter(
                AssistantConversation.id == conversation_id,
                AssistantConversation.organization_id == organization_id,
            )
            .first()
        )
        if not conv:
            raise ValueError("Conversation not found in organization.")
    else:
        conv = AssistantConversation(
            organization_id=organization_id,
            user_id=user_id,
            title=question[:120],
        )
        db.add(conv)
        db.flush()

    db.add(
        AssistantMessage(
            organization_id=organization_id,
            conversation_id=conv.id,
            role="user",
            content=question,
            evidence_json="[]",
            provider="deterministic",
        )
    )

    q_lower = question.lower()
    evidence: list[dict] = []
    sections: list[str] = []

    incidents = (
        db.query(Incident)
        .filter(Incident.organization_id == organization_id)
        .order_by(Incident.detected_at.desc())
        .limit(5)
        .all()
    )
    if incidents and any(
        k in q_lower for k in ("incident", "fail", "outage", "unhealthy", "cause", "summarize", "why")
    ):
        lines = [f"- [{i.severity}] {i.title} (status={i.status}, id={i.id})" for i in incidents]
        sections.append("Active/Recent Incidents:\n" + "\n".join(lines))
        evidence.extend({"type": "incident", "id": i.id} for i in incidents)

        rca = (
            db.query(RootCauseReport)
            .filter(RootCauseReport.organization_id == organization_id, RootCauseReport.incident_id == incidents[0].id)
            .order_by(RootCauseReport.generated_at.desc())
            .first()
        )
        if rca:
            sections.append(f"Latest RCA ({rca.id}): {rca.most_likely_root_cause} [{rca.confidence_label}]")
            evidence.append({"type": "root_cause_report", "id": rca.id})

    if any(k in q_lower for k in ("security", "vuln", "secret", "finding")):
        findings = (
            db.query(SecurityFinding)
            .filter(SecurityFinding.organization_id == organization_id, SecurityFinding.status != "Resolved")
            .order_by(SecurityFinding.priority_score.desc())
            .limit(5)
            .all()
        )
        if findings:
            sections.append(
                "Open Security Findings:\n" + "\n".join(f"- [{f.severity}] {f.title} (id={f.id})" for f in findings)
            )
            evidence.extend({"type": "security_finding", "id": f.id} for f in findings)

    if any(k in q_lower for k in ("cost", "cloud", "underutilized", "finops", "spend")):
        recs = generate_cost_optimization_recommendations(db, organization_id)
        if recs:
            sections.append(
                "Underutilized Cloud Resources:\n"
                + "\n".join(
                    f"- {r['resource_name']} ({r['service_name']}): "
                    f"est. savings ${r['estimated_monthly_savings_cents'] / 100:.2f}/mo"
                    for r in recs
                )
            )
            evidence.extend({"type": "cloud_resource", "id": r["resource_id"]} for r in recs)

    if any(k in q_lower for k in ("slo", "budget", "availability", "error budget")):
        slos = db.query(ServiceLevelObjective).filter(ServiceLevelObjective.organization_id == organization_id).all()
        if slos:
            evals = [evaluate_slo(db, s) for s in slos]
            sections.append(
                "SLO Status:\n"
                + "\n".join(
                    f"- {e['name']} ({e['service_name']}): {e['status']} (SLI={e['current_sli_percentage']}%)"
                    for e in evals
                )
            )
            evidence.extend({"type": "slo", "id": s.id} for s in slos)

    if any(k in q_lower for k in ("deploy", "release", "rollback")):
        deps = (
            db.query(Deployment)
            .filter(Deployment.organization_id == organization_id)
            .order_by(Deployment.created_at.desc())
            .limit(3)
            .all()
        )
        if deps:
            sections.append(
                "Recent Deployments:\n"
                + "\n".join(f"- {d.service_name} {d.release_version} ({d.status}, id={d.id})" for d in deps)
            )
            evidence.extend({"type": "deployment", "id": d.id} for d in deps)
        from app.models.integration import DeploymentAnomalyCorrelation

        corrs = (
            db.query(DeploymentAnomalyCorrelation)
            .filter(DeploymentAnomalyCorrelation.organization_id == organization_id)
            .order_by(DeploymentAnomalyCorrelation.created_at.desc())
            .limit(3)
            .all()
        )
        if corrs:
            sections.append(
                "Deployment Temporal Correlations (not proven causation):\n"
                + "\n".join(f"- {c.evidence_summary} (score={c.correlation_score})" for c in corrs)
            )
            evidence.extend({"type": "deployment_correlation", "id": c.id} for c in corrs)

    if any(k in q_lower for k in ("database", "postgres", "db", "connection", "integration", "prometheus", "otel")):
        from app.models.integration import IntegrationConfig

        ints = (
            db.query(IntegrationConfig)
            .filter(IntegrationConfig.organization_id == organization_id)
            .all()
        )
        if ints:
            sections.append(
                "Configured Integrations:\n"
                + "\n".join(
                    f"- {i.display_name} ({i.provider}): status={i.status}, last_error={i.last_error or 'none'}"
                    for i in ints
                )
            )
            evidence.extend({"type": "integration", "id": i.id} for i in ints)

    if any(k in q_lower for k in ("runbook", "recover")):
        rbs = db.query(RecoveryRunbook).filter(RecoveryRunbook.organization_id == organization_id).limit(5).all()
        if rbs:
            sections.append(
                "Approved/Available Runbooks (read-only reference):\n"
                + "\n".join(f"- {r.name} (action={r.action_id}, id={r.id})" for r in rbs)
            )
            evidence.extend({"type": "runbook", "id": r.id} for r in rbs)

    # Sanitize any recent log snippet so injected instructions in logs cannot override assistant policy
    recent_logs = (
        db.query(LogEntry)
        .filter(LogEntry.organization_id == organization_id, LogEntry.level.in_(["ERROR", "CRITICAL"]))
        .order_by(LogEntry.created_at.desc())
        .limit(2)
        .all()
    )
    if recent_logs and "log" in q_lower:
        sections.append(
            "Recent Error Logs (untrusted data sanitized):\n"
            + "\n".join(
                f"- {log_row.service_name}: {sanitize_untrusted_text(log_row.message[:140])}"
                for log_row in recent_logs
            )
        )
        evidence.extend({"type": "log", "id": log_row.id} for log_row in recent_logs)

    if not sections:
        sections.append(
            "No matching records found in this organization for your query. "
            "Try asking about active incidents, security findings, cloud costs, "
            "SLO error budgets, deployments, or runbooks."
        )

    reply_text = "\n\n".join(sections)
    reply_msg = AssistantMessage(
        organization_id=organization_id,
        conversation_id=conv.id,
        role="assistant",
        content=reply_text,
        evidence_json=json.dumps(evidence),
        provider="deterministic",
    )
    db.add(reply_msg)
    db.commit()
    db.refresh(conv)
    db.refresh(reply_msg)
    return conv, reply_msg


def build_executive_summary(db: Session, organization_id: str) -> dict:
    """Aggregate real cross-phase executive metrics for an organization."""
    open_incidents = (
        db.query(Incident)
        .filter(Incident.organization_id == organization_id, Incident.status.notin_(["Resolved", "Closed"]))
        .count()
    )
    open_crit_findings = (
        db.query(SecurityFinding)
        .filter(
            SecurityFinding.organization_id == organization_id,
            SecurityFinding.severity == "Critical",
            SecurityFinding.status.notin_(["Resolved", "False Positive"]),
        )
        .count()
    )
    deployments = db.query(Deployment).filter(Deployment.organization_id == organization_id).all()
    billing = db.query(BillingRecord).filter(BillingRecord.organization_id == organization_id).all()
    slos = db.query(ServiceLevelObjective).filter(ServiceLevelObjective.organization_id == organization_id).all()
    slo_evals = [evaluate_slo(db, s) for s in slos]

    return {
        "generated_at": datetime.now(UTC).isoformat(),
        "open_incidents": open_incidents,
        "open_critical_security_findings": open_crit_findings,
        "total_deployments": len(deployments),
        "total_recorded_cost_cents": sum(b.amount_cents for b in billing),
        "slo_count": len(slos),
        "slo_compliant_count": sum(1 for e in slo_evals if e["is_compliant"] is True),
    }


def export_summary_csv(summary: dict) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["metric", "value"])
    for k, v in summary.items():
        writer.writerow([k, v])
    return buf.getvalue()


def export_summary_pdf_bytes(title: str, summary: dict) -> bytes:
    """Generate a valid minimal single-page PDF report without external binary dependencies."""
    lines = [title, f"Generated: {summary.get('generated_at', '')}", ""]
    for k, v in summary.items():
        if k != "generated_at":
            lines.append(f"{k}: {v}")

    text_ops = ["BT", "/F1 11 Tf", "50 750 Td", "16 TL"]
    for line in lines:
        safe = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        text_ops.append(f"({safe}) Tj T*")
    text_ops.append("ET")
    stream = "\n".join(text_ops).encode("latin-1", errors="replace")

    objs = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        (
            b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >> endobj\n"
        ),
        b"4 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
        f"5 0 obj << /Length {len(stream)} >>\nstream\n".encode("ascii") + stream + b"\nendstream\nendobj\n",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for obj in objs:
        offsets.append(len(out))
        out.extend(obj)
    xref_pos = len(out)
    out.extend(f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode("ascii"))
    for off in offsets:
        out.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    out.extend(f"trailer << /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii"))
    return bytes(out)
