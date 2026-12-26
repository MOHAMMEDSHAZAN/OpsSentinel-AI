"""Phase 13 integration configs, check history, and deployment anomaly correlations.

Revision ID: c7a1f3d90e12
Revises: 218647d2b2b0
Create Date: 2026-12-26 22:00:00.000000
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "c7a1f3d90e12"
down_revision = "218647d2b2b0"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "integration_configs",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("provider", sa.String(length=64), nullable=False),
        sa.Column("display_name", sa.String(length=120), nullable=False),
        sa.Column("mode", sa.String(length=32), nullable=False),
        sa.Column("endpoint_url", sa.String(length=512), nullable=True),
        sa.Column("config_json", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("permissions_summary", sa.String(length=256), nullable=False),
        sa.Column("last_checked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_latency_ms", sa.Float(), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "provider", name="uq_org_integration_provider"),
    )
    op.create_index("ix_integration_configs_organization_id", "integration_configs", ["organization_id"])
    op.create_index("ix_integration_configs_provider", "integration_configs", ["provider"])

    op.create_table(
        "integration_check_history",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("integration_id", sa.String(length=36), nullable=False),
        sa.Column("provider", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("latency_ms", sa.Float(), nullable=True),
        sa.Column("detail", sa.Text(), nullable=False),
        sa.Column("checked_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["integration_id"], ["integration_configs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_integration_check_history_organization_id", "integration_check_history", ["organization_id"])
    op.create_index("ix_integration_check_history_integration_id", "integration_check_history", ["integration_id"])
    op.create_index("ix_int_check_org_checked", "integration_check_history", ["organization_id", "checked_at"])

    op.create_table(
        "deployment_anomaly_correlations",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("deployment_id", sa.String(length=36), nullable=False),
        sa.Column("incident_id", sa.String(length=36), nullable=True),
        sa.Column("service_name", sa.String(length=120), nullable=False),
        sa.Column("correlation_score", sa.Float(), nullable=False),
        sa.Column("minutes_after_deploy", sa.Float(), nullable=False),
        sa.Column("evidence_summary", sa.Text(), nullable=False),
        sa.Column("is_temporal_correlation_only", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["deployment_id"], ["deployments.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["incident_id"], ["incidents.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_deployment_anomaly_correlations_organization_id",
        "deployment_anomaly_correlations",
        ["organization_id"],
    )
    op.create_index(
        "ix_deployment_anomaly_correlations_deployment_id",
        "deployment_anomaly_correlations",
        ["deployment_id"],
    )
    op.create_index(
        "ix_deployment_anomaly_correlations_incident_id",
        "deployment_anomaly_correlations",
        ["incident_id"],
    )
    op.create_index(
        "ix_deployment_anomaly_correlations_service_name",
        "deployment_anomaly_correlations",
        ["service_name"],
    )
    op.create_index(
        "ix_dep_corr_org_created",
        "deployment_anomaly_correlations",
        ["organization_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_dep_corr_org_created", table_name="deployment_anomaly_correlations")
    op.drop_index("ix_deployment_anomaly_correlations_service_name", table_name="deployment_anomaly_correlations")
    op.drop_index("ix_deployment_anomaly_correlations_incident_id", table_name="deployment_anomaly_correlations")
    op.drop_index("ix_deployment_anomaly_correlations_deployment_id", table_name="deployment_anomaly_correlations")
    op.drop_index("ix_deployment_anomaly_correlations_organization_id", table_name="deployment_anomaly_correlations")
    op.drop_table("deployment_anomaly_correlations")

    op.drop_index("ix_int_check_org_checked", table_name="integration_check_history")
    op.drop_index("ix_integration_check_history_integration_id", table_name="integration_check_history")
    op.drop_index("ix_integration_check_history_organization_id", table_name="integration_check_history")
    op.drop_table("integration_check_history")

    op.drop_index("ix_integration_configs_provider", table_name="integration_configs")
    op.drop_index("ix_integration_configs_organization_id", table_name="integration_configs")
    op.drop_table("integration_configs")
