# Explainable Deployment Risk Engine — OpsSentinel AI

## Policy Scoring (0–100, `policy_v1`)
- **Configurable Policy Categories (not calibrated probabilities):** `0–24 Low`, `25–49 Moderate`, `50–74 High`, `75–100 Critical`.
- **Weighted Factors:**
  - Failed CI checks (`+35`)
  - Missing CI checks (`+15`, explicitly recorded in `missing_signals_json` — missing data is never treated as proof of safety)
  - Active P1/P2 incidents (`+25`)
  - Open service anomalies (`+15`)
  - Recent failed/rolled-back deployments on service (`+15`)
  - Database schema migration (`+15`)
  - Configuration change (`+10`)
  - Production environment (`+10`)
