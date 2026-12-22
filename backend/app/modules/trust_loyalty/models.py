"""Trust, cancellation/no-show policy, risk events, disputes, exemptions, and loyalty models."""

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
    Integer,
    Numeric,
    SmallInteger,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import MONEY_TYPE, Base, TimestampMixin, utc_now

JSON_VARIANT = JSON().with_variant(JSONB(), "postgresql")


class ShopTrustPolicy(Base, TimestampMixin):
    """Per-shop configurable cancellation, reschedule, no-show, deposit, and loyalty policy."""

    __tablename__ = "shop_trust_policies"
    __table_args__ = (
        UniqueConstraint("shop_id", name="uq_shop_trust_policy_shop"),
        CheckConstraint("free_cancel_before_minutes >= 0", name="stp_free_cancel_nonneg"),
        CheckConstraint("reschedule_before_minutes >= 0", name="stp_reschedule_nonneg"),
        CheckConstraint(
            "max_reschedules_per_booking >= 0 AND max_reschedules_per_booking <= 1",
            name="stp_max_reschedules_valid",
        ),
        CheckConstraint("late_tolerance_minutes >= 0", name="stp_late_tol_nonneg"),
        CheckConstraint(
            "deposit_mode IN ('never', 'risk_based', 'always')",
            name="stp_deposit_mode_valid",
        ),
        CheckConstraint("deposit_rate >= 0 AND deposit_rate <= 1", name="stp_deposit_rate_valid"),
        CheckConstraint("risk_no_show_threshold >= 1", name="stp_noshow_threshold_pos"),
        CheckConstraint(
            "risk_trust_score_threshold >= 0 AND risk_trust_score_threshold <= 100",
            name="stp_trust_threshold_valid",
        ),
        CheckConstraint("risk_event_ttl_days >= 1", name="stp_risk_ttl_pos"),
        CheckConstraint("loyalty_points_per_currency >= 0", name="stp_loyalty_rate_nonneg"),
        CheckConstraint("loyalty_point_expiry_days >= 1", name="stp_loyalty_expiry_pos"),
        CheckConstraint("loyalty_daily_earn_cap >= 0", name="stp_loyalty_daily_cap_nonneg"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    shop_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("shops.id", ondelete="RESTRICT"), nullable=False
    )
    free_cancel_before_minutes: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, default=120, server_default=text("120")
    )
    reschedule_before_minutes: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, default=120, server_default=text("120")
    )
    max_reschedules_per_booking: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, default=1, server_default=text("1")
    )
    late_tolerance_minutes: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, default=10, server_default=text("10")
    )
    deposit_mode: Mapped[str] = mapped_column(
        String(16), nullable=False, default="risk_based", server_default=text("'risk_based'")
    )
    deposit_rate: Mapped[Decimal] = mapped_column(
        Numeric(5, 4), nullable=False, default=Decimal("0.2000"), server_default=text("0.2000")
    )
    risk_no_show_threshold: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, default=2, server_default=text("2")
    )
    risk_trust_score_threshold: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), nullable=False, default=Decimal("70.00"), server_default=text("70.00")
    )
    risk_event_ttl_days: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, default=90, server_default=text("90")
    )
    loyalty_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    loyalty_points_per_currency: Mapped[Decimal] = mapped_column(
        Numeric(6, 2), nullable=False, default=Decimal("0.10"), server_default=text("0.10")
    )
    loyalty_point_expiry_days: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, default=365, server_default=text("365")
    )
    loyalty_daily_earn_cap: Mapped[int] = mapped_column(
        Integer, nullable=False, default=500, server_default=text("500")
    )
    updated_by_user_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )


class TrustRiskEvent(Base):
    """Purpose-limited, time-bounded, explainable risk event history."""

    __tablename__ = "trust_risk_events"
    __table_args__ = (
        CheckConstraint(
            "event_type IN ('no_show', 'late_cancel', 'loyalty_abuse')",
            name="tre_event_type_valid",
        ),
        CheckConstraint(
            "purpose IN ('deposit_assessment', 'booking_review')",
            name="tre_purpose_valid",
        ),
        CheckConstraint(
            "status IN ('active', 'disputed', 'reversed', 'expired')",
            name="tre_status_valid",
        ),
        CheckConstraint("severity_points >= 0", name="tre_severity_nonneg"),
        Index("ix_tre_shop_customer_status", "shop_id", "customer_user_id", "status"),
        Index("ix_tre_booking_id", "booking_id"),
        Index("ix_tre_expires_at", "expires_at"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    shop_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("shops.id", ondelete="RESTRICT"), nullable=False
    )
    customer_user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    booking_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("bookings.id", ondelete="SET NULL"), nullable=True
    )
    event_type: Mapped[str] = mapped_column(String(32), nullable=False)
    purpose: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="deposit_assessment",
        server_default=text("'deposit_assessment'"),
    )
    severity_points: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), nullable=False, default=Decimal("15.00"), server_default=text("15.00")
    )
    explanation: Mapped[str] = mapped_column(String(280), nullable=False)
    evidence_snapshot: Mapped[dict[str, Any] | None] = mapped_column(JSON_VARIANT, nullable=True)
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="active", server_default=text("'active'")
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_by_user_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        server_default=text("CURRENT_TIMESTAMP"),
    )


class TrustDispute(Base, TimestampMixin):
    """Customer appeal / dispute against a no-show or risk event."""

    __tablename__ = "trust_disputes"
    __table_args__ = (
        CheckConstraint(
            "status IN ('open', 'upheld', 'rejected')",
            name="td_status_valid",
        ),
        Index("ix_td_shop_status", "shop_id", "status"),
        Index("ix_td_customer", "customer_user_id"),
        Index("ix_td_risk_event", "risk_event_id"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    shop_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("shops.id", ondelete="RESTRICT"), nullable=False
    )
    customer_user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    risk_event_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("trust_risk_events.id", ondelete="CASCADE"),
        nullable=False,
    )
    booking_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("bookings.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="open", server_default=text("'open'")
    )
    reason: Mapped[str] = mapped_column(String(500), nullable=False)
    evidence_note: Mapped[str | None] = mapped_column(String(500), nullable=True)
    resolution_note: Mapped[str | None] = mapped_column(String(500), nullable=True)
    resolved_by_user_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class CustomerExemption(Base):
    """Shop-granted deposit exemption for loyal/VIP customers."""

    __tablename__ = "customer_exemptions"
    __table_args__ = (
        CheckConstraint(
            "exemption_type IN ('loyal_customer', 'vip', 'manual_waiver')",
            name="ce_type_valid",
        ),
        Index("ix_ce_shop_customer_active", "shop_id", "customer_user_id", "is_active"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    shop_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("shops.id", ondelete="RESTRICT"), nullable=False
    )
    customer_user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    exemption_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="loyal_customer",
        server_default=text("'loyal_customer'"),
    )
    reason: Mapped[str] = mapped_column(String(280), nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    granted_by_user_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    revoked_by_user_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        server_default=text("CURRENT_TIMESTAMP"),
    )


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
            "tx_type IN ('earn', 'redeem', 'expire', 'adjust', 'reverse')",
            name="loyalty_tx_type",
        ),
        CheckConstraint("points_delta <> 0", name="loyalty_tx_delta_nonzero"),
        Index("ix_loyalty_tx_account_created", "loyalty_account_id", "created_at"),
        Index("ix_loyalty_tx_shop_id", "shop_id"),
        Index("ix_loyalty_tx_booking_id", "booking_id"),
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
    reversed_transaction_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("loyalty_transactions.id", ondelete="RESTRICT"),
        nullable=True,
    )
    tx_type: Mapped[str] = mapped_column(String(24), nullable=False)
    points_delta: Mapped[int] = mapped_column(Integer, nullable=False)
    note: Mapped[str] = mapped_column(String(240), nullable=False)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    expired_processed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        server_default=text("CURRENT_TIMESTAMP"),
    )


class LoyaltyReward(Base, TimestampMixin):
    """Shop-configured loyalty reward (free addon service or discount)."""

    __tablename__ = "loyalty_rewards"
    __table_args__ = (
        CheckConstraint(
            "reward_type IN ('free_addon_service', 'discount_amount', 'discount_percent')",
            name="lr_type_valid",
        ),
        CheckConstraint("points_cost > 0", name="lr_points_cost_pos"),
        CheckConstraint(
            "discount_amount IS NULL OR discount_amount >= 0",
            name="lr_discount_amount_nonneg",
        ),
        CheckConstraint(
            "discount_percent IS NULL OR (discount_percent >= 0 AND discount_percent <= 100)",
            name="lr_discount_percent_valid",
        ),
        Index("ix_lr_shop_active", "shop_id", "is_active"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    shop_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("shops.id", ondelete="RESTRICT"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str | None] = mapped_column(String(280), nullable=True)
    reward_type: Mapped[str] = mapped_column(String(32), nullable=False)
    points_cost: Mapped[int] = mapped_column(Integer, nullable=False)
    service_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("services.id", ondelete="SET NULL"), nullable=True
    )
    discount_amount: Mapped[Decimal | None] = mapped_column(MONEY_TYPE, nullable=True)
    discount_percent: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )


class LoyaltyRedemption(Base):
    """Atomic binding of a redeemed loyalty reward to a single booking."""

    __tablename__ = "loyalty_redemptions"
    __table_args__ = (
        UniqueConstraint("booking_id", name="uq_loyalty_redemption_booking"),
        CheckConstraint("points_spent > 0", name="lred_points_spent_pos"),
        CheckConstraint("discount_applied_amount >= 0", name="lred_discount_nonneg"),
        CheckConstraint(
            "status IN ('applied', 'consumed', 'reversed')",
            name="lred_status_valid",
        ),
        Index("ix_lred_shop_account", "shop_id", "loyalty_account_id"),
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
    reward_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("loyalty_rewards.id", ondelete="RESTRICT"), nullable=False
    )
    booking_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("bookings.id", ondelete="RESTRICT"), nullable=False
    )
    loyalty_transaction_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("loyalty_transactions.id", ondelete="RESTRICT"),
        nullable=False,
    )
    points_spent: Mapped[int] = mapped_column(Integer, nullable=False)
    discount_applied_amount: Mapped[Decimal] = mapped_column(
        MONEY_TYPE, nullable=False, default=Decimal("0.00"), server_default=text("0.00")
    )
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="applied", server_default=text("'applied'")
    )
    reversed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        server_default=text("CURRENT_TIMESTAMP"),
    )
