"""Phase 14 distributed workers, retention history, and composite tenant indexes.

Revision ID: d4f8a21b9c34
Revises: c7a1f3d90e12
Create Date: 2026-12-26 22:30:00.000000
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "d4f8a21b9c34"
down_revision = "c7a1f3d90e12"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "background_jobs",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=True),
        sa.Column("job_type", sa.String(length=64), nullable=False),
        sa.Column("idempotency_key", sa.String(length=128), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("progress_pct", sa.Integer(), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("max_attempts", sa.Integer(), nullable=False),
        sa.Column("timeout_seconds", sa.Integer(), nullable=False),
        sa.Column("payload_json", sa.Text(), nullable=False),
        sa.Column("result_json", sa.Text(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("worker_id", sa.String(length=120), nullable=True),
        sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("next_retry_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_background_jobs_organization_id", "background_jobs", ["organization_id"])
    op.create_index("ix_background_jobs_job_type", "background_jobs", ["job_type"])
    op.create_index("ix_background_jobs_status", "background_jobs", ["status"])
    op.create_index("ix_bg_jobs_org_status", "background_jobs", ["organization_id", "status", "created_at"])
    op.create_index("ix_bg_jobs_idempotency", "background_jobs", ["organization_id", "job_type", "idempotency_key"])

    op.create_table(
        "worker_heartbeats",
        sa.Column("worker_id", sa.String(length=120), nullable=False),
        sa.Column("hostname", sa.String(length=120), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("active_job_id", sa.String(length=36), nullable=True),
        sa.Column("processed_count", sa.Integer(), nullable=False),
        sa.Column("failed_count", sa.Integer(), nullable=False),
        sa.Column("last_heartbeat_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("worker_id"),
    )

    op.create_table(
        "retention_execution_history",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=True),
        sa.Column("policy_name", sa.String(length=64), nullable=False),
        sa.Column("records_deleted", sa.Integer(), nullable=False),
        sa.Column("duration_ms", sa.Float(), nullable=False),
        sa.Column("executed_by", sa.String(length=120), nullable=False),
        sa.Column("executed_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_retention_execution_history_organization_id", "retention_execution_history", ["organization_id"])
    op.create_index("ix_retention_org_executed", "retention_execution_history", ["organization_id", "executed_at"])

    # Composite tenant-scoped indexes on hot query paths
    op.create_index("ix_metrics_org_svc_metric_ts", "metrics", ["organization_id", "service_name", "metric_name", "recorded_at"])
    op.create_index("ix_logs_org_svc_level_ts", "logs", ["organization_id", "service_name", "level", "created_at"])
    op.create_index("ix_spans_org_trace_ts", "trace_spans", ["organization_id", "trace_id", "started_at"])
    op.create_index("ix_anomalies_org_svc_ts", "anomalies", ["organization_id", "service_name", "detected_at"])
    op.create_index("ix_incidents_org_status_ts", "incidents", ["organization_id", "status", "detected_at"])


def downgrade() -> None:
    op.drop_index("ix_incidents_org_status_ts", table_name="incidents")
    op.drop_index("ix_anomalies_org_svc_ts", table_name="anomalies")
    op.drop_index("ix_spans_org_trace_ts", table_name="trace_spans")
    op.drop_index("ix_logs_org_svc_level_ts", table_name="logs")
    op.drop_index("ix_metrics_org_svc_metric_ts", table_name="metrics")

    op.drop_index("ix_retention_org_executed", table_name="retention_execution_history")
    op.drop_index("ix_retention_execution_history_organization_id", table_name="retention_execution_history")
    op.drop_table("retention_execution_history")
    op.drop_table("worker_heartbeats")
    op.drop_index("ix_bg_jobs_idempotency", table_name="background_jobs")
    op.drop_index("ix_bg_jobs_org_status", table_name="background_jobs")
    op.drop_index("ix_background_jobs_status", table_name="background_jobs")
    op.drop_index("ix_background_jobs_job_type", table_name="background_jobs")
    op.drop_index("ix_background_jobs_organization_id", table_name="background_jobs")
    op.drop_table("background_jobs")
