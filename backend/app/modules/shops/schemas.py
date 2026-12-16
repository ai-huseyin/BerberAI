"""Pydantic schemas for Phase 04 shop, staff, invitation, media, and moderation APIs."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

from app.core.api_standards import PaginatedResponse

LocationSource = Literal["gps", "manual_pin", "manual_address"]
ShopApprovalStatus = Literal[
    "draft",
    "pending_review",
    "approved",
    "rejected",
    "suspended",
    "closed",
]
ShopBusinessModel = Literal["single_cashier", "chair_rental"]
BookingApprovalMode = Literal["auto", "manual"]
ShopMediaType = Literal["cover", "gallery", "verification_doc"]
ShopRole = Literal["owner", "manager", "staff"]
InviteRole = Literal["manager", "staff"]
ReportReason = Literal[
    "fake_shop",
    "wrong_address",
    "wrong_contact",
    "inappropriate_content",
    "other",
]


class PublicMediaItem(BaseModel):
    """Publicly visible shop media item with time-limited signed URL."""

    id: UUID
    media_type: Literal["cover", "gallery"]
    mime_type: str
    sort_order: int
    signed_url: str
    expires_at: datetime


class PublicStaffSummary(BaseModel):
    """Customer-facing bookable barber summary (excludes private/financial fields)."""

    id: UUID
    display_name: str
    bio: str | None = None
    photo_url: str | None = None


class ShopPublicSummary(BaseModel):
    """Public shop summary for customer discovery listings."""

    id: UUID
    name: str
    slug: str
    business_model: ShopBusinessModel
    timezone: str
    city: str
    district: str
    latitude: Decimal | None = None
    longitude: Decimal | None = None
    location_source: LocationSource
    distance_meters: float | None = Field(default=None, ge=0.0)


class ShopPublicDetail(ShopPublicSummary):
    """Customer-facing shop detail page (only publishable fields)."""

    description: str | None = None
    address_line: str
    contact_phone: str | None = None
    media: list[PublicMediaItem]
    staff: list[PublicStaffSummary]


class ShopCreateRequest(BaseModel):
    """Create a new barber shop (starts in draft status)."""

    name: str = Field(min_length=2, max_length=160)
    description: str | None = Field(default=None, max_length=2000)
    business_model: ShopBusinessModel = "single_cashier"
    booking_approval_mode: BookingApprovalMode = "auto"
    timezone: str = Field(default="Europe/Istanbul", min_length=3, max_length=64)
    address_line: str = Field(min_length=5, max_length=320)
    city: str = Field(min_length=2, max_length=80)
    district: str = Field(min_length=2, max_length=80)
    contact_phone: str | None = Field(default=None, max_length=32)
    contact_email: str | None = Field(default=None, max_length=254)
    latitude: Decimal | None = Field(default=None, ge=Decimal("-90"), le=Decimal("90"))
    longitude: Decimal | None = Field(default=None, ge=Decimal("-180"), le=Decimal("180"))
    location_source: LocationSource = "manual_address"

    @model_validator(mode="after")
    def validate_coordinates_pair(self) -> ShopCreateRequest:
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("latitude and longitude must both be provided or both omitted")
        if self.location_source in ("gps", "manual_pin") and self.latitude is None:
            raise ValueError(f"location_source '{self.location_source}' requires coordinates")
        return self


class ShopUpdateRequest(BaseModel):
    """Partial update of shop profile details."""

    name: str | None = Field(default=None, min_length=2, max_length=160)
    description: str | None = Field(default=None, max_length=2000)
    business_model: ShopBusinessModel | None = None
    booking_approval_mode: BookingApprovalMode | None = None
    timezone: str | None = Field(default=None, min_length=3, max_length=64)
    contact_phone: str | None = Field(default=None, max_length=32)
    contact_email: str | None = Field(default=None, max_length=254)


class ShopLocationUpdateRequest(BaseModel):
    """Update shop address and/or GPS or manual-pin coordinates."""

    address_line: str = Field(min_length=5, max_length=320)
    city: str = Field(min_length=2, max_length=80)
    district: str = Field(min_length=2, max_length=80)
    latitude: Decimal | None = Field(default=None, ge=Decimal("-90"), le=Decimal("90"))
    longitude: Decimal | None = Field(default=None, ge=Decimal("-180"), le=Decimal("180"))
    location_source: LocationSource = "manual_address"

    @model_validator(mode="after")
    def validate_coordinates_pair(self) -> ShopLocationUpdateRequest:
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("latitude and longitude must both be provided or both omitted")
        if self.location_source in ("gps", "manual_pin") and self.latitude is None:
            raise ValueError(f"location_source '{self.location_source}' requires coordinates")
        return self


class ShopInternalResponse(BaseModel):
    """Internal shop representation for owner, manager, and platform admin."""

    id: UUID
    owner_user_id: UUID
    name: str
    slug: str
    description: str | None
    business_model: str
    approval_status: str
    booking_approval_mode: str
    timezone: str
    currency: str
    address_line: str
    city: str
    district: str
    contact_phone: str | None
    contact_email: str | None
    latitude: Decimal | None
    longitude: Decimal | None
    location_source: str
    default_buffer_minutes: int
    is_active: bool
    created_at: datetime
    updated_at: datetime


class ShopMediaUploadRequest(BaseModel):
    """Base64-encoded media upload validated via magic bytes and EXIF stripping."""

    media_type: ShopMediaType
    content_type: str = Field(min_length=3, max_length=128)
    content_base64: str = Field(min_length=4)
    sort_order: int = Field(default=0, ge=0, le=100)
    is_public: bool = True


class ShopMediaResponse(BaseModel):
    """Uploaded shop media metadata and time-limited signed URL."""

    id: UUID
    shop_id: UUID
    media_type: str
    mime_type: str
    sort_order: int
    is_public: bool
    signed_url: str
    expires_at: datetime
    created_at: datetime


class StaffInviteCreateRequest(BaseModel):
    """Create a single-use, time-limited invitation for manager or staff."""

    role: InviteRole = "staff"
    target_phone: str | None = Field(default=None, max_length=32)


class StaffInviteCreateResponse(BaseModel):
    """Invitation details including one-time invite token/link."""

    invitation_id: UUID
    shop_id: UUID
    role: str
    invite_token: str
    invite_link: str
    expires_at: datetime
    masked_phone: str | None = None


class StaffInviteAcceptRequest(BaseModel):
    """Accept an invitation token as an authenticated user."""

    invite_token: str = Field(min_length=12, max_length=128)
    display_name: str = Field(min_length=2, max_length=120)


class ShopMemberResponse(BaseModel):
    """Shop member and optional staff profile view (commission_rate redacted unless authorized)."""

    membership_id: UUID
    shop_id: UUID
    user_id: UUID
    role: str
    status: str
    joined_at: datetime | None
    staff_profile_id: UUID | None = None
    display_name: str | None = None
    bio: str | None = None
    photo_url: str | None = None
    is_bookable: bool | None = None
    can_auto_approve: bool | None = None
    commission_rate: Decimal | None = None


class MyShopMembershipResponse(BaseModel):
    """Shop membership summary for the authenticated user (supports multi-shop staff)."""

    membership_id: UUID
    shop_id: UUID
    shop_name: str
    shop_slug: str
    role: str
    status: str
    joined_at: datetime | None


class StaffProfileUpdateRequest(BaseModel):
    """Update a staff member's profile (fields restricted by caller role)."""

    display_name: str | None = Field(default=None, min_length=2, max_length=120)
    bio: str | None = Field(default=None, max_length=1000)
    photo_url: str | None = Field(default=None, max_length=512)
    is_bookable: bool | None = None
    can_auto_approve: bool | None = None
    commission_rate: Decimal | None = Field(default=None, ge=Decimal("0"), le=Decimal("1"))


class OwnershipTransferRequest(BaseModel):
    """Transfer shop ownership to another active member of the same shop."""

    target_user_id: UUID


class ShopCloseRequest(BaseModel):
    """Close a shop (soft-delete + deactivate)."""

    reason: str = Field(min_length=3, max_length=500)


class ShopReportCreateRequest(BaseModel):
    """Report a shop for fake or inaccurate information."""

    reason: ReportReason
    details: str | None = Field(default=None, max_length=1000)


class ShopReportResponse(BaseModel):
    """Shop moderation report view."""

    id: UUID
    shop_id: UUID
    reason: str
    details: str | None
    status: str
    resolution_note: str | None
    created_at: datetime
    reviewed_at: datetime | None


class AdminShopReportResolveRequest(BaseModel):
    """Admin decision on a shop report."""

    decision: Literal["resolved_action_taken", "dismissed"]
    suspend_shop: bool = False
    resolution_note: str = Field(min_length=3, max_length=1000)


class AdminShopApprovalRequest(BaseModel):
    """Admin approval or suspension decision on a shop."""

    approval_status: Literal["approved", "rejected", "suspended"]
    note: str | None = Field(default=None, max_length=500)


ShopPublicPage = PaginatedResponse[ShopPublicSummary]
