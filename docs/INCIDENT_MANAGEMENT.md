# Incident Management & Correlation — OpsSentinel AI

## Alert Correlation (`backend/app/incidents/correlation.py`)
1. **Fingerprinting & Deduplication:** Alerts are fingerprinted by `(organization_id, service_name, category)`. Repeated alerts within `correlation_window_minutes` increment `occurrence_count` instead of creating duplicate alerts.
2. **Graph-Based Grouping:** Alerts on dependency-connected services (checked via BFS over `ServiceDependency`) within the temporal window are correlated into a single incident. Unrelated concurrent failures on disconnected services remain separate incidents.

## Incident Lifecycle State Machine
- Valid states: `Detected` → `Acknowledged` → `Investigating` → `Mitigating` → `Resolved` → `Closed` (with reopening `Resolved`/`Closed` → `Investigating`).
- Invalid transitions (e.g. `Acknowledged` → `Detected`) return HTTP `400`.

## Reliability Analytics
- **MTTD:** `detected_at - fault_onset_at` (when onset is known, e.g., controlled fault injection)
- **MTTA:** `acknowledged_at - detected_at`
- **MTTR:** `resolved_at - detected_at`
- **Alert Deduplication Rate:** `(total_occurrences - unique_alerts) / total_occurrences`
