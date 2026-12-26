# Test Reliability & JUnit Ingestion — OpsSentinel AI

- **XXE & DoS Protection:** Parses JUnit XML using `defusedxml.ElementTree` with a `2 MiB` payload limit, rejecting `<!DOCTYPE>`/`<!ENTITY>` external entity attacks and malformed XML (`400 Bad Request`).
- **Secret Redaction:** Failure messages pass through `redact_sensitive_text()` before database storage.
- **Regression Analysis:** Identifies newly introduced failures (passed in prior runs, failed in latest run) and slow tests (`>= 1.0s`).
