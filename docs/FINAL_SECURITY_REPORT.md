# Final Security Report — OpsSentinel AI (`v1.0.0-rc3`)

## Dependency & Supply Chain Resolution
- **Resolved `PYSEC-2026-1845`:** Upgraded `pytest` from `8.4.2` to `9.2.0` (`pytest>=9.0.3,<10.0.0`) and `pytest-asyncio` to `1.5.0` (`pytest-asyncio>=1.0.0,<2.0.0`) in `backend/requirements.txt`.
- **Exception Removed:** Removed `--ignore-vuln PYSEC-2026-1845` from `.github/workflows/ci.yml`. Local `pip-audit -r backend/requirements.txt` reports **`No known vulnerabilities found`**.

## Scanner & Regression Verification
- **pip-audit:** `0` known vulnerabilities.
- **Gitleaks (CI):** Passed, `gitleaks-results.sarif` clean.
- **Trivy (CI):** Filesystem & config scan clean of unmitigated CRITICAL/HIGH issues.
- **Application Security Controls Verified by Pytest:**
  - JWT validation, refresh token rotation, logout revocation (`test_auth_and_sessions.py`, `test_phase1_hardening.py`)
  - 10-role RBAC & strict `organization_id` tenant isolation (`test_rbac_and_tenant_isolation.py`, `test_phase8_production.py`)
  - SSRF private/link-local IP blocking (`169.254.169.254` -> `400`, `test_phase8_production.py`)
  - `defusedxml` XXE rejection (`test_phase8_production.py`)
  - Constant-time HMAC-SHA256 GitHub webhook verification (`test_phase4_deployment_safety.py`)
  - Production remediation block + separation-of-duties + emergency stop (`test_phase6_recovery_automation.py`)
  - Prompt-injection stripping & credential redaction in AI Copilot (`test_phase7_enterprise.py`)
