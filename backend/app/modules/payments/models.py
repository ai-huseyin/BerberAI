"""Payment, cash payment, refund, chargeback, payout, onboarding, webhook, and ledger models."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import CURRENCY_TYPE, MONEY_TYPE, RATE_TYPE, Base, TimestampMixin, utc_now

JSON_VARIANT = JSON().with_variant(JSONB(), "postgresql")


class Payment(Base, TimestampMixin):
    """Digital payment transaction with independent state machine and financial snapshots."""

    __tablename__ = "payments"
    __table_args__ = (
        CheckConstraint(
            "status IN ('initiated', 'requires_action', 'authorized', 'captured', "
            "'partially_refunded', 'refunded', 'failed', 'cancelled')",
            name="payment_status_valid",
        ),
        CheckConstraint("payment_kind IN ('deposit', 'full')", name="payment_kind_valid"),
        CheckConstraint(
            "business_model_snapshot IN ('single_cashier', 'chair_rental')",
            name="payment_business_model_valid",
        ),
        CheckConstraint("gross_amount >= 0", name="payment_gross_nonneg"),
        CheckConstraint("platform_commission_amount >= 0", name="payment_commission_nonneg"),
        CheckConstraint("psp_fee_amount >= 0", name="payment_psp_fee_nonneg"),
        CheckConstraint("tax_amount >= 0", name="payment_tax_nonneg"),
        CheckConstraint("shop_net_amount >= 0", name="payment_shop_net_nonneg"),
        CheckConstraint("staff_earning_amount >= 0", name="payment_staff_earning_nonneg"),
        CheckConstraint(
            "commission_rate_snapshot >= 0 AND commission_rate_snapshot <= 1",
            name="payment_commission_rate_range",
        ),
        Index("ix_payments_shop_created", "shop_id", "created_at"),
        Index("ix_payments_booking_id", "booking_id"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    shop_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("shops.id", ondelete="RESTRICT"), nullable=False
    )
    booking_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("bookings.id", ondelete="RESTRICT"), nullable=False
    )
    customer_user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    staff_profile_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("staff_profiles.id", ondelete="RESTRICT"), nullable=True
    )
    psp_provider: Mapped[str] = mapped_column(String(32), nullable=False)
    psp_payment_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False, unique=True)
    payment_kind: Mapped[str] = mapped_column(
        String(16), nullable=False, default="deposit", server_default=text("'deposit'")
    )
    business_model_snapshot: Mapped[str] = mapped_column(
        String(24),
        nullable=False,
        default="single_cashier",
        server_default=text("'single_cashier'"),
    )
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    gross_amount: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    platform_commission_amount: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    psp_fee_amount: Mapped[Decimal] = mapped_column(
        MONEY_TYPE, nullable=False, default=Decimal("0.00"), server_default=text("0.00")
    )
    tax_amount: Mapped[Decimal] = mapped_column(
        MONEY_TYPE, nullable=False, default=Decimal("0.00"), server_default=text("0.00")
    )
    commission_rate_snapshot: Mapped[Decimal] = mapped_column(RATE_TYPE, nullable=False)
    shop_net_amount: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    staff_earning_amount: Mapped[Decimal] = mapped_column(
        MONEY_TYPE, nullable=False, default=Decimal("0.00"), server_default=text("0.00")
    )
    currency: Mapped[str] = mapped_column(
        CURRENCY_TYPE, nullable=False, default="TRY", server_default=text("'TRY'")
    )
    checkout_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    checkout_token: Mapped[str | None] = mapped_column(String(128), nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    authorized_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    captured_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    failed_reason: Mapped[str | None] = mapped_column(String(240), nullable=True)
    policy_snapshot: Mapped[dict[str, Any] | None] = mapped_column(JSON_VARIANT, nullable=True)


class CashPayment(Base, TimestampMixin):
    """In-person cash payment tracked with a dedicated state machine."""

    __tablename__ = "cash_payments"
    __table_args__ = (
        CheckConstraint(
            "status IN ('expected', 'collected', 'partially_refunded', 'refunded', 'voided')",
            name="cash_payment_status_valid",
        ),
        CheckConstraint(
            "business_model_snapshot IN ('single_cashier', 'chair_rental')",
            name="cash_payment_business_model_valid",
        ),
        CheckConstraint("gross_amount >= 0", name="cash_payment_gross_nonneg"),
        CheckConstraint("platform_commission_amount >= 0", name="cash_payment_commission_nonneg"),
        CheckConstraint("shop_net_amount >= 0", name="cash_payment_shop_net_nonneg"),
        CheckConstraint("staff_earning_amount >= 0", name="cash_payment_staff_earning_nonneg"),
        Index("ix_cash_payments_shop_created", "shop_id", "created_at"),
        Index("ix_cash_payments_booking_id", "booking_id"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    shop_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("shops.id", ondelete="RESTRICT"), nullable=False
    )
    booking_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("bookings.id", ondelete="RESTRICT"), nullable=False
    )
    customer_user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    staff_profile_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("staff_profiles.id", ondelete="RESTRICT"), nullable=True
    )
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False, unique=True)
    business_model_snapshot: Mapped[str] = mapped_column(String(24), nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="expected", server_default=text("'expected'")
    )
    gross_amount: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    platform_commission_amount: Mapped[Decimal] = mapped_column(
        MONEY_TYPE, nullable=False, default=Decimal("0.00"), server_default=text("0.00")
    )
    shop_net_amount: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    staff_earning_amount: Mapped[Decimal] = mapped_column(
        MONEY_TYPE, nullable=False, default=Decimal("0.00"), server_default=text("0.00")
    )
    currency: Mapped[str] = mapped_column(
        CURRENCY_TYPE, nullable=False, default="TRY", server_default=text("'TRY'")
    )
    collected_by_user_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=True
    )
    collected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    void_reason: Mapped[str | None] = mapped_column(String(240), nullable=True)
    policy_snapshot: Mapped[dict[str, Any] | None] = mapped_column(JSON_VARIANT, nullable=True)


class Refund(Base, TimestampMixin):
    """Refund record linked to a captured payment."""

    __tablename__ = "refunds"
    __table_args__ = (
        CheckConstraint("amount > 0", name="refund_amount_positive"),
        CheckConstraint("status IN ('pending', 'succeeded', 'failed')", name="refund_status_valid"),
        CheckConstraint("refund_type IN ('full', 'partial')", name="refund_type_valid"),
        Index("ix_refunds_shop_payment", "shop_id", "payment_id"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    shop_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("shops.id", ondelete="RESTRICT"), nullable=False
    )
    payment_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("payments.id", ondelete="RESTRICT"), nullable=False
    )
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False, unique=True)
    amount: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    currency: Mapped[str] = mapped_column(
        CURRENCY_TYPE, nullable=False, default="TRY", server_default=text("'TRY'")
    )
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="pending", server_default=text("'pending'")
    )
    refund_type: Mapped[str] = mapped_column(
        String(16), nullable=False, default="full", server_default=text("'full'")
    )
    policy_decision: Mapped[str | None] = mapped_column(String(48), nullable=True)
    reason: Mapped[str | None] = mapped_column(String(240), nullable=True)
    psp_refund_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    initiated_by: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )


class Chargeback(Base, TimestampMixin):
    """Dispute / chargeback lifecycle tracked independently of payment and booking."""

    __tablename__ = "chargebacks"
    __table_args__ = (
        CheckConstraint("amount > 0", name="chargeback_amount_positive"),
        CheckConstraint(
            "status IN ('opened', 'under_review', 'won', 'lost')",
            name="chargeback_status_valid",
        ),
        Index("ix_chargebacks_shop_payment", "shop_id", "payment_id"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    shop_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("shops.id", ondelete="RESTRICT"), nullable=False
    )
    payment_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("payments.id", ondelete="RESTRICT"), nullable=False
    )
    psp_dispute_id: Mapped[str] = mapped_column(String(128), nullable=False, unique=True)
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="opened", server_default=text("'opened'")
    )
    amount: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    currency: Mapped[str] = mapped_column(
        CURRENCY_TYPE, nullable=False, default="TRY", server_default=text("'TRY'")
    )
    reason: Mapped[str | None] = mapped_column(String(240), nullable=True)
    opened_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ShopPspOnboarding(Base, TimestampMixin):
    """PSP sub-merchant / KYC onboarding state (raw IBAN/bank docs stay in PSP)."""

    __tablename__ = "shop_psp_onboardings"
    __table_args__ = (
        UniqueConstraint("shop_id", "staff_profile_id", name="uq_psp_onboarding_shop_staff"),
        CheckConstraint(
            "kyc_status IN ('not_started', 'pending', 'verified', 'rejected')",
            name="psp_onboarding_kyc_valid",
        ),
        Index("ix_psp_onboarding_shop_status", "shop_id", "kyc_status"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    shop_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("shops.id", ondelete="CASCADE"), nullable=False
    )
    staff_profile_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("staff_profiles.id", ondelete="CASCADE"), nullable=True
    )
    psp_provider: Mapped[str] = mapped_column(String(32), nullable=False)
    psp_submerchant_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    kyc_status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="not_started", server_default=text("'not_started'")
    )
    masked_iban_last4: Mapped[str | None] = mapped_column(String(4), nullable=True)
    consent_purpose: Mapped[str | None] = mapped_column(String(160), nullable=True)
    retention_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Payout(Base, TimestampMixin):
    """Settlement / payout record separated by business model."""

    __tablename__ = "payouts"
    __table_args__ = (
        CheckConstraint(
            "business_model IN ('single_cashier', 'chair_rental')",
            name="payout_business_model_valid",
        ),
        CheckConstraint(
            "payout_type IN ('shop_settlement', 'chair_payout')",
            name="payout_type_valid",
        ),
        CheckConstraint(
            "status IN ('pending', 'processing', 'paid', 'failed', 'blocked_onboarding')",
            name="payout_status_valid",
        ),
        CheckConstraint("gross_amount >= 0", name="payout_gross_nonneg"),
        CheckConstraint("fee_amount >= 0", name="payout_fee_nonneg"),
        CheckConstraint("net_amount >= 0", name="payout_net_nonneg"),
        Index("ix_payouts_shop_created", "shop_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    shop_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("shops.id", ondelete="RESTRICT"), nullable=False
    )
    staff_profile_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("staff_profiles.id", ondelete="RESTRICT"), nullable=True
    )
    business_model: Mapped[str] = mapped_column(String(24), nullable=False)
    payout_type: Mapped[str] = mapped_column(String(24), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False, unique=True)
    psp_provider: Mapped[str] = mapped_column(String(32), nullable=False)
    psp_submerchant_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    psp_payout_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="pending", server_default=text("'pending'")
    )
    gross_amount: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    fee_amount: Mapped[Decimal] = mapped_column(
        MONEY_TYPE, nullable=False, default=Decimal("0.00"), server_default=text("0.00")
    )
    net_amount: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    currency: Mapped[str] = mapped_column(
        CURRENCY_TYPE, nullable=False, default="TRY", server_default=text("'TRY'")
    )
    period_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    period_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    failure_reason: Mapped[str | None] = mapped_column(String(240), nullable=True)


class PaymentWebhookEvent(Base):
    """Idempotent webhook event log for replay protection and auditability."""

    __tablename__ = "payment_webhook_events"
    __table_args__ = (
        UniqueConstraint("psp_provider", "event_id", name="uq_payment_webhook_provider_event"),
        CheckConstraint(
            "processing_status IN ('processed', 'ignored_duplicate', 'failed')",
            name="webhook_processing_status_valid",
        ),
        Index("ix_payment_webhooks_created", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    psp_provider: Mapped[str] = mapped_column(String(32), nullable=False)
    event_id: Mapped[str] = mapped_column(String(128), nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    signature_verified: Mapped[bool] = mapped_column(Boolean, nullable=False)
    event_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    payload_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    processing_status: Mapped[str] = mapped_column(String(24), nullable=False)
    payment_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("payments.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        server_default=text("CURRENT_TIMESTAMP"),
    )


class LedgerEntry(Base):
    """Append-only double-entry financial ledger (no UPDATE or DELETE permitted)."""

    __tablename__ = "ledger_entries"
    __table_args__ = (
        CheckConstraint(
            "entry_type IN ('charge_capture', 'cash_collection', 'platform_fee', 'psp_fee', "
            "'tax_withholding', 'shop_earning', 'chair_rent_split', 'staff_commission', "
            "'deposit_forfeit', 'refund_debit', 'chargeback_debit', 'chargeback_reversal', "
            "'payout')",
            name="ledger_entry_type",
        ),
        CheckConstraint("direction IN ('debit', 'credit')", name="ledger_direction"),
        CheckConstraint("amount > 0", name="ledger_amount_positive"),
        Index("ix_ledger_entries_shop_created", "shop_id", "created_at"),
        Index("ix_ledger_entries_payment_id", "payment_id"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    shop_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("shops.id", ondelete="RESTRICT"), nullable=False
    )
    payment_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("payments.id", ondelete="RESTRICT"), nullable=True
    )
    cash_payment_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("cash_payments.id", ondelete="RESTRICT"), nullable=True
    )
    refund_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("refunds.id", ondelete="RESTRICT"), nullable=True
    )
    chargeback_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("chargebacks.id", ondelete="RESTRICT"), nullable=True
    )
    payout_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("payouts.id", ondelete="RESTRICT"), nullable=True
    )
    booking_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("bookings.id", ondelete="RESTRICT"), nullable=True
    )
    staff_profile_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("staff_profiles.id", ondelete="RESTRICT"), nullable=True
    )
    entry_type: Mapped[str] = mapped_column(String(32), nullable=False)
    direction: Mapped[str] = mapped_column(String(16), nullable=False)
    amount: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    currency: Mapped[str] = mapped_column(
        CURRENCY_TYPE, nullable=False, default="TRY", server_default=text("'TRY'")
    )
    account_code: Mapped[str] = mapped_column(String(64), nullable=False)
    description: Mapped[str] = mapped_column(String(240), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        server_default=text("CURRENT_TIMESTAMP"),
    )
