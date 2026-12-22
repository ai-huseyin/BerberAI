"""Phase 11 trust policies, risk events, disputes, exemptions, and loyalty rewards/ledger.

Revision ID: 0009_phase11_trust_loyalty
Revises: 0008_phase10_payments_ledger
Create Date: 2026-12-22
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0009_phase11_trust_loyalty"
down_revision: str | Sequence[str] | None = "0008_phase10_payments_ledger"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "shop_trust_policies",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("shop_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "free_cancel_before_minutes",
            sa.SmallInteger(),
            server_default=sa.text("120"),
            nullable=False,
        ),
        sa.Column(
            "reschedule_before_minutes",
            sa.SmallInteger(),
            server_default=sa.text("120"),
            nullable=False,
        ),
        sa.Column(
            "max_reschedules_per_booking",
            sa.SmallInteger(),
            server_default=sa.text("1"),
            nullable=False,
        ),
        sa.Column(
            "late_tolerance_minutes",
            sa.SmallInteger(),
            server_default=sa.text("10"),
            nullable=False,
        ),
        sa.Column(
            "deposit_mode",
            sa.String(length=16),
            server_default=sa.text("'risk_based'"),
            nullable=False,
        ),
        sa.Column(
            "deposit_rate",
            sa.Numeric(precision=5, scale=4),
            server_default=sa.text("0.2000"),
            nullable=False,
        ),
        sa.Column(
            "risk_no_show_threshold",
            sa.SmallInteger(),
            server_default=sa.text("2"),
            nullable=False,
        ),
        sa.Column(
            "risk_trust_score_threshold",
            sa.Numeric(precision=5, scale=2),
            server_default=sa.text("70.00"),
            nullable=False,
        ),
        sa.Column(
            "risk_event_ttl_days",
            sa.SmallInteger(),
            server_default=sa.text("90"),
            nullable=False,
        ),
        sa.Column(
            "loyalty_enabled",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column(
            "loyalty_points_per_currency",
            sa.Numeric(precision=6, scale=2),
            server_default=sa.text("0.10"),
            nullable=False,
        ),
        sa.Column(
            "loyalty_point_expiry_days",
            sa.SmallInteger(),
            server_default=sa.text("365"),
            nullable=False,
        ),
        sa.Column(
            "loyalty_daily_earn_cap",
            sa.Integer(),
            server_default=sa.text("500"),
            nullable=False,
        ),
        sa.Column("updated_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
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
        sa.ForeignKeyConstraint(["shop_id"], ["shops.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["updated_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("shop_id", name="uq_shop_trust_policy_shop"),
        sa.CheckConstraint("free_cancel_before_minutes >= 0", name="stp_free_cancel_nonneg"),
        sa.CheckConstraint("reschedule_before_minutes >= 0", name="stp_reschedule_nonneg"),
        sa.CheckConstraint(
            "max_reschedules_per_booking >= 0 AND max_reschedules_per_booking <= 1",
            name="stp_max_reschedules_valid",
        ),
        sa.CheckConstraint("late_tolerance_minutes >= 0", name="stp_late_tol_nonneg"),
        sa.CheckConstraint(
            "deposit_mode IN ('never', 'risk_based', 'always')",
            name="stp_deposit_mode_valid",
        ),
        sa.CheckConstraint(
            "deposit_rate >= 0 AND deposit_rate <= 1", name="stp_deposit_rate_valid"
        ),
        sa.CheckConstraint("risk_no_show_threshold >= 1", name="stp_noshow_threshold_pos"),
        sa.CheckConstraint(
            "risk_trust_score_threshold >= 0 AND risk_trust_score_threshold <= 100",
            name="stp_trust_threshold_valid",
        ),
        sa.CheckConstraint("risk_event_ttl_days >= 1", name="stp_risk_ttl_pos"),
        sa.CheckConstraint("loyalty_points_per_currency >= 0", name="stp_loyalty_rate_nonneg"),
        sa.CheckConstraint("loyalty_point_expiry_days >= 1", name="stp_loyalty_expiry_pos"),
        sa.CheckConstraint("loyalty_daily_earn_cap >= 0", name="stp_loyalty_daily_cap_nonneg"),
    )

    op.create_table(
        "trust_risk_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("shop_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("customer_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("booking_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("event_type", sa.String(length=32), nullable=False),
        sa.Column(
            "purpose",
            sa.String(length=32),
            server_default=sa.text("'deposit_assessment'"),
            nullable=False,
        ),
        sa.Column(
            "severity_points",
            sa.Numeric(precision=5, scale=2),
            server_default=sa.text("15.00"),
            nullable=False,
        ),
        sa.Column("explanation", sa.String(length=280), nullable=False),
        sa.Column(
            "evidence_snapshot",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=True,
        ),
        sa.Column(
            "status",
            sa.String(length=24),
            server_default=sa.text("'active'"),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["booking_id"], ["bookings.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["customer_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["shop_id"], ["shops.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint(
            "event_type IN ('no_show', 'late_cancel', 'loyalty_abuse')",
            name="tre_event_type_valid",
        ),
        sa.CheckConstraint(
            "purpose IN ('deposit_assessment', 'booking_review')",
            name="tre_purpose_valid",
        ),
        sa.CheckConstraint(
            "status IN ('active', 'disputed', 'reversed', 'expired')",
            name="tre_status_valid",
        ),
        sa.CheckConstraint("severity_points >= 0", name="tre_severity_nonneg"),
    )
    op.create_index(
        "ix_tre_shop_customer_status",
        "trust_risk_events",
        ["shop_id", "customer_user_id", "status"],
    )
    op.create_index("ix_tre_booking_id", "trust_risk_events", ["booking_id"])
    op.create_index("ix_tre_expires_at", "trust_risk_events", ["expires_at"])

    op.create_table(
        "trust_disputes",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("shop_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("customer_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("risk_event_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("booking_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "status",
            sa.String(length=24),
            server_default=sa.text("'open'"),
            nullable=False,
        ),
        sa.Column("reason", sa.String(length=500), nullable=False),
        sa.Column("evidence_note", sa.String(length=500), nullable=True),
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
        sa.ForeignKeyConstraint(["booking_id"], ["bookings.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["customer_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["resolved_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["risk_event_id"], ["trust_risk_events.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["shop_id"], ["shops.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint("status IN ('open', 'upheld', 'rejected')", name="td_status_valid"),
    )
    op.create_index("ix_td_shop_status", "trust_disputes", ["shop_id", "status"])
    op.create_index("ix_td_customer", "trust_disputes", ["customer_user_id"])
    op.create_index("ix_td_risk_event", "trust_disputes", ["risk_event_id"])

    op.create_table(
        "customer_exemptions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("shop_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("customer_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "exemption_type",
            sa.String(length=32),
            server_default=sa.text("'loyal_customer'"),
            nullable=False,
        ),
        sa.Column("reason", sa.String(length=280), nullable=False),
        sa.Column(
            "is_active",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("granted_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("revoked_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["customer_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["granted_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["revoked_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["shop_id"], ["shops.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint(
            "exemption_type IN ('loyal_customer', 'vip', 'manual_waiver')",
            name="ce_type_valid",
        ),
    )
    op.create_index(
        "ix_ce_shop_customer_active",
        "customer_exemptions",
        ["shop_id", "customer_user_id", "is_active"],
    )

    with op.batch_alter_table("loyalty_transactions") as batch_op:
        batch_op.add_column(
            sa.Column("reversed_transaction_id", postgresql.UUID(as_uuid=True), nullable=True)
        )
        batch_op.add_column(sa.Column("idempotency_key", sa.String(length=128), nullable=True))
        batch_op.add_column(sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(
            sa.Column("expired_processed_at", sa.DateTime(timezone=True), nullable=True)
        )
        batch_op.drop_constraint("loyalty_tx_type", type_="check")
        batch_op.create_check_constraint(
            "loyalty_tx_type",
            "tx_type IN ('earn', 'redeem', 'expire', 'adjust', 'reverse')",
        )
        batch_op.create_foreign_key(
            "fk_loyalty_tx_reversed",
            "loyalty_transactions",
            ["reversed_transaction_id"],
            ["id"],
            ondelete="RESTRICT",
        )
        batch_op.create_index("ix_loyalty_tx_booking_id", ["booking_id"])

    op.create_table(
        "loyalty_rewards",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("shop_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.String(length=280), nullable=True),
        sa.Column("reward_type", sa.String(length=32), nullable=False),
        sa.Column("points_cost", sa.Integer(), nullable=False),
        sa.Column("service_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("discount_amount", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("discount_percent", sa.SmallInteger(), nullable=True),
        sa.Column(
            "is_active",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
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
        sa.ForeignKeyConstraint(["service_id"], ["services.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["shop_id"], ["shops.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint(
            "reward_type IN ('free_addon_service', 'discount_amount', 'discount_percent')",
            name="lr_type_valid",
        ),
        sa.CheckConstraint("points_cost > 0", name="lr_points_cost_pos"),
        sa.CheckConstraint(
            "discount_amount IS NULL OR discount_amount >= 0",
            name="lr_discount_amount_nonneg",
        ),
        sa.CheckConstraint(
            "discount_percent IS NULL OR (discount_percent >= 0 AND discount_percent <= 100)",
            name="lr_discount_percent_valid",
        ),
    )
    op.create_index("ix_lr_shop_active", "loyalty_rewards", ["shop_id", "is_active"])

    op.create_table(
        "loyalty_redemptions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("shop_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("loyalty_account_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("reward_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("booking_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("loyalty_transaction_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("points_spent", sa.Integer(), nullable=False),
        sa.Column(
            "discount_applied_amount",
            sa.Numeric(precision=12, scale=2),
            server_default=sa.text("0.00"),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.String(length=24),
            server_default=sa.text("'applied'"),
            nullable=False,
        ),
        sa.Column("reversed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["booking_id"], ["bookings.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["loyalty_account_id"], ["loyalty_accounts.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["loyalty_transaction_id"], ["loyalty_transactions.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(["reward_id"], ["loyalty_rewards.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["shop_id"], ["shops.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("booking_id", name="uq_loyalty_redemption_booking"),
        sa.CheckConstraint("points_spent > 0", name="lred_points_spent_pos"),
        sa.CheckConstraint("discount_applied_amount >= 0", name="lred_discount_nonneg"),
        sa.CheckConstraint(
            "status IN ('applied', 'consumed', 'reversed')",
            name="lred_status_valid",
        ),
    )
    op.create_index(
        "ix_lred_shop_account",
        "loyalty_redemptions",
        ["shop_id", "loyalty_account_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_lred_shop_account", table_name="loyalty_redemptions")
    op.drop_table("loyalty_redemptions")
    op.drop_index("ix_lr_shop_active", table_name="loyalty_rewards")
    op.drop_table("loyalty_rewards")

    with op.batch_alter_table("loyalty_transactions") as batch_op:
        batch_op.drop_index("ix_loyalty_tx_booking_id")
        batch_op.drop_constraint("fk_loyalty_tx_reversed", type_="foreignkey")
        batch_op.drop_constraint("loyalty_tx_type", type_="check")
        batch_op.create_check_constraint(
            "loyalty_tx_type",
            "tx_type IN ('earn', 'redeem', 'expire', 'adjust')",
        )
        batch_op.drop_column("expired_processed_at")
        batch_op.drop_column("expires_at")
        batch_op.drop_column("idempotency_key")
        batch_op.drop_column("reversed_transaction_id")

    op.drop_index("ix_ce_shop_customer_active", table_name="customer_exemptions")
    op.drop_table("customer_exemptions")
    op.drop_index("ix_td_risk_event", table_name="trust_disputes")
    op.drop_index("ix_td_customer", table_name="trust_disputes")
    op.drop_index("ix_td_shop_status", table_name="trust_disputes")
    op.drop_table("trust_disputes")
    op.drop_index("ix_tre_expires_at", table_name="trust_risk_events")
    op.drop_index("ix_tre_booking_id", table_name="trust_risk_events")
    op.drop_index("ix_tre_shop_customer_status", table_name="trust_risk_events")
    op.drop_table("trust_risk_events")
    op.drop_table("shop_trust_policies")
