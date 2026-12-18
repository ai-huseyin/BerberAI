"""Service catalog and staff-service assignment models."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import CURRENCY_TYPE, MONEY_TYPE, Base, TimestampMixin, utc_now


class Service(Base, TimestampMixin):
    """Shop-scoped service catalog item."""

    __tablename__ = "services"
    __table_args__ = (
        CheckConstraint("duration_minutes > 0", name="service_duration_positive"),
        CheckConstraint("buffer_minutes >= 0", name="service_buffer_nonneg"),
        CheckConstraint("price_amount >= 0", name="service_price_nonneg"),
        Index("ix_services_shop_active", "shop_id", "is_active"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    shop_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("shops.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    category: Mapped[str] = mapped_column(
        String(64), nullable=False, default="general", server_default=text("'general'")
    )
    duration_minutes: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    buffer_minutes: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, default=5, server_default=text("5")
    )
    price_amount: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    currency: Mapped[str] = mapped_column(
        CURRENCY_TYPE, nullable=False, default="TRY", server_default=text("'TRY'")
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    sort_order: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, default=0, server_default=text("0")
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class StaffService(Base):
    """Mapping of which staff profile can perform which service (with optional override)."""

    __tablename__ = "staff_services"
    __table_args__ = (
        UniqueConstraint(
            "staff_profile_id",
            "service_id",
            name="uq_staff_services_staff_service",
        ),
        CheckConstraint(
            "custom_duration_minutes IS NULL OR custom_duration_minutes > 0",
            name="staff_service_custom_duration_positive",
        ),
        CheckConstraint(
            "custom_price_amount IS NULL OR custom_price_amount >= 0",
            name="staff_service_custom_price_nonneg",
        ),
        Index("ix_staff_services_shop_id", "shop_id"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    shop_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("shops.id", ondelete="CASCADE"), nullable=False
    )
    staff_profile_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("staff_profiles.id", ondelete="CASCADE"), nullable=False
    )
    service_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("services.id", ondelete="CASCADE"), nullable=False
    )
    custom_duration_minutes: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    custom_price_amount: Mapped[Decimal | None] = mapped_column(MONEY_TYPE, nullable=True)
    currency: Mapped[str] = mapped_column(
        CURRENCY_TYPE, nullable=False, default="TRY", server_default=text("'TRY'")
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        server_default=text("CURRENT_TIMESTAMP"),
    )


class ServiceCombination(Base, TimestampMixin):
    """Shop-defined combination of services with explicit execution order & concurrency."""

    __tablename__ = "service_combinations"
    __table_args__ = (Index("ix_service_combinations_shop_active", "shop_id", "is_active"),)

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    shop_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("shops.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    sort_order: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, default=0, server_default=text("0")
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ServiceCombinationItem(Base):
    """Ordered service step inside a ServiceCombination, with optional parallel_group."""

    __tablename__ = "service_combination_items"
    __table_args__ = (
        UniqueConstraint(
            "combination_id",
            "service_id",
            name="uq_service_combo_items_combo_service",
        ),
        CheckConstraint("sequence_order >= 0", name="service_combo_item_seq_nonneg"),
        CheckConstraint(
            "parallel_group IS NULL OR parallel_group >= 0",
            name="service_combo_item_parallel_group_nonneg",
        ),
        Index("ix_service_combo_items_combo_seq", "combination_id", "sequence_order"),
        Index("ix_service_combo_items_shop_id", "shop_id"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    shop_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("shops.id", ondelete="CASCADE"), nullable=False
    )
    combination_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("service_combinations.id", ondelete="CASCADE"),
        nullable=False,
    )
    service_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("services.id", ondelete="CASCADE"), nullable=False
    )
    sequence_order: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    parallel_group: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        server_default=text("CURRENT_TIMESTAMP"),
    )
