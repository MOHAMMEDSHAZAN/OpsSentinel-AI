# Security Scanners — OpsSentinel AI

| Scanner | Category | Host Status (2026-12-24) | Notes |
|---|---|---|---|
| `builtin-secret-scanner` | Secret | Available | Regex + prefix detection with automatic redaction |
| `builtin-sast-scanner` | SAST | Available | Static pattern analysis (`eval`, `shell=True`, `yaml.load`, SQL interpolation) |
| `pip-audit` | Dependency | Available (`2.10.1`) | Python `requirements.txt` advisory scanner |
| `npm-audit` | Dependency | Available (`npm 10.9.9`) | Node.js dependency scanner adapter |
| `gitleaks`, `trivy`, `osv-scanner`, `semgrep` | External | Unavailable | Not installed on Windows host; reported as `unavailable` |
