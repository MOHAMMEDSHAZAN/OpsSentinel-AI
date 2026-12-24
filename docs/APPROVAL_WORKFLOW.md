# Human Approval Workflow — OpsSentinel AI

- Enforces separation of duties (`requested_by_user_id != reviewer_user_id`) when enabled by `RecoveryPolicy`.
- Binds approval to `dry_run_fingerprint` (SHA-256 over `org_id`, `incident_id`, `target_service`, `action_id`, `runbook_version_id`, `parameters_json`) and `approval_expires_at`.
- Rejects execution if parameters change after approval or if approval expires.
