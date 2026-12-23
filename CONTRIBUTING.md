# Contributing — OpsSentinel AI

## Branching Strategy
- `main`: Stable, verified releases only (protected, CI must pass).
- `develop`: Integration branch for verified feature phases.
- `feature/<module-name>`: Feature branches for major modules.

## Commit Convention
Use clear, descriptive commit messages (e.g., `feat(auth): implement JWT rotation and 10-role RBAC`, `test(rbac): add tenant isolation regression suite`).

## Never Commit
- `.env` files, API keys, passwords, private certificates, or raw large datasets.
