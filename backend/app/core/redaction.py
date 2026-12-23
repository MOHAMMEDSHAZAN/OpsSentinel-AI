"""Secret redaction and deterministic log fingerprinting."""

import hashlib
import re

_REDACTION_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    # Bearer / Authorization tokens
    (re.compile(r"(?i)(bearer\s+)[a-z0-9\-._~+/]+=*"), r"\1[REDACTED]"),
    (re.compile(r"(?i)(authorization\s*[:=]\s*)([^\s,;]+)"), r"\1[REDACTED]"),
    # Password / Secret / Token key-value pairs
    (
        re.compile(
            r"(?i)\b(password|passwd|pwd|secret|api_key|apikey|access_token|refresh_token|token)\s*[:=]\s*['\"]?([^\s,'\";}]+)['\"]?"
        ),
        r"\1=[REDACTED]",
    ),
    # GitHub tokens & AWS access keys
    (re.compile(r"\b(ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b"), "[REDACTED_GH_TOKEN]"),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "[REDACTED_AWS_KEY]"),
    # JWTs (three base64url segments)
    (re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b"), "[REDACTED_JWT]"),
]


def redact_sensitive_text(text: str) -> str:
    """Redact passwords, tokens, API keys, and JWTs from log messages."""
    redacted = text
    for pattern, replacement in _REDACTION_PATTERNS:
        redacted = pattern.sub(replacement, redacted)
    return redacted


def compute_log_fingerprint(service_name: str, level: str, redacted_message: str) -> str:
    """Compute a deterministic SHA-256 fingerprint for duplicate log detection."""
    normalized = re.sub(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", "<uuid>", redacted_message)
    normalized = re.sub(r"\b\d+(\.\d+)?\b", "<num>", normalized)
    raw = f"{service_name.lower()}|{level.upper()}|{normalized.strip()}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]
