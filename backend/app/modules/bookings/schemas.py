"""Pydantic request and response schemas for Phase 06 booking engine and availability."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.core.api_standards import MoneyAmount


class HairModelSnapshot(BaseModel):
    """Optional hair model / style reference captured on booking creation."""

    style_name: str = Field(min_length=1, max_length=120)
    reference_code: str | None = Field(default=None, max_length=64)
    notes: str | None = Field(default=None, max_length=240)


class CancellationPolicySnapshot(BaseModel):
    """Authoritative cancellation and no-show policy snapshot bound to a booking."""

    free_cancel_before_minutes: int = Field(default=120, ge=0)
    reschedule_before_minutes: int = Field(default=120, ge=0)
    late_cancel_fee_percent: int = Field(default=0, ge=0, le=100)
    no_show_grace_minutes: int = Field(default=10, ge=0)
    allow_reschedule: bool = True
    max_reschedules: int = Field(default=1, ge=0, le=1)
    deposit_required: bool = False
    deposit_rate: str = "0.2000"
    deposit_reason: str | None = None


class BookingCreateRequest(BaseModel):
    """Client booking payload; server recomputes prices, durations, and eligibility."""

    shop_id: UUID
    staff_profile_id: UUID | None = None
    service_ids: list[UUID] = Field(min_length=1, max_length=10)
    start_at: datetime
    booking_source: Literal["app", "walk_in"] = "app"
    hair_model: HairModelSnapshot | None = None


class BookingItemResponse(BaseModel):
    """Immutable service line-item snapshot returned with a booking."""

    id: UUID
    service_id: UUID
    service_name_snapshot: str
    duration_minutes_snapshot: int = Field(gt=0)
    unit_price: MoneyAmount
    sort_order: int = Field(ge=0)


class BookingResponse(BaseModel):
    """Authoritative booking representation."""

    id: UUID
    shop_id: UUID
    customer_user_id: UUID
    staff_profile_id: UUID
    staff_display_name_snapshot: str | None = None
    status: str
    booking_source: str
    start_at: datetime
    end_at: datetime
    blocked_end_at: datetime
    shop_timezone: str
    total_service_minutes: int = Field(gt=0)
    buffer_minutes: int = Field(ge=0)
    subtotal: MoneyAmount
    reschedule_count: int = Field(ge=0, le=1)
    pending_expires_at: datetime | None = None
    is_late_cancellation: bool = False
    cancellation_reason: str | None = None
    cancelled_at: datetime | None = None
    completed_at: datetime | None = None
    hair_model_snapshot: HairModelSnapshot | None = None
    cancellation_policy_snapshot: CancellationPolicySnapshot | None = None
    items: list[BookingItemResponse] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class BookingListResponse(BaseModel):
    """Paginated/filtered booking list response."""

    items: list[BookingResponse]
    total: int = Field(ge=0)


class BookingTransitionRequest(BaseModel):
    """Optional reason payload for reject/cancel/no-show transitions."""

    reason: str | None = Field(default=None, max_length=240)


class BookingRescheduleRequest(BaseModel):
    """One-time customer/shop booking reschedule request."""

    new_start_at: datetime
    reason: str | None = Field(default=None, max_length=240)


class SlotAvailabilityItem(BaseModel):
    """Bookable [start, end) slot for a specific staff member."""

    staff_profile_id: UUID
    staff_display_name: str
    start_at_utc: datetime
    end_at_utc: datetime
    blocked_end_at_utc: datetime
    local_start: datetime
    local_end: datetime


class ShopSlotsAvailabilityResponse(BaseModel):
    """Available booking slots for a shop/date/service selection."""

    shop_id: UUID
    date: date
    shop_timezone: str
    total_service_minutes: int = Field(gt=0)
    buffer_minutes: int = Field(ge=0)
    subtotal: MoneyAmount
    slots: list[SlotAvailabilityItem]
