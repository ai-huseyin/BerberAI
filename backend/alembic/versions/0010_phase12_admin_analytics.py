"""Phase 12 admin permission roles, audit reason, versioned plans, reconciliation, support, abuse, metrics, exports.

Revision ID: 0010_phase12_admin_analytics
Revises: 0009_phase11_trust_loyalty
Create Date: 2026-12-22
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0010_phase12_admin_analytics"
down_revision: str | Sequence[str] | None = "0009_phase11_trust_loyalty"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("audit_logs", sa.Column("reason", sa.String(length=500), nullable=True))

    op.drop_constraint("platform_role_name", "platform_roles", type_="check")
    op.create_check_constraint(
        "platform_role_name",
        "platform_roles",
        "role IN ('platform_owner', 'platform_admin', 'finance', 'moderation', 'moderator', 'support')",
    )

    op.create_table(
        "platform_plan_versions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("plan_code", sa.String(length=48), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("commission_rate", sa.Numeric(precision=5, scale=4), nullable=False),
        sa.Column("monthly_subscription_fee", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column(
            "currency", sa.String(length=3), server_default=sa.text("'TRY'"), nullable=False
        ),
        sa.Column("effective_from", sa.DateTime(timezone=True), nullable=False),
        sa.Column("effective_to", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False
        ),
        sa.Column("change_reason", sa.String(length=500), nullable=False),
        sa.Column("created_by_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint("version >= 1", name="plan_version_positive"),
        sa.CheckConstraint(
            "commission_rate >= 0 AND commission_rate <= 1", name="plan_commission_rate_range"
        ),
        sa.CheckConstraint("monthly_subscription_fee >= 0", name="plan_subscription_fee_nonneg"),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("plan_code", "version", name="uq_platform_plan_code_version"),
    )
    op.create_index(
        "ix_platform_plan_versions_code_active",
        "platform_plan_versions",
        ["plan_code", "is_active"],
        unique=False,
    )

    op.create_table(
        "reconciliation_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("psp_provider", sa.String(length=32), nullable=False),
        sa.Column("shop_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("period_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("period_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("psp_total_gross", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column(
            "internal_payment_total_gross", sa.Numeric(precision=12, scale=2), nullable=False
        ),
        sa.Column("internal_ledger_net_total", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("psp_discrepancy_count", sa.Integer(), nullable=False),
        sa.Column("ledger_discrepancy_count", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("triggered_by_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('completed', 'has_discrepancies', 'resolved')",
            name="reconciliation_run_status_valid",
        ),
        sa.ForeignKeyConstraint(["shop_id"], ["shops.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["triggered_by_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_reconciliation_runs_period",
        "reconciliation_runs",
        ["period_start", "period_end"],
        unique=False,
    )

    op.create_table(
        "reconciliation_discrepancies",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("discrepancy_scope", sa.String(length=32), nullable=False),
        sa.Column("discrepancy_type", sa.String(length=64), nullable=False),
        sa.Column("reference_id", sa.String(length=128), nullable=False),
        sa.Column("expected_amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("actual_amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("delta_amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column(
            "currency", sa.String(length=3), server_default=sa.text("'TRY'"), nullable=False
        ),
        sa.Column("details", sa.String(length=500), nullable=False),
        sa.Column(
            "status", sa.String(length=24), server_default=sa.text("'open'"), nullable=False
        ),
        sa.Column("resolution_note", sa.String(length=500), nullable=True),
        sa.Column("resolved_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "discrepancy_scope IN ('psp_reconciliation', 'internal_ledger')",
            name="reconciliation_scope_valid",
        ),
        sa.CheckConstraint(
            "status IN ('open', 'resolved', 'dismissed')",
            name="reconciliation_discrepancy_status_valid",
        ),
        sa.ForeignKeyConstraint(["resolved_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["run_id"], ["reconciliation_runs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_reconciliation_discrepancies_run",
        "reconciliation_discrepancies",
        ["run_id", "discrepancy_scope"],
        unique=False,
    )

    op.create_table(
        "support_tickets",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("requester_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("shop_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("category", sa.String(length=32), nullable=False),
        sa.Column("subject", sa.String(length=160), nullable=False),
        sa.Column("description", sa.String(length=1000), nullable=False),
        sa.Column(
            "status", sa.String(length=24), server_default=sa.text("'open'"), nullable=False
        ),
        sa.Column("assigned_to_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("resolution_note", sa.String(length=500), nullable=True),
        sa.Column("resolved_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "category IN ('booking_issue', 'payment_issue', 'account_appeal', 'shop_support', 'other')",
            name="support_ticket_category_valid",
        ),
        sa.CheckConstraint(
            "status IN ('open', 'in_progress', 'resolved', 'rejected')",
            name="support_ticket_status_valid",
        ),
        sa.ForeignKeyConstraint(["assigned_to_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["requester_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["resolved_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["shop_id"], ["shops.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_support_tickets_status_created",
        "support_tickets",
        ["status", "created_at"],
        unique=False,
    )

    op.create_table(
        "abuse_cases",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("subject_type", sa.String(length=16), nullable=False),
        sa.Column("subject_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("signal_type", sa.String(length=64), nullable=False),
        sa.Column("severity", sa.String(length=16), nullable=False),
        sa.Column("evidence", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column(
            "status", sa.String(length=24), server_default=sa.text("'open'"), nullable=False
        ),
        sa.Column("resolution_note", sa.String(length=500), nullable=True),
        sa.Column("resolved_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint("subject_type IN ('shop', 'user')", name="abuse_subject_type_valid"),
        sa.CheckConstraint(
            "severity IN ('low', 'medium', 'high', 'critical')", name="abuse_severity_valid"
        ),
        sa.CheckConstraint(
            "status IN ('open', 'under_review', 'action_taken', 'dismissed')",
            name="abuse_status_valid",
        ),
        sa.ForeignKeyConstraint(["resolved_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_abuse_cases_status_severity",
        "abuse_cases",
        ["status", "severity"],
        unique=False,
    )

    op.create_table(
        "shop_daily_metrics",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("shop_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("metric_date", sa.Date(), nullable=False),
        sa.Column("completed_bookings", sa.Integer(), nullable=False),
        sa.Column("cancelled_bookings", sa.Integer(), nullable=False),
        sa.Column("no_show_bookings", sa.Integer(), nullable=False),
        sa.Column("gross_revenue", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column(
            "currency", sa.String(length=3), server_default=sa.text("'TRY'"), nullable=False
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["shop_id"], ["shops.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("shop_id", "metric_date", name="uq_shop_daily_metric"),
    )
    op.create_index(
        "ix_shop_daily_metrics_shop_date",
        "shop_daily_metrics",
        ["shop_id", "metric_date"],
        unique=False,
    )

    op.create_table(
        "export_jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("requested_by_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("shop_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("export_type", sa.String(length=32), nullable=False),
        sa.Column("row_count", sa.Integer(), nullable=False),
        sa.Column("csv_content", sa.Text(), nullable=False),
        sa.Column("reason", sa.String(length=500), nullable=False),
        sa.Column("correlation_id", sa.String(length=128), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("downloaded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "export_type IN ('bookings', 'reconciliation', 'audit_logs', 'shop_analytics')",
            name="export_job_type_valid",
        ),
        sa.ForeignKeyConstraint(["requested_by_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["shop_id"], ["shops.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_export_jobs_requester_created",
        "export_jobs",
        ["requested_by_user_id", "created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_export_jobs_requester_created", table_name="export_jobs")
    op.drop_table("export_jobs")
    op.drop_index("ix_shop_daily_metrics_shop_date", table_name="shop_daily_metrics")
    op.drop_table("shop_daily_metrics")
    op.drop_index("ix_abuse_cases_status_severity", table_name="abuse_cases")
    op.drop_table("abuse_cases")
    op.drop_index("ix_support_tickets_status_created", table_name="support_tickets")
    op.drop_table("support_tickets")
    op.drop_index("ix_reconciliation_discrepancies_run", table_name="reconciliation_discrepancies")
    op.drop_table("reconciliation_discrepancies")
    op.drop_index("ix_reconciliation_runs_period", table_name="reconciliation_runs")
    op.drop_table("reconciliation_runs")
    op.drop_index("ix_platform_plan_versions_code_active", table_name="platform_plan_versions")
    op.drop_table("platform_plan_versions")

    op.drop_constraint("platform_role_name", "platform_roles", type_="check")
    op.create_check_constraint(
        "platform_role_name",
        "platform_roles",
        "role IN ('platform_admin', 'moderator', 'support')",
    )
    op.drop_column("audit_logs", "reason")
