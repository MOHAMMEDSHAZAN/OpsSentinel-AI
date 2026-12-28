# Midnight Signal — OpsSentinel AI visual refresh

The refresh takes general inspiration from modern dark AI-oriented technology websites: luminous
blue accents, near-black surfaces, clean display type and restrained geometric detail. The design
and workflow illustration are original; no commercial theme source, typography files, illustrations,
logos or screenshots have been copied. The previous OpsSentinel screenshot remains labeled historical.

## Scope

- Original public landing page, capabilities, conceptual reliability workflow and calls to action.
- Login and registration share themed forms, buttons and error presentation.
- All protected routes inherit the shared workspace shell, page heading and card styles,
  themed tables and inputs, chart labels, navigation, and light/dark palette.
- Existing routes, APIs, authorization, demo provisioning, charts and data-processing logic are retained.
- Mobile navigation and responsive grids remain in the original app; transitions respect reduced-motion preference.

## Running the actual application

Follow [the complete user guide](COMPLETE_USER_GUIDE.md) to start the FastAPI backend, worker,
and React frontend. Open http://127.0.0.1:5173 after local startup. For a public demo, use
[the public hosting guide](PUBLIC_DEMO_GUIDE.md); a configured hosting service and backend
are required. A static marketing preview is not a working hosted full-stack deployment.

## Verification

Run `npm ci`, `npm run build`, and `npm test -- --run` in `frontend/`. The existing
GitHub Actions workflow also verifies backend, database, container and security checks.
Browser checks should cover dark/light themes, page navigation, login, registration, public demo,
core workflows, and desktop/mobile views. Record actual outcomes separately rather than assuming
all page interactions have been browser-tested from a global style change.
