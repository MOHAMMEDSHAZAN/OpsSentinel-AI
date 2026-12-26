"""Flagship Hybrid Root Cause Analysis (RCA) & Historical Knowledge Base Engine."""

from __future__ import annotations

import json
from collections import deque
from datetime import UTC, timedelta

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sqlalchemy.orm import Session

from app.models.deployment import Deployment
from app.models.observability import LogEntry, ServiceDependency, TraceSpan
from app.models.reliability import (
    AnomalyRecord,
    Incident,
    IncidentKnowledgeEntry,
    RootCauseReport,
)


def _bfs_downstream(adj: dict[str, set[str]], start_nodes: list[str]) -> list[str]:
    """Cycle-safe BFS to estimate downstream blast radius."""
    visited = set(start_nodes)
    queue = deque(start_nodes)
    while queue:
        curr = queue.popleft()
        for nxt in adj.get(curr, set()):
            if nxt not in visited:
                visited.add(nxt)
                queue.append(nxt)
    return sorted(visited)


def _dfs_upstream(rev_adj: dict[str, set[str]], start: str) -> list[str]:
    """Cycle-safe DFS to find upstream callers of a failing service."""
    visited: set[str] = set()
    stack = [start]
    while stack:
        curr = stack.pop()
        if curr in visited:
            continue
        visited.add(curr)
        for parent in rev_adj.get(curr, set()):
            if parent not in visited:
                stack.append(parent)
    visited.discard(start)
    return sorted(visited)


def _classify_error_pattern(logs: list[LogEntry], spans: list[TraceSpan]) -> str:
    combined = " ".join(log_row.message.lower() for log_row in logs)
    if "database" in combined or "timeout" in combined or "postgres" in combined:
        return "db_connectivity"
    if any(s.status_code == 503 for s in spans) or "unavailable" in combined or "503" in combined:
        return "service_unavailable_503"
    if "high latency" in combined or any(s.duration_ms >= 400.0 for s in spans):
        return "high_latency_degradation"
    if any(s.status_code >= 500 for s in spans):
        return "http_500_internal_error"
    return "resource_or_metric_anomaly"


def search_similar_incidents(
    db: Session,
    organization_id: str,
    query_text: str,
    top_k: int = 3,
) -> list[dict]:
    """Retrieve similar historical incidents via TF-IDF + cosine similarity."""
    entries = db.query(IncidentKnowledgeEntry).filter(IncidentKnowledgeEntry.organization_id == organization_id).all()
    if not entries or not query_text.strip():
        return []

    corpus = [f"{e.service_name} {e.title} {e.error_pattern} {e.confirmed_root_cause}" for e in entries]
    vectorizer = TfidfVectorizer(stop_words="english")
    matrix = vectorizer.fit_transform([query_text] + corpus)
    sims = cosine_similarity(matrix[0:1], matrix[1:]).flatten()

    ranked = sorted(
        zip(entries, sims, strict=True),
        key=lambda item: float(item[1]),
        reverse=True,
    )
    return [
        {
            "id": entry.id,
            "source_incident_id": entry.source_incident_id,
            "title": entry.title,
            "service_name": entry.service_name,
            "confirmed_root_cause": entry.confirmed_root_cause,
            "resolution_procedure": entry.resolution_procedure,
            "similarity_score": round(float(score), 4),
        }
        for entry, score in ranked[:top_k]
        if float(score) > 0.05
    ]


def generate_root_cause_report(
    db: Session,
    organization_id: str,
    incident: Incident,
) -> RootCauseReport:
    """Run hybrid RCA combining graph traversal, temporal correlation, logs, traces, and anomalies."""
    affected_services = json.loads(incident.affected_services_json or "[]")
    window_start = (incident.fault_onset_at or incident.detected_at) - timedelta(minutes=15)
    if window_start.tzinfo is None:
        window_start = window_start.replace(tzinfo=UTC)

    # 1. Dependency graph construction (directed: source -> target)
    edges = db.query(ServiceDependency).filter(ServiceDependency.organization_id == organization_id).all()
    adj: dict[str, set[str]] = {}
    rev_adj: dict[str, set[str]] = {}
    for e in edges:
        adj.setdefault(e.source_service, set()).add(e.target_service)
        rev_adj.setdefault(e.target_service, set()).add(e.source_service)

    # 2. Gather recent telemetry evidence
    anomalies = (
        db.query(AnomalyRecord)
        .filter(AnomalyRecord.organization_id == organization_id, AnomalyRecord.detected_at >= window_start)
        .order_by(AnomalyRecord.detected_at.asc())
        .all()
    )
    logs = (
        db.query(LogEntry)
        .filter(
            LogEntry.organization_id == organization_id,
            LogEntry.level.in_(["WARNING", "ERROR", "CRITICAL"]),
            LogEntry.created_at >= window_start,
        )
        .order_by(LogEntry.created_at.asc())
        .all()
    )
    spans = (
        db.query(TraceSpan)
        .filter(TraceSpan.organization_id == organization_id, TraceSpan.started_at >= window_start)
        .order_by(TraceSpan.started_at.asc())
        .all()
    )
    recent_deployments = (
        db.query(Deployment)
        .filter(
            Deployment.organization_id == organization_id,
            Deployment.deployed_at >= window_start - timedelta(minutes=45),
        )
        .all()
    )

    candidate_services = (
        set(affected_services) | {a.service_name for a in anomalies} | {s.service_name for s in spans if s.is_error}
    )

    candidates: list[dict] = []
    for svc in sorted(candidate_services):
        svc_anomalies = [a for a in anomalies if a.service_name == svc]
        svc_logs = [log_row for log_row in logs if log_row.service_name == svc]
        svc_err_spans = [s for s in spans if s.service_name == svc and s.is_error]
        svc_slow_spans = [s for s in spans if s.service_name == svc and s.duration_ms >= 300.0]

        # Downstream dependencies of svc that are ALSO failing
        downstream_failing = [dep for dep in adj.get(svc, set()) if dep in candidate_services]
        # Upstream callers that depend on svc
        upstream_callers = _dfs_upstream(rev_adj, svc)

        # Weighted evidence score:
        # - Direct error spans / 503s / DB failures score high
        # - If svc has a failing downstream dependency, penalize svc slightly so the leaf failing dependency ranks #1!
        score = 0.0
        supporting: list[str] = []
        contradictory: list[str] = []

        if svc_err_spans:
            score += 3.5 + min(2.0, len(svc_err_spans) * 0.4)
            supporting.append(f"{len(svc_err_spans)} failing trace span(s) (HTTP {svc_err_spans[0].status_code})")
        if svc_slow_spans:
            score += 1.5
            supporting.append(f"{len(svc_slow_spans)} high-latency span(s) (>=300ms)")
        if svc_logs:
            score += 2.0 + min(1.5, len(svc_logs) * 0.25)
            supporting.append(f"{len(svc_logs)} error/warning log(s): '{svc_logs[0].message[:100]}'")
        if svc_anomalies:
            max_z = max(a.anomaly_score for a in svc_anomalies)
            score += min(3.0, max_z * 0.6)
            supporting.append(f"Anomaly score {max_z} on {svc_anomalies[0].metric_name}")
        if not downstream_failing and (svc_err_spans or svc_logs or svc_anomalies):
            score += 2.5
            supporting.append("Leaf failure in dependency graph (no failing downstream dependencies)")
        if downstream_failing:
            score -= 1.5
            contradictory.append(
                f"Downstream dependency {', '.join(downstream_failing)} is also failing (possible propagation)"
            )
        matching_deps = [d for d in recent_deployments if d.service_name == svc]
        if matching_deps:
            dep_boost = (
                2.0
                if any(d.status.lower() in ("failed", "rollback recommended") for d in matching_deps)
                else 1.0
            )
            score += dep_boost
            dep_sha = matching_deps[-1].commit_sha[:7]
            supporting.append(
                f"Recent deployment on {svc} (status={matching_deps[-1].status}, sha={dep_sha})"
            )
        if not (svc_err_spans or svc_slow_spans or svc_logs or svc_anomalies):
            score -= 1.0
            contradictory.append("No direct error spans, logs, or metric anomalies observed for this service")

        pattern = _classify_error_pattern(svc_logs, svc_err_spans)
        source_ids = (
            [f"span:{s.id}" for s in svc_err_spans[:3]]
            + [f"log:{log_row.id}" for log_row in svc_logs[:3]]
            + [f"anomaly:{a.id}" for a in svc_anomalies[:3]]
            + [f"deployment:{d.id}" for d in matching_deps[:2]]
        )
        diagnostic_steps = [
            f"Inspect /logs and /traces for {svc} ({pattern}).",
            (
                f"Check upstream impact on {', '.join(upstream_callers)}."
                if upstream_callers
                else f"Verify health of {svc}."
            ),
        ]
        if matching_deps:
            diagnostic_steps.append(f"Compare deployment {matching_deps[-1].commit_sha[:7]} against baseline.")
        candidates.append(
            {
                "service_name": svc,
                "score": round(max(0.1, score), 3),
                "score_semantics": "uncalibrated_heuristic_rank",
                "error_pattern": pattern,
                "upstream_callers": upstream_callers,
                "supporting_evidence": supporting,
                "contradictory_evidence": contradictory,
                "evidence_source_ids": source_ids,
                "diagnostic_next_steps": diagnostic_steps,
                "evidence_strength": (
                    "confirmed_evidence"
                    if (svc_err_spans and svc_logs)
                    else ("insufficient_evidence" if score < 1.5 else "inferred_relationship")
                ),
            }
        )

    candidates.sort(key=lambda c: c["score"], reverse=True)
    top = candidates[0] if candidates else None
    insufficient = not top or top["score"] < 1.5
    most_likely = (
        f"{top['service_name']} ({top['error_pattern']})"
        if (top and not insufficient)
        else "Insufficient telemetry evidence"
    )

    blast_radius = _bfs_downstream(rev_adj, [top["service_name"]]) if top else affected_services

    # Historical similarity lookup
    query_str = f"{most_likely} {' '.join(log_row.message for log_row in logs[:3])}"
    similar = search_similar_incidents(db, organization_id, query_str, top_k=2)

    recommendations = [
        {
            "type": "investigation",
            "mode": "read_only",
            "action": f"Inspect error logs and failing trace spans for {top['service_name']}"
            if top
            else "Collect additional telemetry",
        },
        {
            "type": "dependency_check",
            "mode": "read_only",
            "action": (
                "Verify database connectivity and downstream health endpoints before applying any configuration change."
            ),
        },
    ]
    if similar:
        recommendations.append(
            {
                "type": "historical_match",
                "mode": "read_only",
                "action": (
                    f"Review past incident '{similar[0]['title']}' "
                    f"(similarity {similar[0]['similarity_score']}): {similar[0]['resolution_procedure']}"
                ),
            }
        )

    report = RootCauseReport(
        organization_id=organization_id,
        incident_id=incident.id,
        summary=(
            f"Analyzed {len(candidate_services)} service(s), {len(anomalies)} anomalies, "
            f"{len(logs)} error/warning logs, and {len(spans)} trace spans."
        ),
        most_likely_root_cause=most_likely,
        confidence_label="insufficient_evidence" if insufficient else top["evidence_strength"],
        candidates_json=json.dumps(candidates),
        affected_services_json=json.dumps(sorted(candidate_services)),
        blast_radius_json=json.dumps(blast_radius),
        recommendations_json=json.dumps(recommendations),
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return report
