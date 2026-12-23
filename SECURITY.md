# Security Policy — OpsSentinel AI

## Core Security Controls
1. **Authentication & Sessions:** Passwords hashed with strong adaptive hashing; short-lived JWT access tokens and revocable, rotating refresh tokens stored as hashes in `user_sessions`.
2. **Multi-Tenant Isolation:** Every organization-scoped resource enforces `organization_id` filtering and membership checks in backend dependencies.
3. **RBAC:** 10 enterprise roles enforced server-side.
4. **SSRF Protection:** Monitoring target URLs are validated against allowlists/private-IP rules; local demo targets are isolated from external targets.
5. **Secret Redaction:** Logs and security scan reports automatically redact tokens, passwords, and API keys before persistence or display.
6. **Safe Remediation:** No arbitrary shell execution or unrestricted Docker socket exposure. Only allowlisted demo actions with human approval and audit trails.
7. **Untrusted Input:** Repository contents, logs, and webhook payloads are treated as untrusted data, never executable instructions.

## Reporting Vulnerabilities
Please report security issues privately to the repository maintainer before public disclosure.
