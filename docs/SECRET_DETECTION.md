# Secret Detection — OpsSentinel AI

- Detects AWS Access Key IDs (`AKIA...`), GitHub tokens (`ghp_...`), PEM private keys, and hardcoded credential assignments.
- **Always Redacted:** Matched secrets are truncated to a 4-char prefix + `...[REDACTED]` before persistence or API response.
- **Deduplication:** SHA-256 fingerprinting over `(category, title, file_path, line_number)` increments `occurrence_count` on repeated scans.
