# Runbook Architecture — OpsSentinel AI

- `RecoveryRunbook` defines `action_id` (validated against `ACTION_REGISTRY`), `incident_category`, and `risk_level`.
- `RunbookVersion` tracks immutable approved versions (`is_immutable = True`). Edits create a new `draft` version (`version_number + 1`) requiring approval.
