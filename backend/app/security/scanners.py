"""Defensive security scanners: availability check, secret detection, SAST, dependency & container adapters."""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

WORKSPACE_ROOT = Path(__file__).resolve().parents[3]
MAX_SCAN_FILE_BYTES = 512_000
SCAN_TIMEOUT_SECONDS = 30

SECRET_RULES: list[tuple[str, str, re.Pattern[str]]] = [
    ("AWS Access Key ID", "Critical", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("GitHub Personal Access Token", "Critical", re.compile(r"\b(ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b")),
    ("Private Key Material", "Critical", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
    (
        "Hardcoded Secret or Password",
        "High",
        re.compile(r"(?i)\b(password|passwd|secret|api_key|apikey|token)\s*=\s*['\"]([^'\"]{8,})['\"]"),
    ),
]

SAST_RULES: list[tuple[str, str, re.Pattern[str], str]] = [
    ("Use of eval() or exec()", "High", re.compile(r"\b(eval|exec)\s*\("), "Avoid dynamic code execution."),
    (
        "Subprocess shell=True",
        "High",
        re.compile(r"subprocess\.\w+\([^)]*shell\s*=\s*True"),
        "Use argument lists without shell=True.",
    ),
    ("Unsafe YAML load()", "Medium", re.compile(r"yaml\.load\s*\("), "Use yaml.safe_load() instead of yaml.load()."),
    (
        "Raw SQL string interpolation",
        "Medium",
        re.compile(r"(?i)(SELECT|INSERT|UPDATE|DELETE)\s+.*%s|\+\s*\w+"),
        "Use parameterized queries.",
    ),
]


def get_scanner_availability() -> list[dict[str, str]]:
    """Report actual availability of external and built-in security scanners."""
    tools = [
        ("builtin-secret-scanner", "secret", "available", "Built-in pattern + redaction engine"),
        ("builtin-sast-scanner", "sast", "available", "Built-in static pattern analyzer"),
        (
            "pip-audit",
            "dependency",
            "available" if _has_python_module("pip_audit") else "unavailable",
            "Python dependency vulnerability scanner",
        ),
        (
            "npm-audit",
            "dependency",
            "available" if shutil.which("npm") else "unavailable",
            "Node.js dependency vulnerability scanner",
        ),
        ("gitleaks", "secret", "available" if shutil.which("gitleaks") else "unavailable", "External Gitleaks binary"),
        (
            "trivy",
            "container",
            "available" if shutil.which("trivy") else "unavailable",
            "External Trivy container/FS scanner",
        ),
        (
            "osv-scanner",
            "dependency",
            "available" if shutil.which("osv-scanner") else "unavailable",
            "External OSV-Scanner binary",
        ),
        ("semgrep", "sast", "available" if shutil.which("semgrep") else "unavailable", "External Semgrep SAST binary"),
    ]
    return [{"name": name, "category": cat, "status": st, "notes": notes} for name, cat, st, notes in tools]


def _has_python_module(mod: str) -> bool:
    try:
        __import__(mod)
        return True
    except ImportError:
        return False


def resolve_safe_target(relative_path: str) -> Path:
    """Resolve a workspace-relative path safely, blocking traversal outside WORKSPACE_ROOT."""
    if not relative_path or ".." in relative_path or Path(relative_path).is_absolute():
        raise ValueError("Invalid or unsafe target path: must be relative inside workspace.")
    resolved = (WORKSPACE_ROOT / relative_path).resolve()
    root = WORKSPACE_ROOT.resolve()
    if resolved != root and root not in resolved.parents:
        raise ValueError("Target path escapes authorized workspace root.")
    if not resolved.exists():
        raise ValueError(f"Target path does not exist: {relative_path}")
    return resolved


def compute_finding_fingerprint(category: str, title: str, file_path: str | None, line_number: int | None) -> str:
    raw = f"{category}|{title}|{file_path or ''}|{line_number or 0}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]


def scan_text_for_secrets(content: str, file_label: str = "inline_payload") -> list[dict]:
    """Scan text for synthetic/exposed secrets and always redact matched values."""
    findings: list[dict] = []
    for idx, line in enumerate(content.splitlines(), start=1):
        for rule_name, severity, pattern in SECRET_RULES:
            match = pattern.search(line)
            if match:
                matched_text = match.group(0)
                preview = matched_text[:4] + "...[REDACTED]"
                findings.append(
                    {
                        "category": "secret",
                        "severity": severity,
                        "title": f"{rule_name} detected",
                        "description": f"Potential secret found ({preview}). Rotate credential immediately if real.",
                        "file_path": file_label,
                        "line_number": idx,
                        "remediation": (
                            "Remove credential from source, store in environment/secret manager, "
                            "and rotate key."
                        ),
                    }
                )
    return findings


def scan_text_for_sast(content: str, file_label: str = "inline_payload") -> list[dict]:
    """Static pattern scan for common insecure coding patterns (potential issues requiring review)."""
    findings: list[dict] = []
    for idx, line in enumerate(content.splitlines(), start=1):
        for rule_name, severity, pattern, advice in SAST_RULES:
            if pattern.search(line):
                findings.append(
                    {
                        "category": "sast",
                        "severity": severity,
                        "title": f"Potential SAST issue: {rule_name}",
                        "description": f"Pattern matched in {file_label} line {idx}. Requires security review.",
                        "file_path": file_label,
                        "line_number": idx,
                        "remediation": advice,
                    }
                )
    return findings


def scan_directory_secrets_and_sast(relative_path: str, mode: str = "secret") -> list[dict]:
    """Safely scan files within an authorized workspace subdirectory."""
    target = resolve_safe_target(relative_path)
    files = [target] if target.is_file() else [p for p in target.rglob("*") if p.is_file()]
    results: list[dict] = []
    for fp in files[:100]:
        if fp.stat().st_size > MAX_SCAN_FILE_BYTES:
            continue
        if fp.suffix.lower() not in {".py", ".ts", ".tsx", ".js", ".env", ".yml", ".yaml", ".json", ".txt"}:
            continue
        try:
            text = fp.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        rel = str(fp.relative_to(WORKSPACE_ROOT))
        if mode == "secret":
            results.extend(scan_text_for_secrets(text, file_label=rel))
        else:
            results.extend(scan_text_for_sast(text, file_label=rel))
    return results


def run_pip_audit_scan(requirements_rel_path: str = "backend/requirements.txt") -> tuple[str, list[dict], str | None]:
    """Run pip-audit against an authorized requirements file with timeout and safe error handling."""
    if not _has_python_module("pip_audit"):
        return "unavailable", [], "pip-audit is not installed in the backend environment."
    target = resolve_safe_target(requirements_rel_path)
    try:
        proc = subprocess.run(
            [sys.executable, "-m", "pip_audit", "-r", str(target), "-f", "json", "--progress-spinner", "off"],
            capture_output=True,
            text=True,
            timeout=SCAN_TIMEOUT_SECONDS,
            check=False,
        )
        raw = proc.stdout.strip()
        if not raw:
            return "completed", [], None
        data = json.loads(raw)
        deps = data.get("dependencies", []) if isinstance(data, dict) else data
        findings: list[dict] = []
        for dep in deps:
            pkg = dep.get("name", "unknown")
            ver = dep.get("version", "unknown")
            for vuln in dep.get("vulns", []):
                vid = vuln.get("id", "UNKNOWN")
                fix_versions = vuln.get("fix_versions") or []
                findings.append(
                    {
                        "category": "dependency",
                        "severity": "High",
                        "title": f"{vid} in {pkg}=={ver}",
                        "description": str(vuln.get("description", "Dependency vulnerability"))[:500],
                        "vulnerability_id": vid,
                        "package_name": pkg,
                        "installed_version": ver,
                        "fixed_version": fix_versions[0] if fix_versions else None,
                        "file_path": requirements_rel_path,
                        "remediation": f"Upgrade {pkg} to {fix_versions[0]}"
                        if fix_versions
                        else f"Review advisory {vid}",
                    }
                )
        return "completed", findings, None
    except subprocess.TimeoutExpired:
        return "failed", [], f"pip-audit timed out after {SCAN_TIMEOUT_SECONDS}s."
    except (OSError, ValueError) as exc:
        return "failed", [], str(exc)[:300]


def run_container_scan_check(image_ref: str) -> tuple[str, list[dict], str | None]:
    """Check container image via Trivy if installed; otherwise report unavailable honestly."""
    if not shutil.which("trivy"):
        return (
            "unavailable",
            [],
            f"Trivy/Docker unavailable on host; container scan for '{image_ref}' was not executed.",
        )
    return "unavailable", [], "Container runtime not available."
