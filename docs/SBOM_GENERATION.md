# SBOM Generation — OpsSentinel AI

- Generates **CycloneDX 1.5** (`bomFormat: CycloneDX`, `purl`) and **SPDX 2.3** (`spdxVersion: SPDX-2.3`) documents from `backend/requirements.txt` (PyPI) and `frontend/package.json` (npm).
- Persists historical SBOM snapshots in `sbom_documents` linked to `organization_id`, `repository_id`, and `commit_sha`.
