"""Payment, refund, and append-only financial ledger models."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, text
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import CURRENCY_TYPE, MONEY_TYPE, RATE_TYPE, Base, TimestampMixin, utc_now


class Payment(Base, TimestampMixin):
    """Payment transaction with independent state machine and commission snapshots."""

    __tablename__ = "payments"
    __table_args__ = (
        CheckConstraint(
            "status IN ('initiated', 'requires_action', 'authorized', 'captured', "
            "'partially_refunded', 'refunded', 'failed', 'cancelled')",
            name="payment_status_valid",
        ),
        CheckConstraint("gross_amount >= 0", name="payment_gross_nonneg"),
        CheckConstraint("platform_commission_amount >= 0", name="payment_commission_nonneg"),
        CheckConstraint("shop_net_amount >= 0", name="payment_shop_net_nonneg"),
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
    psp_provider: Mapped[str] = mapped_column(String(32), nullable=False)
    psp_payment_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False, unique=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    gross_amount: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    platform_commission_amount: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    commission_rate_snapshot: Mapped[Decimal] = mapped_column(RATE_TYPE, nullable=False)
    shop_net_amount: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    currency: Mapped[str] = mapped_column(
        CURRENCY_TYPE, nullable=False, default="TRY", server_default=text("'TRY'")
    )
    authorized_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    captured_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Refund(Base, TimestampMixin):
    """Refund record linked to a captured payment."""

    __tablename__ = "refunds"
    __table_args__ = (
        CheckConstraint("amount > 0", name="refund_amount_positive"),
        CheckConstraint("status IN ('pending', 'succeeded', 'failed')", name="refund_status_valid"),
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
    reason: Mapped[str | None] = mapped_column(String(240), nullable=True)
    psp_refund_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    initiated_by: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )


class LedgerEntry(Base):
    """Append-only double-entry financial ledger (no UPDATE or DELETE permitted)."""

    __tablename__ = "ledger_entries"
    __table_args__ = (
        CheckConstraint(
            "entry_type IN ('charge_capture', 'platform_fee', 'shop_earning', "
            "'chair_rent_split', 'refund_debit', 'payout')",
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
    refund_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("refunds.id", ondelete="RESTRICT"), nullable=True
    )
    booking_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("bookings.id", ondelete="RESTRICT"), nullable=True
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
