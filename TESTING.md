# Testing & Quality Assurance — OpsSentinel AI

## Test Suites
- **Backend (`pytest`):** Unit, API integration, database, authentication, RBAC, and multi-tenant isolation tests.
- **Frontend (`vitest`):** Component and UI state tests.
- **Target:** >= 80% meaningful backend test coverage on core modules (actual coverage always reported).

## Running Tests

### Backend
```bash
cd backend
pytest --cov=app --cov-report=term-missing
```

### Frontend
```bash
cd frontend
npm test
```
