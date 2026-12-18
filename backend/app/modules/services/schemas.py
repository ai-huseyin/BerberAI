"""Pydantic schemas for Phase 05 service catalog, staff-service mapping, and combinations."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator


class ServiceCategory(StrEnum):
    """Supported barber/grooming service categories."""

    HAIR = "hair"
    BEARD = "beard"
    WASH = "wash"
    BLOWDRY = "blowdry"
    WAX = "wax"
    SKINCARE = "skincare"
    COLORING = "coloring"
    GENERAL = "general"


class AffectedBookingSummary(BaseModel):
    """Summary of an existing active booking impacted by a catalog or schedule change."""

    booking_id: UUID
    staff_profile_id: UUID
    status: str
    start_at: datetime
    end_at: datetime


class ServiceCreateRequest(BaseModel):
    """Create a shop-scoped service."""

    name: str = Field(min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=1000)
    category: ServiceCategory = ServiceCategory.GENERAL
    duration_minutes: int = Field(gt=0, le=600)
    buffer_minutes: int = Field(default=5, ge=0, le=120)
    price_amount: Decimal = Field(ge=Decimal("0.00"), max_digits=12, decimal_places=2)
    currency: str = Field(default="TRY", min_length=3, max_length=3)
    is_active: bool = True
    sort_order: int = Field(default=0, ge=0, le=1000)

    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, v: str) -> str:
        return v.strip().upper()


class ServiceUpdateRequest(BaseModel):
    """Update a shop-scoped service with explicit impact confirmation."""

    name: str | None = Field(default=None, min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=1000)
    category: ServiceCategory | None = None
    duration_minutes: int | None = Field(default=None, gt=0, le=600)
    buffer_minutes: int | None = Field(default=None, ge=0, le=120)
    price_amount: Decimal | None = Field(
        default=None, ge=Decimal("0.00"), max_digits=12, decimal_places=2
    )
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    is_active: bool | None = None
    sort_order: int | None = Field(default=None, ge=0, le=1000)
    acknowledge_affected_bookings: bool = False

    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, v: str | None) -> str | None:
        return v.strip().upper() if v is not None else None


class ServiceResponse(BaseModel):
    """Service catalog response."""

    id: UUID
    shop_id: UUID
    name: str
    description: str | None
    category: str
    duration_minutes: int
    buffer_minutes: int
    price_amount: Decimal
    currency: str
    is_active: bool
    sort_order: int
    created_at: datetime
    updated_at: datetime
    affected_bookings: list[AffectedBookingSummary] = Field(default_factory=list)


class StaffServiceAssignRequest(BaseModel):
    """Assign or update a staff member's capability and optional price/duration override."""

    service_id: UUID
    custom_duration_minutes: int | None = Field(default=None, gt=0, le=600)
    custom_price_amount: Decimal | None = Field(
        default=None, ge=Decimal("0.00"), max_digits=12, decimal_places=2
    )
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    is_active: bool = True
    acknowledge_affected_bookings: bool = False

    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, v: str | None) -> str | None:
        return v.strip().upper() if v is not None else None


class StaffServiceResponse(BaseModel):
    """Resolved staff-service capability with effective duration and price."""

    id: UUID
    shop_id: UUID
    staff_profile_id: UUID
    service_id: UUID
    service_name: str
    effective_duration_minutes: int
    effective_price_amount: Decimal
    custom_duration_minutes: int | None
    custom_price_amount: Decimal | None
    currency: str
    is_active: bool
    affected_bookings: list[AffectedBookingSummary] = Field(default_factory=list)


class CombinationItemInput(BaseModel):
    """Single step inside a service combination."""

    service_id: UUID
    sequence_order: int = Field(ge=0, le=100)
    parallel_group: int | None = Field(default=None, ge=0, le=100)


class ServiceCombinationCreateRequest(BaseModel):
    """Create a named service combination with ordered/parallel steps."""

    name: str = Field(min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=1000)
    is_active: bool = True
    sort_order: int = Field(default=0, ge=0, le=1000)
    items: list[CombinationItemInput] = Field(min_length=1, max_length=10)


class ServiceCombinationItemResponse(BaseModel):
    """Resolved combination step."""

    service_id: UUID
    service_name: str
    sequence_order: int
    parallel_group: int | None
    effective_duration_minutes: int
    buffer_minutes: int
    effective_price_amount: Decimal
    currency: str


class ServiceCombinationResponse(BaseModel):
    """Service combination with computed sequential/parallel totals."""

    id: UUID
    shop_id: UUID
    name: str
    description: str | None
    is_active: bool
    sort_order: int
    total_duration_minutes: int
    total_buffer_minutes: int
    total_price_amount: Decimal
    currency: str
    items: list[ServiceCombinationItemResponse]


class CombinationQuoteRequest(BaseModel):
    """Request to compute duration, price, and snapshot preview for a combination."""

    staff_profile_id: UUID | None = None
    combination_id: UUID | None = None
    items: list[CombinationItemInput] | None = Field(default=None, min_length=1, max_length=10)

    @model_validator(mode="after")
    def check_source(self) -> CombinationQuoteRequest:
        if self.combination_id is None and not self.items:
            raise ValueError("Either combination_id or items must be provided.")
        if self.combination_id is not None and self.items is not None:
            raise ValueError("Provide either combination_id or items, not both.")
        return self


class BookingSnapshotItemPreview(BaseModel):
    """Immutable line-item snapshot ready for Phase 06 booking persistence."""

    service_id: UUID
    service_name_snapshot: str
    duration_minutes_snapshot: int
    unit_price_snapshot: Decimal
    currency: str
    sort_order: int
    parallel_group: int | None = None


class BookingSnapshotPreview(BaseModel):
    """Authoritative server-computed booking snapshot."""

    shop_id: UUID
    staff_profile_id: UUID | None
    shop_timezone: str
    total_service_minutes: int
    buffer_minutes: int
    subtotal_amount: Decimal
    currency: str
    items: list[BookingSnapshotItemPreview]
