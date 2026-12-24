# Self-Healing Demonstration Scenarios — OpsSentinel AI

Verified in `backend/tests/test_phase6_recovery_automation.py`:
1. **Service Outage Recovery:** Inject `unavailable` fault on `mock-payment-service` → create incident → recommend runbook → dry-run (fault untouched) → SRE approval → execute (`local_demo`) → `Recovery Successful` + fault cleared.
2. **Idempotency:** Re-executing a `Succeeded` request is rejected (`400`).
3. **Production Block:** Execution targeting `production` is rejected (`400`).
4. **Circuit Breaker & Emergency Stop:** 2 consecutive failures open the circuit breaker; active Emergency Stop blocks all executions (`400`).
