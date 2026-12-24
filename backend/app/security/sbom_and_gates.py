"""SBOM generation (CycloneDX/SPDX), findings lifecycle, prioritization, exceptions, and release gates."""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.models.deployment import Deployment
from app.models.devsecops import (
    SbomDocument,
    SecurityException,
    SecurityFinding,
    SecurityGateResult,
    SecurityPolicy,
)
from app.security.scanners import compute_finding_fingerprint, resolve_safe_target

VALID_FINDING_TRANSITIONS: dict[str, set[str]] = {
    "Open": {"Under Review", "Assigned", "Remediation in Progress", "Resolved", "False Positive", "Accepted Risk"},
    "Under Review": {"Assigned", "Remediation in Progress", "Resolved", "False Positive", "Accepted Risk"},
    "Assigned": {"Remediation in Progress", "Resolved", "False Positive", "Accepted Risk"},
    "Remediation in Progress": {"Resolved", "Accepted Risk"},
    "Resolved": {"Open"},
    "False Positive": {"Open"},
    "Accepted Risk": {"Open"},
}

SEVERITY_WEIGHTS = {"Critical": 90.0, "High": 70.0, "Medium": 45.0, "Low": 20.0, "Informational": 5.0}


def validate_finding_transition(current: str, nxt: str) -> None:
    if current == nxt:
        return
    if nxt not in VALID_FINDING_TRANSITIONS.get(current, set()):
        raise ValueError(f"Invalid finding status transition: '{current}' -> '{nxt}'.")


def compute_priority_score(severity: str, category: str, has_fix: bool) -> float:
    """Deterministic risk prioritization baseline (explicitly distinct from CVSS)."""
    base = SEVERITY_WEIGHTS.get(severity, 30.0)
    if category == "secret":
        base += 10.0
    if has_fix:
        base += 5.0
    return min(100.0, round(base, 2))


def upsert_findings(
    db: Session,
    *,
    organization_id: str,
    scan_id: str,
    repository_id: str | None,
    raw_findings: list[dict],
) -> list[SecurityFinding]:
    """Persist findings with fingerprint deduplication while keeping unresolved findings visible."""
    now = datetime.now(UTC)
    saved: list[SecurityFinding] = []
    for item in raw_findings:
        fp = compute_finding_fingerprint(
            item["category"], item["title"], item.get("file_path"), item.get("line_number")
        )
        existing = (
            db.query(SecurityFinding)
            .filter(
                SecurityFinding.organization_id == organization_id,
                SecurityFinding.fingerprint == fp,
                SecurityFinding.status.notin_(["Resolved", "False Positive"]),
            )
            .first()
        )
        if existing:
            existing.occurrence_count += 1
            existing.last_seen_at = now
            existing.scan_id = scan_id
            saved.append(existing)
            continue

        finding = SecurityFinding(
            organization_id=organization_id,
            scan_id=scan_id,
            repository_id=repository_id,
            category=item["category"],
            severity=item["severity"],
            status="Open",
            title=item["title"][:200],
            description=item.get("description", ""),
            file_path=item.get("file_path"),
            line_number=item.get("line_number"),
            vulnerability_id=item.get("vulnerability_id"),
            package_name=item.get("package_name"),
            installed_version=item.get("installed_version"),
            fixed_version=item.get("fixed_version"),
            fingerprint=fp,
            occurrence_count=1,
            priority_score=compute_priority_score(item["severity"], item["category"], bool(item.get("fixed_version"))),
            remediation=item.get("remediation", ""),
            first_seen_at=now,
            last_seen_at=now,
        )
        db.add(finding)
        saved.append(finding)

    db.commit()
    for f in saved:
        db.refresh(f)
    return saved


def generate_sbom(
    db: Session,
    *,
    organization_id: str,
    manifest_rel_path: str,
    sbom_format: str = "CycloneDX",
    repository_id: str | None = None,
    commit_sha: str | None = None,
) -> SbomDocument:
    """Generate a CycloneDX 1.5 or SPDX 2.3 SBOM from requirements.txt or package.json."""
    target = resolve_safe_target(manifest_rel_path)
    content = target.read_text(encoding="utf-8", errors="ignore")
    components: list[dict] = []

    if target.name == "package.json":
        pkg = json.loads(content)
        for section, scope in (("dependencies", "required"), ("devDependencies", "optional")):
            for name, ver in pkg.get(section, {}).items():
                components.append({"name": name, "version": str(ver), "ecosystem": "npm", "scope": scope})
    else:
        for line in content.splitlines():
            clean = line.strip()
            if not clean or clean.startswith("#"):
                continue
            m = re.match(r"^([A-Za-z0-9_.\-\[\]]+)\s*([><=!~]+.*)?$", clean)
            if m:
                components.append(
                    {
                        "name": m.group(1),
                        "version": (m.group(2) or "unspecified").strip(),
                        "ecosystem": "pypi",
                        "scope": "required",
                    }
                )

    if sbom_format == "SPDX":
        doc = {
            "spdxVersion": "SPDX-2.3",
            "name": f"opssentinel-sbom-{target.name}",
            "packages": [
                {"name": c["name"], "versionInfo": c["version"], "externalRefs": [{"referenceType": c["ecosystem"]}]}
                for c in components
            ],
        }
    else:
        doc = {
            "bomFormat": "CycloneDX",
            "specVersion": "1.5",
            "components": [
                {
                    "type": "library",
                    "name": c["name"],
                    "version": c["version"],
                    "purl": f"pkg:{c['ecosystem']}/{c['name']}@{c['version']}",
                }
                for c in components
            ],
        }

    sbom_row = SbomDocument(
        organization_id=organization_id,
        repository_id=repository_id,
        commit_sha=commit_sha,
        sbom_format=sbom_format,
        component_count=len(components),
        document_json=json.dumps(doc),
    )
    db.add(sbom_row)
    db.commit()
    db.refresh(sbom_row)
    return sbom_row


def evaluate_deployment_security_gate(
    db: Session,
    *,
    deployment: Deployment,
) -> SecurityGateResult:
    """Evaluate Phase 5 security policy gate for a Phase 4 deployment."""
    org_id = deployment.organization_id
    policy = db.query(SecurityPolicy).filter(SecurityPolicy.organization_id == org_id).first()
    if not policy:
        policy = SecurityPolicy(
            organization_id=org_id, block_on_critical=True, require_review_on_high=True, require_sbom=False
        )
        db.add(policy)
        db.commit()
        db.refresh(policy)

    now = datetime.now(UTC)
    active_exceptions = {
        ex.finding_id
        for ex in db.query(SecurityException)
        .filter(
            SecurityException.organization_id == org_id,
            SecurityException.is_active.is_(True),
            SecurityException.expires_at > now,
        )
        .all()
    }

    unresolved = (
        db.query(SecurityFinding)
        .filter(
            SecurityFinding.organization_id == org_id,
            SecurityFinding.status.notin_(["Resolved", "False Positive"]),
        )
        .all()
    )
    effective_open = [f for f in unresolved if f.id not in active_exceptions and f.status != "Accepted Risk"]
    crit = [f for f in effective_open if f.severity == "Critical"]
    high = [f for f in effective_open if f.severity == "High"]

    reasons: list[str] = []
    decision = "Passed"

    if policy.block_on_critical and crit:
        decision = "Blocked"
        reasons.append(f"{len(crit)} unresolved Critical security finding(s) without active exception.")
    elif policy.require_review_on_high and high:
        decision = "Manual Review Required"
        reasons.append(f"{len(high)} unresolved High security finding(s) require review.")

    if policy.require_sbom:
        has_sbom = db.query(SbomDocument).filter(SbomDocument.organization_id == org_id).count() > 0
        if not has_sbom:
            decision = "Blocked"
            reasons.append("Policy requires at least one generated SBOM document.")

    if not reasons:
        reasons.append("All active security gate checks passed.")

    gate = SecurityGateResult(
        organization_id=org_id,
        deployment_id=deployment.id,
        decision=decision,
        reasons_json=json.dumps(reasons),
    )
    db.add(gate)
    db.commit()
    db.refresh(gate)
    return gate
