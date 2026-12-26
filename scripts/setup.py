"""One-command local environment setup & dependency check for OpsSentinel AI."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    print("OpsSentinel AI Local Setup Check")
    print("=" * 40)
    print(f"Python: {sys.version.split()[0]}")
    print(f"Node:   {shutil.which('node') or 'not found'}")
    print(f"npm:    {shutil.which('npm') or 'not found'}")
    print(f"Docker: {shutil.which('docker') or 'not installed (CI handles Docker verification)'}")

    env_file = ROOT / ".env"
    env_example = ROOT / ".env.example"
    if not env_file.exists() and env_example.exists():
        shutil.copy(env_example, env_file)
        print("Created .env from .env.example (update SECRET_KEY before production use).")
    else:
        print(".env already present or .env.example missing.")

    backend_venv_alembic = ROOT / "backend" / ".venv" / "Scripts" / "alembic.exe"
    if not backend_venv_alembic.exists():
        backend_venv_alembic = ROOT / "backend" / ".venv" / "bin" / "alembic"

    if backend_venv_alembic.exists():
        print("Running Alembic upgrade head on local database...")
        subprocess.run([str(backend_venv_alembic), "upgrade", "head"], cwd=ROOT / "backend", check=True)
        print("Database schema is up to date.")
    else:
        print("Backend virtualenv not found; create backend/.venv and install requirements.txt.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
