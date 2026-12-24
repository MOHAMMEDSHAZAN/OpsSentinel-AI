# DevSecOps Architecture — OpsSentinel AI

## Overview (`backend/app/security/` & `backend/app/testing_intel/`)
- **Scanner Availability Transparency:** `get_scanner_availability()` checks actual installed tools (`builtin-secret-scanner`, `builtin-sast-scanner`, `pip-audit`, `npm-audit`, `gitleaks`, `trivy`, `osv-scanner`, `semgrep`). Unavailable tools are reported honestly rather than mocked.
- **Execution Safety:** Workspace-relative path validation (`resolve_safe_target`) blocks traversal (`..`, absolute paths). File size (`512 KiB`) and subprocess timeout (`30s`) limits prevent resource exhaustion. No untrusted repository scripts are executed on the host.
- **Deployment Security Gates:** Integrates unresolved Critical/High findings, active time-bounded `SecurityException` records, and SBOM requirements into Phase 4 deployments.
