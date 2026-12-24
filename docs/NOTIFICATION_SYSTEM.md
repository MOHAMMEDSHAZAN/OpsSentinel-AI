# Enterprise Notification System — OpsSentinel AI

- Supports `in_app` and SSRF-validated `webhook`/`slack`/`teams` channels (`validate_monitoring_url` blocks metadata & private IPs).
- Deduplicates notifications by `(organization_id, category, title)` SHA-256 fingerprint within cooldown (`occurrence_count` incremented).
