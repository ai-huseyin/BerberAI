"""Loyalty accounts and append-only loyalty transaction models."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, utc_now


class LoyaltyAccount(Base):
    """Per-shop customer loyalty balance and trust score summary."""

    __tablename__ = "loyalty_accounts"
    __table_args__ = (
        UniqueConstraint("shop_id", "customer_user_id", name="uq_loyalty_shop_customer"),
        CheckConstraint("points_balance >= 0", name="loyalty_points_nonneg"),
        CheckConstraint("no_show_count >= 0", name="loyalty_noshow_nonneg"),
        CheckConstraint("late_cancel_count >= 0", name="loyalty_late_cancel_nonneg"),
        Index("ix_loyalty_accounts_customer", "customer_user_id"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    shop_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("shops.id", ondelete="RESTRICT"), nullable=False
    )
    customer_user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    points_balance: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    trust_score: Mapped[Decimal] = mapped_column(
        Numeric(5, 2),
        nullable=False,
        default=Decimal("100.00"),
        server_default=text("100.00"),
    )
    no_show_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    late_cancel_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
        server_default=text("CURRENT_TIMESTAMP"),
    )


class LoyaltyTransaction(Base):
    """Append-only loyalty point ledger."""

    __tablename__ = "loyalty_transactions"
    __table_args__ = (
        CheckConstraint(
            "tx_type IN ('earn', 'redeem', 'expire', 'adjust')", name="loyalty_tx_type"
        ),
        CheckConstraint("points_delta <> 0", name="loyalty_tx_delta_nonzero"),
        Index("ix_loyalty_tx_account_created", "loyalty_account_id", "created_at"),
        Index("ix_loyalty_tx_shop_id", "shop_id"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    shop_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("shops.id", ondelete="RESTRICT"), nullable=False
    )
    loyalty_account_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("loyalty_accounts.id", ondelete="RESTRICT"),
        nullable=False,
    )
    booking_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("bookings.id", ondelete="SET NULL"), nullable=True
    )
    tx_type: Mapped[str] = mapped_column(String(24), nullable=False)
    points_delta: Mapped[int] = mapped_column(Integer, nullable=False)
    note: Mapped[str] = mapped_column(String(240), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        server_default=text("CURRENT_TIMESTAMP"),
    )
