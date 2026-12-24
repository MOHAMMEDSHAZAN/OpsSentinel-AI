#!/usr/bin/env bash
# Safe PostgreSQL backup and disposable restore verification helper for OpsSentinel AI.
# Never run restore against a live production database.
set -euo pipefail

ACTION="${1:-help}"
BACKUP_DIR="${BACKUP_DIR:-./backups}"
TIMESTAMP="$(date -u +%Y%m%dT%H%M%SZ)"
BACKUP_FILE="${BACKUP_DIR}/opssentinel_${TIMESTAMP}.dump"

case "$ACTION" in
  backup)
    : "${PGHOST:?Set PGHOST}"
    : "${PGUSER:?Set PGUSER}"
    : "${PGDATABASE:?Set PGDATABASE}"
    mkdir -p "$BACKUP_DIR"
    pg_dump -Fc --no-owner --no-acl -h "$PGHOST" -U "$PGUSER" -d "$PGDATABASE" -f "$BACKUP_FILE"
    sha256sum "$BACKUP_FILE" > "${BACKUP_FILE}.sha256"
    echo "Backup created: $BACKUP_FILE"
    ;;
  verify-restore)
    TARGET_DUMP="${2:?Provide path to .dump file}"
    TEST_DB="${3:-opssentinel_restore_verify}"
    : "${PGHOST:?Set PGHOST}"
    : "${PGUSER:?Set PGUSER}"
    if [[ "$TEST_DB" == "opssentinel" || "$TEST_DB" == "production" ]]; then
      echo "Refusing to restore onto protected database name: $TEST_DB" >&2
      exit 1
    fi
    sha256sum -c "${TARGET_DUMP}.sha256"
    dropdb --if-exists -h "$PGHOST" -U "$PGUSER" "$TEST_DB"
    createdb -h "$PGHOST" -U "$PGUSER" "$TEST_DB"
    pg_restore --no-owner --no-acl -h "$PGHOST" -U "$PGUSER" -d "$TEST_DB" "$TARGET_DUMP"
    psql -h "$PGHOST" -U "$PGUSER" -d "$TEST_DB" -c "SELECT count(*) AS table_count FROM information_schema.tables WHERE table_schema='public';"
    echo "Restore verification succeeded on disposable database: $TEST_DB"
    ;;
  *)
    echo "Usage: $0 {backup|verify-restore <dump_file> [disposable_db_name]}"
    ;;
esac
