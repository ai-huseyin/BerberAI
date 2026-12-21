"""Pydantic v2 request and response schemas for notifications and waitlist."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field, model_validator


class DevicePushTokenRegisterRequest(BaseModel):
    """Register or refresh a mobile/web push token for the authenticated user."""

    device_id: str = Field(min_length=1, max_length=128)
    platform: Literal["ios", "android", "web"]
    token: str = Field(min_length=8, max_length=512)


class DevicePushTokenResponse(BaseModel):
    """Device push token status response."""

    id: UUID
    user_id: UUID
    device_id: str
    platform: Literal["ios", "android", "web"]
    is_active: bool
    invalidated_at: datetime | None = None
    invalidation_reason: str | None = None
    last_seen_at: datetime


class DevicePushTokenListResponse(BaseModel):
    items: list[DevicePushTokenResponse]


class NotificationPreferenceResponse(BaseModel):
    """User notification channel preferences with transactional/marketing separation."""

    user_id: UUID
    transactional_push_enabled: bool
    transactional_sms_fallback_enabled: bool
    marketing_push_enabled: bool
    marketing_sms_enabled: bool
    marketing_unsubscribed_at: datetime | None = None
    has_sms_phone: bool


class NotificationPreferenceUpdateRequest(BaseModel):
    """Update user notification preferences."""

    transactional_push_enabled: bool | None = None
    transactional_sms_fallback_enabled: bool | None = None
    marketing_push_enabled: bool | None = None
    marketing_sms_enabled: bool | None = None
    sms_phone_e164: str | None = Field(default=None, pattern=r"^\+[1-9]\d{7,14}$")


class NotificationResponse(BaseModel):
    """Notification delivery record."""

    id: UUID
    user_id: UUID
    shop_id: UUID | None = None
    booking_id: UUID | None = None
    channel: str
    category: str
    template_key: str
    status: str
    idempotency_key: str
    payload_json: dict[str, Any] | None = None
    retry_count: int
    last_error: str | None = None
    sent_at: datetime | None = None
    created_at: datetime


class NotificationListResponse(BaseModel):
    items: list[NotificationResponse]


class WaitlistJoinRequest(BaseModel):
    """Join a shop's waitlist for a preferred time window."""

    shop_id: UUID
    staff_profile_id: UUID | None = None
    service_ids: list[UUID] = Field(min_length=1, max_length=10)
    window_start_at: datetime
    window_end_at: datetime
    offer_ttl_minutes: int | None = Field(default=None, ge=1, le=240)

    @model_validator(mode="after")
    def validate_window(self) -> WaitlistJoinRequest:
        if self.window_end_at <= self.window_start_at:
            raise ValueError("window_end_at must be after window_start_at")
        return self


class WaitlistEntryResponse(BaseModel):
    """Waitlist entry representation."""

    id: UUID
    shop_id: UUID
    customer_user_id: UUID
    staff_profile_id: UUID | None = None
    service_ids: list[UUID]
    window_start_at: datetime
    window_end_at: datetime
    offer_ttl_minutes: int
    status: str
    offered_at: datetime | None = None
    offer_expires_at: datetime | None = None
    accepted_booking_id: UUID | None = None
    created_at: datetime


class WaitlistOfferResponse(BaseModel):
    """Time-limited waitlist slot offer."""

    id: UUID
    waitlist_entry_id: UUID
    shop_id: UUID
    staff_profile_id: UUID
    customer_user_id: UUID
    slot_start_at: datetime
    slot_end_at: datetime
    status: str
    expires_at: datetime
    accepted_at: datetime | None = None
    booking_id: UUID | None = None


class WaitlistMyListResponse(BaseModel):
    entries: list[WaitlistEntryResponse]
    offers: list[WaitlistOfferResponse]


class OutboxDeadLetterItem(BaseModel):
    """Dead-lettered outbox event summary for operational monitoring."""

    id: UUID
    shop_id: UUID
    aggregate_type: str
    aggregate_id: str
    event_type: str
    status: str
    retry_count: int
    last_error: str | None = None
    dead_lettered_at: datetime | None = None
    created_at: datetime


class DeadLetterReportResponse(BaseModel):
    outbox_dead_letters: list[OutboxDeadLetterItem]
    failed_notifications: list[NotificationResponse]
