# API Documentation — OpsSentinel AI

All APIs are versioned under `/api/v1`. Interactive OpenAPI (Swagger) docs are served at `/docs` and ReDoc at `/redoc` when the backend is running.

## Phase 1 Endpoints
- `GET /api/v1/health` — Liveness & readiness check
- `POST /api/v1/auth/register` — Register a new user
- `POST /api/v1/auth/login` — Obtain access & refresh tokens
- `POST /api/v1/auth/refresh` — Rotate refresh token
- `POST /api/v1/auth/logout` — Revoke current session
- `GET /api/v1/auth/me` — Current user profile
- `POST /api/v1/organizations` — Create organization
- `GET /api/v1/organizations` — List user's organizations
- `POST /api/v1/organizations/{org_id}/members` — Invite/add member with role
- `GET /api/v1/organizations/{org_id}/services` — List services (tenant-isolated)
- `POST /api/v1/organizations/{org_id}/services` — Register service
- `POST /api/v1/organizations/{org_id}/monitoring-targets` — Register monitoring target (SSRF-validated)
- `POST /api/v1/organizations/{org_id}/monitoring-targets/{target_id}/check` — Run health check
- `GET /api/v1/organizations/{org_id}/audit-logs` — View organization audit logs
