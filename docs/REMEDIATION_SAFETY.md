# Remediation Safety Controls — OpsSentinel AI

- **Allowlisted Actions Only:** `reset_demo_fault`, `verify_demo_health`, `restore_demo_version`, `restore_demo_flag`, `restore_demo_config`, `retry_demo_job`, `simulate_failed_recovery`.
- **Target Restriction:** Restricted strictly to `DEMO_SERVICES` (`api-gateway`, `user-service`, `product-service`, `order-service`, `mock-payment-service`, `notification-service`).
- **Production Guard:** `production` environment is recommendation-only; execution returns HTTP `400`.
- **Circuit Breaker & Emergency Stop:** Two consecutive failures open the target circuit breaker; persistent `EmergencyStopState` blocks all executions.
