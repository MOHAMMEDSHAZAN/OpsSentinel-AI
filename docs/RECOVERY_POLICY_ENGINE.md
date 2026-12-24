# Recovery Policy Engine — OpsSentinel AI

- `RecoveryPolicy` configures `allowed_environments_json` (default `["demo", "development", "staging"]`), `max_risk_level`, `require_separation_of_duties`, `max_attempts_per_target`, and `cooldown_seconds`.
- Deny-by-default: `production` is always excluded from execution in Phase 6.
