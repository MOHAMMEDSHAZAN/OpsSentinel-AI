# FinOps Architecture — OpsSentinel AI

- Uses integer minor units (`amount_cents`, `monthly_cost_cents`, `monthly_limit_cents`) and `Decimal` parsing (`ROUND_HALF_UP`) to avoid floating-point currency rounding errors.
- Clearly labels `cost_source` (`actual_billing`, `user_entered`, `estimated`, `simulated`).
- Live AWS/Azure/GCP billing APIs remain unavailable until authorized read-only credentials are configured.
