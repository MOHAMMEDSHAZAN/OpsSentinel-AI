# DORA Metrics & Release Analytics — OpsSentinel AI

## Definitions (`compute_dora_metrics`)
- **Deployment Frequency:** `total_deployments / window_days`
- **Change Failure Rate:** `failed_or_rolled_back / total_deployments`
- **Change Lead Time:** Mean `deployed_at - commit_created_at` (calculated only where both timestamps exist)
- **Recovery Time:** Mean `completed_at - deployed_at` for recovered/rolled-back deployments
- **Source Separation:** Supports filtering by `source=github_event` vs `source=local_simulation` so simulated releases are never conflated with real repository deployments.
