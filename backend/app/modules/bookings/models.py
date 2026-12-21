"""Booking and booking_items models with snapshot fields and state constraints."""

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
    SmallInteger,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import CURRENCY_TYPE, MONEY_TYPE, Base, TimestampMixin, utc_now

JSON_VARIANT = JSON().with_variant(JSONB(), "postgresql")


class Booking(Base, TimestampMixin):
    """Authoritative booking record with UTC intervals, snapshots, and overlap protection."""

    __tablename__ = "bookings"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'confirmed', 'rejected', 'expired', "
            "'cancelled_by_customer', 'cancelled_by_shop', 'completed', 'no_show')",
            name="booking_status_valid",
        ),
        CheckConstraint("booking_source IN ('app', 'walk_in')", name="booking_source_valid"),
        CheckConstraint("end_at > start_at", name="booking_end_after_start"),
        CheckConstraint("blocked_end_at >= end_at", name="booking_blocked_after_end"),
        CheckConstraint("total_service_minutes > 0", name="booking_duration_positive"),
        CheckConstraint("buffer_minutes >= 0", name="booking_buffer_nonneg"),
        CheckConstraint("subtotal_amount >= 0", name="booking_subtotal_nonneg"),
        CheckConstraint(
            "reschedule_count >= 0 AND reschedule_count <= 1",
            name="booking_reschedule_limit",
        ),
        Index("ix_bookings_shop_start", "shop_id", "start_at"),
        Index("ix_bookings_staff_status_start", "staff_profile_id", "status", "start_at"),
        Index("ix_bookings_customer_start", "customer_user_id", "start_at"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    shop_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("shops.id", ondelete="RESTRICT"), nullable=False
    )
    customer_user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    staff_profile_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("staff_profiles.id", ondelete="RESTRICT"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    booking_source: Mapped[str] = mapped_column(
        String(16), nullable=False, default="app", server_default=text("'app'")
    )
    start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    blocked_end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    total_service_minutes: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    buffer_minutes: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    subtotal_amount: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    currency: Mapped[str] = mapped_column(
        CURRENCY_TYPE, nullable=False, default="TRY", server_default=text("'TRY'")
    )
    shop_timezone: Mapped[str] = mapped_column(String(64), nullable=False)
    pending_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    reschedule_count: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, default=0, server_default=text("0")
    )
    is_late_cancellation: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    cancellation_reason: Mapped[str | None] = mapped_column(String(240), nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    staff_display_name_snapshot: Mapped[str | None] = mapped_column(String(120), nullable=True)
    hair_model_snapshot: Mapped[dict[str, Any] | None] = mapped_column(JSON_VARIANT, nullable=True)
    cancellation_policy_snapshot: Mapped[dict[str, Any] | None] = mapped_column(
        JSON_VARIANT, nullable=True
    )


class BookingItem(Base):
    """Immutable service snapshot line item belonging to a booking."""

    __tablename__ = "booking_items"
    __table_args__ = (
        CheckConstraint("duration_minutes_snapshot > 0", name="booking_item_duration_positive"),
        CheckConstraint("unit_price_snapshot >= 0", name="booking_item_price_nonneg"),
        Index("ix_booking_items_booking_id", "booking_id"),
        Index("ix_booking_items_shop_id", "shop_id"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    shop_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("shops.id", ondelete="RESTRICT"), nullable=False
    )
    booking_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("bookings.id", ondelete="CASCADE"), nullable=False
    )
    service_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("services.id", ondelete="RESTRICT"), nullable=False
    )
    service_name_snapshot: Mapped[str] = mapped_column(String(120), nullable=False)
    duration_minutes_snapshot: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    unit_price_snapshot: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    currency: Mapped[str] = mapped_column(
        CURRENCY_TYPE, nullable=False, default="TRY", server_default=text("'TRY'")
    )
    sort_order: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, default=0, server_default=text("0")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        server_default=text("CURRENT_TIMESTAMP"),
    )


class BookingIdempotencyKey(Base):
    """Idempotency ledger preventing duplicate bookings on mobile retries or double taps."""

    __tablename__ = "booking_idempotency_keys"
    __table_args__ = (
        UniqueConstraint(
            "shop_id",
            "customer_user_id",
            "idempotency_key",
            name="uq_booking_idempotency_scope_key",
        ),
        Index("ix_booking_idempotency_booking_id", "booking_id"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    shop_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("shops.id", ondelete="RESTRICT"), nullable=False
    )
    customer_user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    request_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    booking_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("bookings.id", ondelete="CASCADE"), nullable=False
    )
    response_status_code: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, default=201, server_default=text("201")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        server_default=text("CURRENT_TIMESTAMP"),
    )


class OutboxEvent(Base):
    """Transactional outbox event written atomically alongside booking mutations."""

    __tablename__ = "outbox_events"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'processing', 'dispatched', 'failed', 'dead_letter')",
            name="outbox_event_status_valid",
        ),
        Index("ix_outbox_events_status_available", "status", "available_at"),
        Index("ix_outbox_events_shop_created", "shop_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    shop_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("shops.id", ondelete="RESTRICT"), nullable=False
    )
    aggregate_type: Mapped[str] = mapped_column(String(64), nullable=False)
    aggregate_id: Mapped[str] = mapped_column(String(64), nullable=False)
    event_type: Mapped[str] = mapped_column(String(80), nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON_VARIANT, nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="pending", server_default=text("'pending'")
    )
    correlation_id: Mapped[str] = mapped_column(String(128), nullable=False)
    available_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        server_default=text("CURRENT_TIMESTAMP"),
    )
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    retry_count: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, default=0, server_default=text("0")
    )
    last_error: Mapped[str | None] = mapped_column(String(500), nullable=True)
    dead_lettered_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        server_default=text("CURRENT_TIMESTAMP"),
    )
