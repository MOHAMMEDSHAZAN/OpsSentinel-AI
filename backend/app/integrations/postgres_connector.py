"""Authorized read-only PostgreSQL observability collector (aggregate stats only)."""

from __future__ import annotations

import time
from datetime import UTC, datetime

from sqlalchemy import create_engine, text


def collect_postgresql_health(dsn: str, *, timeout_seconds: int = 3) -> dict:
    """Collect read-only aggregate PostgreSQL statistics without exposing SQL parameters or rows."""
    if not dsn.startswith(("postgresql://", "postgresql+psycopg://")):
        return {
            "status": "unavailable",
            "detail": "PostgreSQL DSN must start with postgresql:// or postgresql+psycopg://.",
            "checked_at": datetime.now(UTC).isoformat(),
            "metrics": None,
        }

    t0 = time.perf_counter()
    engine = None
    try:
        engine = create_engine(
            dsn,
            pool_pre_ping=True,
            connect_args={"connect_timeout": timeout_seconds},
        )
        with engine.connect() as conn:
            conn.execute(text(f"SET LOCAL statement_timeout = {timeout_seconds * 1000}"))
            conn_row = conn.execute(
                text(
                    """
                    SELECT
                        COUNT(*) FILTER (WHERE state = 'active') AS active_connections,
                        COUNT(*) FILTER (WHERE state = 'idle') AS idle_connections,
                        COUNT(*) FILTER (
                            WHERE state = 'active' AND NOW() - query_start > INTERVAL '5 seconds'
                        ) AS long_running_queries,
                        (SELECT setting::int FROM pg_settings WHERE name = 'max_connections') AS max_connections
                    FROM pg_stat_activity
                    WHERE datname = current_database()
                    """
                )
            ).mappings().first()

            db_row = conn.execute(
                text(
                    """
                    SELECT
                        pg_database_size(current_database()) AS db_size_bytes,
                        xact_commit,
                        xact_rollback,
                        blks_hit,
                        blks_read
                    FROM pg_stat_database
                    WHERE datname = current_database()
                    """
                )
            ).mappings().first()

            lock_count = conn.execute(
                text("SELECT COUNT(*) FROM pg_locks WHERE NOT granted")
            ).scalar() or 0

            pg_stat_stmt_available = False
            slow_query_count = 0
            try:
                slow_query_count = int(
                    conn.execute(
                        text("SELECT COUNT(*) FROM pg_stat_statements WHERE mean_exec_time > 200")
                    ).scalar()
                    or 0
                )
                pg_stat_stmt_available = True
            except Exception:
                pg_stat_stmt_available = False

        latency_ms = round((time.perf_counter() - t0) * 1000, 2)
        active = int(conn_row["active_connections"]) if conn_row else 0
        idle = int(conn_row["idle_connections"]) if conn_row else 0
        max_conn = int(conn_row["max_connections"]) if conn_row and conn_row["max_connections"] else 100
        saturation_pct = round(((active + idle) / max(max_conn, 1)) * 100, 2)

        hits = int(db_row["blks_hit"]) if db_row else 0
        reads = int(db_row["blks_read"]) if db_row else 0
        cache_hit_ratio = round((hits / max(hits + reads, 1)) * 100, 2)

        return {
            "status": "connected",
            "latency_ms": latency_ms,
            "detail": "Read-only PostgreSQL aggregate telemetry collected.",
            "checked_at": datetime.now(UTC).isoformat(),
            "metrics": {
                "active_connections": active,
                "idle_connections": idle,
                "max_connections": max_conn,
                "connection_saturation_pct": saturation_pct,
                "long_running_queries": int(conn_row["long_running_queries"]) if conn_row else 0,
                "ungranted_locks": int(lock_count),
                "database_size_mb": round((int(db_row["db_size_bytes"]) if db_row else 0) / (1024 * 1024), 2),
                "xact_commit": int(db_row["xact_commit"]) if db_row else 0,
                "xact_rollback": int(db_row["xact_rollback"]) if db_row else 0,
                "cache_hit_ratio_pct": cache_hit_ratio,
                "pg_stat_statements_available": pg_stat_stmt_available,
                "slow_query_aggregates_gt_200ms": slow_query_count,
            },
        }
    except Exception as exc:
        return {
            "status": "unavailable",
            "latency_ms": round((time.perf_counter() - t0) * 1000, 2),
            "detail": f"PostgreSQL read-only inspection unavailable: {exc}",
            "checked_at": datetime.now(UTC).isoformat(),
            "metrics": None,
        }
    finally:
        if engine is not None:
            engine.dispose()
