# Flaky Test Detection — OpsSentinel AI

- Evaluates tests with at least `min_samples` (default `3`) `passed`/`failed` executions.
- **Consistent Failures Excluded:** Tests with `0` passes or `0` failures are NOT classified as flaky.
- **Transition-Based Scoring:** Computes `flakiness_score = transitions / (executions - 1)` and `reliability_score = (passes / executions) * (1 - 0.5 * flakiness_score)`. Never auto-ignores unstable tests.
