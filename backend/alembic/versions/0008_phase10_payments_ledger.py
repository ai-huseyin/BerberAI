"""Phase 10 payments, cash state machine, chargebacks, payouts, onboarding, and ledger updates.

Revision ID: 0008_phase10_payments_ledger
Revises: 0007_phase09_notifications_waitlist
Create Date: 2026-12-22
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0008_phase10_payments_ledger"
down_revision: str | Sequence[str] | None = "0007_phase09_notifications_waitlist"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "payments",
        sa.Column("staff_profile_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.add_column(
        "payments",
        sa.Column(
            "payment_kind",
            sa.String(length=16),
            server_default=sa.text("'deposit'"),
            nullable=False,
        ),
    )
    op.add_column(
        "payments",
        sa.Column(
            "business_model_snapshot",
            sa.String(length=24),
            server_default=sa.text("'single_cashier'"),
            nullable=False,
        ),
    )
    op.add_column(
        "payments",
        sa.Column(
            "psp_fee_amount",
            sa.Numeric(precision=12, scale=2),
            server_default=sa.text("0.00"),
            nullable=False,
        ),
    )
    op.add_column(
        "payments",
        sa.Column(
            "tax_amount",
            sa.Numeric(precision=12, scale=2),
            server_default=sa.text("0.00"),
            nullable=False,
        ),
    )
    op.add_column(
        "payments",
        sa.Column(
            "staff_earning_amount",
            sa.Numeric(precision=12, scale=2),
            server_default=sa.text("0.00"),
            nullable=False,
        ),
    )
    op.add_column("payments", sa.Column("checkout_url", sa.String(length=512), nullable=True))
    op.add_column("payments", sa.Column("checkout_token", sa.String(length=128), nullable=True))
    op.add_column(
        "payments",
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column("payments", sa.Column("failed_reason", sa.String(length=240), nullable=True))
    op.add_column(
        "payments",
        sa.Column("policy_snapshot", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.create_foreign_key(
        "fk_payments_staff_profile_id_staff_profiles",
        "payments",
        "staff_profiles",
        ["staff_profile_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_check_constraint(
        "payment_kind_valid", "payments", "payment_kind IN ('deposit', 'full')"
    )
    op.create_check_constraint(
        "payment_business_model_valid",
        "payments",
        "business_model_snapshot IN ('single_cashier', 'chair_rental')",
    )
    op.create_check_constraint("payment_psp_fee_nonneg", "payments", "psp_fee_amount >= 0")
    op.create_check_constraint("payment_tax_nonneg", "payments", "tax_amount >= 0")
    op.create_check_constraint(
        "payment_staff_earning_nonneg", "payments", "staff_earning_amount >= 0"
    )

    op.add_column(
        "refunds",
        sa.Column(
            "refund_type",
            sa.String(length=16),
            server_default=sa.text("'full'"),
            nullable=False,
        ),
    )
    op.add_column("refunds", sa.Column("policy_decision", sa.String(length=48), nullable=True))
    op.create_check_constraint("refund_type_valid", "refunds", "refund_type IN ('full', 'partial')")

    op.create_table(
        "cash_payments",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("shop_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("booking_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("customer_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("staff_profile_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("idempotency_key", sa.String(length=128), nullable=False),
        sa.Column("business_model_snapshot", sa.String(length=24), nullable=False),
        sa.Column(
            "status",
            sa.String(length=24),
            server_default=sa.text("'expected'"),
            nullable=False,
        ),
        sa.Column("gross_amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column(
            "platform_commission_amount",
            sa.Numeric(precision=12, scale=2),
            server_default=sa.text("0.00"),
            nullable=False,
        ),
        sa.Column("shop_net_amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column(
            "staff_earning_amount",
            sa.Numeric(precision=12, scale=2),
            server_default=sa.text("0.00"),
            nullable=False,
        ),
        sa.Column("currency", sa.String(length=3), server_default=sa.text("'TRY'"), nullable=False),
        sa.Column("collected_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("void_reason", sa.String(length=240), nullable=True),
        sa.Column("policy_snapshot", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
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
            "status IN ('expected', 'collected', 'partially_refunded', 'refunded', 'voided')",
            name="cash_payment_status_valid",
        ),
        sa.CheckConstraint(
            "business_model_snapshot IN ('single_cashier', 'chair_rental')",
            name="cash_payment_business_model_valid",
        ),
        sa.CheckConstraint("gross_amount >= 0", name="cash_payment_gross_nonneg"),
        sa.CheckConstraint(
            "platform_commission_amount >= 0", name="cash_payment_commission_nonneg"
        ),
        sa.CheckConstraint("shop_net_amount >= 0", name="cash_payment_shop_net_nonneg"),
        sa.CheckConstraint("staff_earning_amount >= 0", name="cash_payment_staff_earning_nonneg"),
        sa.ForeignKeyConstraint(["booking_id"], ["bookings.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["collected_by_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["customer_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["shop_id"], ["shops.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["staff_profile_id"], ["staff_profiles.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("idempotency_key"),
    )
    op.create_index("ix_cash_payments_shop_created", "cash_payments", ["shop_id", "created_at"])
    op.create_index("ix_cash_payments_booking_id", "cash_payments", ["booking_id"])

    op.create_table(
        "chargebacks",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("shop_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("payment_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("psp_dispute_id", sa.String(length=128), nullable=False),
        sa.Column(
            "status",
            sa.String(length=24),
            server_default=sa.text("'opened'"),
            nullable=False,
        ),
        sa.Column("amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("currency", sa.String(length=3), server_default=sa.text("'TRY'"), nullable=False),
        sa.Column("reason", sa.String(length=240), nullable=True),
        sa.Column("opened_at", sa.DateTime(timezone=True), nullable=False),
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
        sa.CheckConstraint("amount > 0", name="chargeback_amount_positive"),
        sa.CheckConstraint(
            "status IN ('opened', 'under_review', 'won', 'lost')",
            name="chargeback_status_valid",
        ),
        sa.ForeignKeyConstraint(["payment_id"], ["payments.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["shop_id"], ["shops.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("psp_dispute_id"),
    )
    op.create_index("ix_chargebacks_shop_payment", "chargebacks", ["shop_id", "payment_id"])

    op.create_table(
        "shop_psp_onboardings",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("shop_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("staff_profile_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("psp_provider", sa.String(length=32), nullable=False),
        sa.Column("psp_submerchant_id", sa.String(length=128), nullable=True),
        sa.Column(
            "kyc_status",
            sa.String(length=24),
            server_default=sa.text("'not_started'"),
            nullable=False,
        ),
        sa.Column("masked_iban_last4", sa.String(length=4), nullable=True),
        sa.Column("consent_purpose", sa.String(length=160), nullable=True),
        sa.Column("retention_until", sa.DateTime(timezone=True), nullable=True),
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
            "kyc_status IN ('not_started', 'pending', 'verified', 'rejected')",
            name="psp_onboarding_kyc_valid",
        ),
        sa.ForeignKeyConstraint(["shop_id"], ["shops.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["staff_profile_id"], ["staff_profiles.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("shop_id", "staff_profile_id", name="uq_psp_onboarding_shop_staff"),
    )
    op.create_index(
        "ix_psp_onboarding_shop_status", "shop_psp_onboardings", ["shop_id", "kyc_status"]
    )

    op.create_table(
        "payouts",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("shop_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("staff_profile_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("business_model", sa.String(length=24), nullable=False),
        sa.Column("payout_type", sa.String(length=24), nullable=False),
        sa.Column("idempotency_key", sa.String(length=128), nullable=False),
        sa.Column("psp_provider", sa.String(length=32), nullable=False),
        sa.Column("psp_submerchant_id", sa.String(length=128), nullable=True),
        sa.Column("psp_payout_id", sa.String(length=128), nullable=True),
        sa.Column(
            "status",
            sa.String(length=24),
            server_default=sa.text("'pending'"),
            nullable=False,
        ),
        sa.Column("gross_amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column(
            "fee_amount",
            sa.Numeric(precision=12, scale=2),
            server_default=sa.text("0.00"),
            nullable=False,
        ),
        sa.Column("net_amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("currency", sa.String(length=3), server_default=sa.text("'TRY'"), nullable=False),
        sa.Column("period_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("period_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("paid_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("failure_reason", sa.String(length=240), nullable=True),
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
            "business_model IN ('single_cashier', 'chair_rental')",
            name="payout_business_model_valid",
        ),
        sa.CheckConstraint(
            "payout_type IN ('shop_settlement', 'chair_payout')",
            name="payout_type_valid",
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'processing', 'paid', 'failed', 'blocked_onboarding')",
            name="payout_status_valid",
        ),
        sa.CheckConstraint("gross_amount >= 0", name="payout_gross_nonneg"),
        sa.CheckConstraint("fee_amount >= 0", name="payout_fee_nonneg"),
        sa.CheckConstraint("net_amount >= 0", name="payout_net_nonneg"),
        sa.ForeignKeyConstraint(["shop_id"], ["shops.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["staff_profile_id"], ["staff_profiles.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("idempotency_key"),
    )
    op.create_index("ix_payouts_shop_created", "payouts", ["shop_id", "created_at"])

    op.create_table(
        "payment_webhook_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("psp_provider", sa.String(length=32), nullable=False),
        sa.Column("event_id", sa.String(length=128), nullable=False),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("signature_verified", sa.Boolean(), nullable=False),
        sa.Column("event_timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("payload_hash", sa.String(length=64), nullable=False),
        sa.Column("processing_status", sa.String(length=24), nullable=False),
        sa.Column("payment_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "processing_status IN ('processed', 'ignored_duplicate', 'failed')",
            name="webhook_processing_status_valid",
        ),
        sa.ForeignKeyConstraint(["payment_id"], ["payments.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("psp_provider", "event_id", name="uq_payment_webhook_provider_event"),
    )
    op.create_index("ix_payment_webhooks_created", "payment_webhook_events", ["created_at"])

    op.add_column(
        "ledger_entries",
        sa.Column("cash_payment_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.add_column(
        "ledger_entries",
        sa.Column("chargeback_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.add_column(
        "ledger_entries",
        sa.Column("payout_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.add_column(
        "ledger_entries",
        sa.Column("staff_profile_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.create_foreign_key(
        "fk_ledger_entries_cash_payment_id_cash_payments",
        "ledger_entries",
        "cash_payments",
        ["cash_payment_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_foreign_key(
        "fk_ledger_entries_chargeback_id_chargebacks",
        "ledger_entries",
        "chargebacks",
        ["chargeback_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_foreign_key(
        "fk_ledger_entries_payout_id_payouts",
        "ledger_entries",
        "payouts",
        ["payout_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_foreign_key(
        "fk_ledger_entries_staff_profile_id_staff_profiles",
        "ledger_entries",
        "staff_profiles",
        ["staff_profile_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.drop_constraint("ck_ledger_entries_ledger_entry_type", "ledger_entries", type_="check")
    op.create_check_constraint(
        "ledger_entry_type",
        "ledger_entries",
        "entry_type IN ('charge_capture', 'cash_collection', 'platform_fee', 'psp_fee', "
        "'tax_withholding', 'shop_earning', 'chair_rent_split', 'staff_commission', "
        "'deposit_forfeit', 'refund_debit', 'chargeback_debit', 'chargeback_reversal', 'payout')",
    )


def downgrade() -> None:
    op.drop_constraint("ck_ledger_entries_ledger_entry_type", "ledger_entries", type_="check")
    op.create_check_constraint(
        "ledger_entry_type",
        "ledger_entries",
        "entry_type IN ('charge_capture', 'platform_fee', 'shop_earning', "
        "'chair_rent_split', 'refund_debit', 'payout')",
    )
    op.drop_constraint(
        "fk_ledger_entries_staff_profile_id_staff_profiles", "ledger_entries", type_="foreignkey"
    )
    op.drop_constraint("fk_ledger_entries_payout_id_payouts", "ledger_entries", type_="foreignkey")
    op.drop_constraint(
        "fk_ledger_entries_chargeback_id_chargebacks", "ledger_entries", type_="foreignkey"
    )
    op.drop_constraint(
        "fk_ledger_entries_cash_payment_id_cash_payments", "ledger_entries", type_="foreignkey"
    )
    op.drop_column("ledger_entries", "staff_profile_id")
    op.drop_column("ledger_entries", "payout_id")
    op.drop_column("ledger_entries", "chargeback_id")
    op.drop_column("ledger_entries", "cash_payment_id")

    op.drop_index("ix_payment_webhooks_created", table_name="payment_webhook_events")
    op.drop_table("payment_webhook_events")

    op.drop_index("ix_payouts_shop_created", table_name="payouts")
    op.drop_table("payouts")

    op.drop_index("ix_psp_onboarding_shop_status", table_name="shop_psp_onboardings")
    op.drop_table("shop_psp_onboardings")

    op.drop_index("ix_chargebacks_shop_payment", table_name="chargebacks")
    op.drop_table("chargebacks")

    op.drop_index("ix_cash_payments_booking_id", table_name="cash_payments")
    op.drop_index("ix_cash_payments_shop_created", table_name="cash_payments")
    op.drop_table("cash_payments")

    op.drop_constraint("ck_refunds_refund_type_valid", "refunds", type_="check")
    op.drop_column("refunds", "policy_decision")
    op.drop_column("refunds", "refund_type")

    op.drop_constraint("ck_payments_payment_staff_earning_nonneg", "payments", type_="check")
    op.drop_constraint("ck_payments_payment_tax_nonneg", "payments", type_="check")
    op.drop_constraint("ck_payments_payment_psp_fee_nonneg", "payments", type_="check")
    op.drop_constraint("ck_payments_payment_business_model_valid", "payments", type_="check")
    op.drop_constraint("ck_payments_payment_kind_valid", "payments", type_="check")
    op.drop_constraint(
        "fk_payments_staff_profile_id_staff_profiles", "payments", type_="foreignkey"
    )
    op.drop_column("payments", "policy_snapshot")
    op.drop_column("payments", "failed_reason")
    op.drop_column("payments", "expires_at")
    op.drop_column("payments", "checkout_token")
    op.drop_column("payments", "checkout_url")
    op.drop_column("payments", "staff_earning_amount")
    op.drop_column("payments", "tax_amount")
    op.drop_column("payments", "psp_fee_amount")
    op.drop_column("payments", "business_model_snapshot")
    op.drop_column("payments", "payment_kind")
    op.drop_column("payments", "staff_profile_id")
