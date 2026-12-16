"""Shop, tenant membership, staff profile, and shop media models."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

from geoalchemy2 import Geography
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import CURRENCY_TYPE, RATE_TYPE, Base, TimestampMixin, utc_now


class Shop(Base, TimestampMixin):
    """Multi-tenant barber shop / studio entity."""

    __tablename__ = "shops"
    __table_args__ = (
        CheckConstraint(
            "business_model IN ('single_cashier', 'chair_rental')",
            name="shop_business_model",
        ),
        CheckConstraint(
            "approval_status IN "
            "('draft', 'pending_review', 'approved', 'rejected', 'suspended', 'closed')",
            name="shop_approval_status",
        ),
        CheckConstraint(
            "booking_approval_mode IN ('auto', 'manual')",
            name="shop_booking_approval_mode",
        ),
        CheckConstraint(
            "location_source IN ('gps', 'manual_pin', 'manual_address')",
            name="shop_location_source",
        ),
        CheckConstraint("default_buffer_minutes >= 0", name="shop_default_buffer_nonneg"),
        Index("ix_shops_city_district_status", "city", "district", "approval_status"),
        Index("ix_shops_location_gist", "location", postgresql_using="gist"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    owner_user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    slug: Mapped[str] = mapped_column(String(180), nullable=False, unique=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    business_model: Mapped[str] = mapped_column(
        String(24),
        nullable=False,
        default="single_cashier",
        server_default=text("'single_cashier'"),
    )
    approval_status: Mapped[str] = mapped_column(
        String(24),
        nullable=False,
        default="draft",
        server_default=text("'draft'"),
    )
    booking_approval_mode: Mapped[str] = mapped_column(
        String(16), nullable=False, default="auto", server_default=text("'auto'")
    )
    timezone: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        default="Europe/Istanbul",
        server_default=text("'Europe/Istanbul'"),
    )
    currency: Mapped[str] = mapped_column(
        CURRENCY_TYPE, nullable=False, default="TRY", server_default=text("'TRY'")
    )
    address_line: Mapped[str] = mapped_column(String(320), nullable=False)
    city: Mapped[str] = mapped_column(String(80), nullable=False)
    district: Mapped[str] = mapped_column(String(80), nullable=False)
    contact_phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    contact_email: Mapped[str | None] = mapped_column(String(254), nullable=True)
    latitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6), nullable=True)
    longitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6), nullable=True)
    location_source: Mapped[str] = mapped_column(
        String(24),
        nullable=False,
        default="manual_address",
        server_default=text("'manual_address'"),
    )
    location: Mapped[Any | None] = mapped_column(
        Geography(geometry_type="POINT", srid=4326, spatial_index=False),
        nullable=True,
    )
    default_buffer_minutes: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, default=5, server_default=text("5")
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ShopMembership(Base, TimestampMixin):
    """Per-shop role membership linking users to shops (owner, manager, staff)."""

    __tablename__ = "shop_memberships"
    __table_args__ = (
        UniqueConstraint("shop_id", "user_id", name="uq_shop_memberships_shop_user"),
        CheckConstraint("role IN ('owner', 'manager', 'staff')", name="shop_membership_role"),
        CheckConstraint(
            "status IN ('invited', 'active', 'suspended', 'left')",
            name="shop_membership_status",
        ),
        Index("ix_shop_memberships_user_id", "user_id"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    shop_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("shops.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    role: Mapped[str] = mapped_column(String(24), nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="invited", server_default=text("'invited'")
    )
    invited_by: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    joined_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class StaffProfile(Base, TimestampMixin):
    """Bookable barber/staff profile scoped to a shop."""

    __tablename__ = "staff_profiles"
    __table_args__ = (
        UniqueConstraint("shop_id", "user_id", name="uq_staff_profiles_shop_user"),
        CheckConstraint(
            "commission_rate IS NULL OR (commission_rate >= 0 AND commission_rate <= 1)",
            name="staff_commission_rate_range",
        ),
        Index("ix_staff_profiles_shop_bookable", "shop_id", "is_bookable"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    shop_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("shops.id", ondelete="CASCADE"), nullable=False
    )
    membership_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("shop_memberships.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    bio: Mapped[str | None] = mapped_column(Text, nullable=True)
    photo_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    is_bookable: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    can_auto_approve: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    commission_rate: Mapped[Decimal | None] = mapped_column(RATE_TYPE, nullable=True)


class ShopMedia(Base):
    """Shop gallery photos and private verification documents."""

    __tablename__ = "shop_media"
    __table_args__ = (
        CheckConstraint(
            "media_type IN ('cover', 'gallery', 'verification_doc')",
            name="shop_media_type",
        ),
        Index("ix_shop_media_shop_order", "shop_id", "sort_order"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    shop_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("shops.id", ondelete="CASCADE"), nullable=False
    )
    media_type: Mapped[str] = mapped_column(String(32), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(512), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(128), nullable=False)
    sort_order: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, default=0, server_default=text("0")
    )
    is_public: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        server_default=text("CURRENT_TIMESTAMP"),
    )


class StaffInvitation(Base):
    """Single-use, time-limited invitation for a user to join a shop as manager or staff."""

    __tablename__ = "staff_invitations"
    __table_args__ = (
        CheckConstraint("role IN ('manager', 'staff')", name="staff_invitation_role"),
        Index("ix_staff_invitations_shop_created", "shop_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    shop_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("shops.id", ondelete="CASCADE"), nullable=False
    )
    invited_by_user_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    role: Mapped[str] = mapped_column(String(24), nullable=False)
    target_phone_hash: Mapped[str | None] = mapped_column(String(128), nullable=True)
    masked_phone: Mapped[str | None] = mapped_column(String(64), nullable=True)
    token_hash: Mapped[str] = mapped_column(String(128), nullable=False, unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    accepted_by_user_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        server_default=text("CURRENT_TIMESTAMP"),
    )


class ShopReport(Base, TimestampMixin):
    """User-submitted report for fake or inaccurate shop profiles."""

    __tablename__ = "shop_reports"
    __table_args__ = (
        CheckConstraint(
            "reason IN "
            "('fake_shop', 'wrong_address', 'wrong_contact', 'inappropriate_content', 'other')",
            name="shop_report_reason",
        ),
        CheckConstraint(
            "status IN ('open', 'under_review', 'resolved_action_taken', 'dismissed')",
            name="shop_report_status",
        ),
        Index("ix_shop_reports_shop_status", "shop_id", "status"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    shop_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("shops.id", ondelete="CASCADE"), nullable=False
    )
    reporter_user_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reason: Mapped[str] = mapped_column(String(40), nullable=False)
    details: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="open", server_default=text("'open'")
    )
    reviewed_by_user_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    resolution_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
