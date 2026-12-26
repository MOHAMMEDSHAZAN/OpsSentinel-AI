# Error Budget Engine — OpsSentinel AI

- `allowed_error_pct = 100.0 - target_percentage`
- `consumed_pct = (observed_error_pct / allowed_error_pct) * 100.0`
- `burn_rate = observed_error_pct / allowed_error_pct`
- Surfaces `Budget Exhausted` when `current_sli_percentage < target_percentage`.
