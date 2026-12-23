# Canary Rollout Simulation — OpsSentinel AI

## Local Demonstration (`backend/app/deployments/canary_and_health.py`)
- Progressive traffic stages: `5% → 10% → 25% → 50% → 100%`.
- Compares stable vs. candidate latency and error rates with minimum request count guards.
- Automatically halts progression and sets `rollback_recommended = True` + deployment status `Rollback Recommended` if candidate error rate exceeds `5%` or latency exceeds `3x` stable baseline.
- Strictly a local demonstration; does not alter external production traffic.
