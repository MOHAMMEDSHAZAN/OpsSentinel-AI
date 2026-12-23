"""Alert correlation, deduplication, incident lifecycle, and reliability analytics."""

from __future__ import annotations

import hashlib
import json
from collections import deque
from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.models.observability import ServiceDependency
from app.models.reliability import AlertRecord, AnomalyRecord, Incident, IncidentEvent

VALID_TRANSITIONS: dict[str, set[str]] = {
    "Detected": {"Acknowledged", "Investigating", "Resolved", "Closed"},
    "Acknowledged": {"Investigating", "Mitigating", "Resolved", "Closed"},
    "Investigating": {"Mitigating", "Resolved", "Closed"},
    "Mitigating": {"Resolved", "Investigating", "Closed"},
    "Resolved": {"Closed", "Investigating"},
    "Closed": {"Investigating"},
}

SEVERITY_RANK = {"P1": 1, "P2": 2, "P3": 3, "P4": 4}


def compute_alert_fingerprint(organization_id: str, service_name: str, category: str) -> str:
    raw = f"{organization_id}|{service_name.lower()}|{category.lower()}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]


def _are_services_connected(
    db: Session,
    organization_id: str,
    svc_a: str,
    svc_b: str,
) -> bool:
    """Return True if svc_a and svc_b are in the same undirected connected component."""
    if svc_a == svc_b:
        return True
    edges = db.query(ServiceDependency).filter(ServiceDependency.organization_id == organization_id).all()
    adj: dict[str, set[str]] = {}
    for e in edges:
        adj.setdefault(e.source_service, set()).add(e.target_service)
        adj.setdefault(e.target_service, set()).add(e.source_service)

    visited = {svc_a}
    queue = deque([svc_a])
    while queue:
        curr = queue.popleft()
        if curr == svc_b:
            return True
        for nxt in adj.get(curr, set()):
            if nxt not in visited:
                visited.add(nxt)
                queue.append(nxt)
    return False


def correlate_anomalies_into_alerts_and_incidents(
    db: Session,
    organization_id: str,
    anomalies: list[AnomalyRecord],
    *,
    correlation_window_minutes: int = 10,
    fault_onset_at: datetime | None = None,
) -> tuple[list[AlertRecord], list[Incident]]:
    """Deduplicate anomalies into alerts, then correlate connected alerts into incidents."""
    if not anomalies:
        return [], []

    now = datetime.now(UTC)
    window_start = now - timedelta(minutes=correlation_window_minutes)
    alerts_out: list[AlertRecord] = []
    incidents_out: list[Incident] = []

    for anom in anomalies:
        fp = compute_alert_fingerprint(organization_id, anom.service_name, anom.category)
        existing_alert = (
            db.query(AlertRecord)
            .filter(
                AlertRecord.organization_id == organization_id,
                AlertRecord.fingerprint == fp,
                AlertRecord.status.in_(["firing", "acknowledged"]),
                AlertRecord.last_seen_at >= window_start,
            )
            .first()
        )
        if existing_alert:
            existing_alert.occurrence_count += 1
            existing_alert.last_seen_at = now
            if SEVERITY_RANK.get(anom.severity, 4) < SEVERITY_RANK.get(existing_alert.severity, 4):
                existing_alert.severity = anom.severity
            alerts_out.append(existing_alert)
            continue

        alert = AlertRecord(
            organization_id=organization_id,
            service_name=anom.service_name,
            title=f"{anom.category} on {anom.service_name} ({anom.metric_name}={anom.observed_value})",
            severity=anom.severity,
            fingerprint=fp,
            status="firing",
            occurrence_count=1,
            first_seen_at=now,
            last_seen_at=now,
        )
        db.add(alert)
        db.flush()

        # Find an open/recent incident whose affected services are dependency-connected
        open_incidents = (
            db.query(Incident)
            .filter(
                Incident.organization_id == organization_id,
                Incident.status.in_(["Detected", "Acknowledged", "Investigating", "Mitigating"]),
                Incident.detected_at >= window_start,
            )
            .order_by(Incident.detected_at.desc())
            .all()
        )
        matched_incident: Incident | None = None
        for inc in open_incidents:
            affected = json.loads(inc.affected_services_json or "[]")
            if any(_are_services_connected(db, organization_id, anom.service_name, s) for s in affected):
                matched_incident = inc
                break

        if matched_incident:
            affected = set(json.loads(matched_incident.affected_services_json or "[]"))
            affected.add(anom.service_name)
            matched_incident.affected_services_json = json.dumps(sorted(affected))
            if SEVERITY_RANK.get(anom.severity, 4) < SEVERITY_RANK.get(matched_incident.severity, 4):
                matched_incident.severity = anom.severity
            alert.incident_id = matched_incident.id
            db.add(
                IncidentEvent(
                    organization_id=organization_id,
                    incident_id=matched_incident.id,
                    event_type="alert.correlated",
                    message=f"Correlated alert '{alert.title}' into incident.",
                )
            )
            if matched_incident not in incidents_out:
                incidents_out.append(matched_incident)
        else:
            inc = Incident(
                organization_id=organization_id,
                title=f"[{anom.severity}] {anom.category} affecting {anom.service_name}",
                description=(
                    f"Automatically created from anomaly {anom.id} "
                    f"({anom.metric_name}={anom.observed_value}, baseline={anom.expected_baseline})."
                ),
                severity=anom.severity,
                status="Detected",
                affected_services_json=json.dumps([anom.service_name]),
                fault_onset_at=fault_onset_at or anom.detected_at,
                detected_at=now,
            )
            db.add(inc)
            db.flush()
            alert.incident_id = inc.id
            db.add(
                IncidentEvent(
                    organization_id=organization_id,
                    incident_id=inc.id,
                    event_type="incident.detected",
                    message=f"Incident created from {anom.category} on {anom.service_name}.",
                )
            )
            incidents_out.append(inc)

        alerts_out.append(alert)

    db.commit()
    for a in alerts_out:
        db.refresh(a)
    for i in incidents_out:
        db.refresh(i)
    return alerts_out, incidents_out


def validate_incident_transition(current_status: str, next_status: str) -> None:
    """Enforce valid incident lifecycle state transitions."""
    if current_status == next_status:
        return
    allowed = VALID_TRANSITIONS.get(current_status, set())
    if next_status not in allowed:
        raise ValueError(f"Invalid incident status transition: '{current_status}' -> '{next_status}'.")


def compute_incident_analytics(
    db: Session,
    organization_id: str,
    *,
    days: int = 30,
) -> dict:
    """Compute MTTD, MTTA, MTTR, severity distribution, and deduplication rate from real records."""
    since = datetime.now(UTC) - timedelta(days=days)
    incidents = (
        db.query(Incident).filter(Incident.organization_id == organization_id, Incident.detected_at >= since).all()
    )
    alerts = (
        db.query(AlertRecord)
        .filter(AlertRecord.organization_id == organization_id, AlertRecord.first_seen_at >= since)
        .all()
    )

    mttd_samples: list[float] = []
    mtta_samples: list[float] = []
    mttr_samples: list[float] = []
    severity_dist = {"P1": 0, "P2": 0, "P3": 0, "P4": 0}
    service_counts: dict[str, int] = {}

    for inc in incidents:
        severity_dist[inc.severity] = severity_dist.get(inc.severity, 0) + 1
        for svc in json.loads(inc.affected_services_json or "[]"):
            service_counts[svc] = service_counts.get(svc, 0) + 1

        det = inc.detected_at.replace(tzinfo=UTC) if inc.detected_at.tzinfo is None else inc.detected_at
        if inc.fault_onset_at:
            onset = inc.fault_onset_at.replace(tzinfo=UTC) if inc.fault_onset_at.tzinfo is None else inc.fault_onset_at
            mttd_samples.append(max(0.0, (det - onset).total_seconds()))
        if inc.acknowledged_at:
            ack = inc.acknowledged_at.replace(tzinfo=UTC) if inc.acknowledged_at.tzinfo is None else inc.acknowledged_at
            mtta_samples.append(max(0.0, (ack - det).total_seconds()))
        if inc.resolved_at:
            res = inc.resolved_at.replace(tzinfo=UTC) if inc.resolved_at.tzinfo is None else inc.resolved_at
            mttr_samples.append(max(0.0, (res - det).total_seconds()))

    total_occurrences = sum(a.occurrence_count for a in alerts)
    dedup_rate = round(((total_occurrences - len(alerts)) / total_occurrences), 4) if total_occurrences > 0 else 0.0

    return {
        "total_incidents": len(incidents),
        "open_incidents": sum(1 for i in incidents if i.status not in {"Resolved", "Closed"}),
        "mttd_seconds": round(sum(mttd_samples) / len(mttd_samples), 2) if mttd_samples else None,
        "mtta_seconds": round(sum(mtta_samples) / len(mtta_samples), 2) if mtta_samples else None,
        "mttr_seconds": round(sum(mttr_samples) / len(mttr_samples), 2) if mttr_samples else None,
        "severity_distribution": severity_dist,
        "service_incident_counts": service_counts,
        "total_alerts": len(alerts),
        "total_alert_occurrences": total_occurrences,
        "alert_deduplication_rate": dedup_rate,
    }
