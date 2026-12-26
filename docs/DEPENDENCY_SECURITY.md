# Dependency Security — OpsSentinel AI

- Uses `pip-audit` (via `sys.executable -m pip_audit -r ... -f json`) with a `30s` subprocess timeout.
- Captures `vulnerability_id`, `package_name`, `installed_version`, and `fixed_version` when reported by the advisory database without inventing missing fields.
