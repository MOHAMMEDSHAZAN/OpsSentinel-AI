# Backup, Restore & Disaster Recovery Guide (Phase 14)

## SQLite Backup & Checksum Verification (`scripts/backup_and_restore.py`)
- Uses `sqlite3.Connection.backup` for consistent online snapshots, computes SHA-256 checksums, and validates restoration into an isolated temporary DB (`PRAGMA integrity_check == 'ok'`).
- Verified in `test_backup_and_isolated_restore_integrity` (`backend/tests/test_phase14_production.py`).

## PostgreSQL 16 Backup & Restore (`scripts/backup_postgres.sh`)
```bash
pg_dump "$DATABASE_URL" --format=custom --file="opssentinel_$(date +%Y%m%d_%H%M%S).dump"
pg_restore --dbname="$TARGET_RESTORE_DB_URL" --clean --if-exists opssentinel_*.dump
```
- **Security:** Never store unencrypted production dumps in Git; restrict backup storage permissions (`chmod 600`).
- **RTO / RPO Note:** No production RTO/RPO SLA is claimed beyond local isolated restore verification.
