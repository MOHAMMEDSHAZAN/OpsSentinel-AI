"""Reproducible database backup, SHA-256 integrity verification, and isolated restore test."""

from __future__ import annotations

import hashlib
import shutil
import sqlite3
import tempfile
import time
from contextlib import closing
from pathlib import Path


def backup_sqlite_with_checksum(source_db: Path, backup_dir: Path) -> tuple[Path, str, float]:
    """Create a consistent SQLite backup using sqlite3.Connection.backup and compute SHA-256."""
    backup_dir.mkdir(parents=True, exist_ok=True)
    dest = backup_dir / f"{source_db.stem}_backup.db"
    t0 = time.perf_counter()
    with closing(sqlite3.connect(str(source_db))) as src, closing(sqlite3.connect(str(dest))) as dst:
        src.backup(dst)
    elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
    digest = hashlib.sha256(dest.read_bytes()).hexdigest()
    return dest, digest, elapsed_ms


def verify_restore_isolated(backup_file: Path, expected_sha256: str) -> dict:
    """Verify backup checksum and restore into an isolated temporary database."""
    actual_sha256 = hashlib.sha256(backup_file.read_bytes()).hexdigest()
    if actual_sha256 != expected_sha256:
        raise ValueError("Backup integrity check failed: SHA-256 mismatch.")

    t0 = time.perf_counter()
    with tempfile.TemporaryDirectory() as tmpdir:
        restored = Path(tmpdir) / "restored_verify.db"
        shutil.copy2(backup_file, restored)
        with closing(sqlite3.connect(str(restored))) as conn:
            tables = [
                row[0]
                for row in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
                ).fetchall()
            ]
            integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
    elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
    return {
        "integrity_check": integrity,
        "tables_restored": len(tables),
        "restore_ms": elapsed_ms,
        "sha256_verified": True,
    }


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    sample_db = root / "backend" / "opssentinel.db"
    if not sample_db.exists():
        print("No local opssentinel.db found; run Alembic or backend tests first.")
    else:
        with tempfile.TemporaryDirectory() as tmp:
            bfile, sha, b_ms = backup_sqlite_with_checksum(sample_db, Path(tmp))
            res = verify_restore_isolated(bfile, sha)
            print({"backup_ms": b_ms, "sha256": sha[:16], **res})
