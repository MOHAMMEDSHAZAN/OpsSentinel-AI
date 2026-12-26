## Summary
Describe the changes and operational problem addressed.

## Verification Checklist
- [ ] `ruff check app tests ../scripts` passes with 0 errors
- [ ] `pytest --cov=app --cov-report=term-missing` passes
- [ ] `npm run build` and `npm test -- --run` pass
- [ ] Multi-tenant RBAC, SSRF, and secret-redaction boundaries preserved
- [ ] No `.env`, credentials, or local `.db` files committed
