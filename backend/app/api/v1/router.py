"""API v1 router and Phase 02 contract schemas."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.core.api_standards import (
    ErrorEnvelope,
    MoneyAmount,
)
from app.modules.admin.router import (
    admin_router,
    shop_analytics_router,
    support_router,
)
from app.modules.ar_try_on.router import ar_try_on_router
from app.modules.bookings.router import bookings_router
from app.modules.identity.router import auth_router
from app.modules.notifications.router import (
    admin_notifications_router,
    notifications_router,
    waitlist_router,
)
from app.modules.payments.router import payments_router
from app.modules.reviews.router import admin_reviews_router, reviews_router
from app.modules.scheduling.router import scheduling_router
from app.modules.services.router import services_router
from app.modules.shops.router import admin_shops_router, media_router, shops_router
from app.modules.style_assistant.router import style_assistant_router
from app.modules.trust_loyalty.router import trust_loyalty_router

api_v1_router = APIRouter(
    prefix="/api/v1",
    responses={
        400: {"model": ErrorEnvelope, "description": "Bad request"},
        401: {"model": ErrorEnvelope, "description": "Unauthorized"},
        403: {"model": ErrorEnvelope, "description": "Forbidden"},
        404: {"model": ErrorEnvelope, "description": "Not found"},
        409: {"model": ErrorEnvelope, "description": "Conflict"},
        422: {"model": ErrorEnvelope, "description": "Validation error"},
        500: {"model": ErrorEnvelope, "description": "Internal server error"},
    },
)
api_v1_router.include_router(auth_router)
api_v1_router.include_router(shops_router)
api_v1_router.include_router(media_router)
api_v1_router.include_router(admin_shops_router)
api_v1_router.include_router(services_router)
api_v1_router.include_router(scheduling_router)
api_v1_router.include_router(bookings_router)
api_v1_router.include_router(reviews_router)
api_v1_router.include_router(admin_reviews_router)
api_v1_router.include_router(notifications_router)
api_v1_router.include_router(waitlist_router)
api_v1_router.include_router(admin_notifications_router)
api_v1_router.include_router(payments_router)
api_v1_router.include_router(trust_loyalty_router)
api_v1_router.include_router(admin_router)
api_v1_router.include_router(support_router)
api_v1_router.include_router(shop_analytics_router)
api_v1_router.include_router(style_assistant_router)
api_v1_router.include_router(ar_try_on_router)


class BusinessModel(StrEnum):
    """Supported shop business models."""

    SINGLE_CASHIER = "single_cashier"
    CHAIR_RENTAL = "chair_rental"


class BookingStatus(StrEnum):
    """Authoritative booking lifecycle states."""

    PENDING = "pending"
    CONFIRMED = "confirmed"
    REJECTED = "rejected"
    EXPIRED = "expired"
    CANCELLED_BY_CUSTOMER = "cancelled_by_customer"
    CANCELLED_BY_SHOP = "cancelled_by_shop"
    COMPLETED = "completed"
    NO_SHOW = "no_show"


class PaymentStatus(StrEnum):
    """Authoritative payment lifecycle states."""

    INITIATED = "initiated"
    REQUIRES_ACTION = "requires_action"
    AUTHORIZED = "authorized"
    CAPTURED = "captured"
    PARTIALLY_REFUNDED = "partially_refunded"
    REFUNDED = "refunded"
    FAILED = "failed"
    CANCELLED = "cancelled"


class ShopSummaryContract(BaseModel):
    """Public shop summary contract for discovery listings."""

    id: UUID
    name: str
    slug: str
    business_model: BusinessModel
    timezone: str
    city: str
    district: str
    distance_meters: float | None = Field(default=None, ge=0.0)


class ServiceSummaryContract(BaseModel):
    """Service catalog item contract."""

    id: UUID
    shop_id: UUID
    name: str
    duration_minutes: int = Field(gt=0)
    buffer_minutes: int = Field(ge=0)
    price: MoneyAmount


class BookingCreateContract(BaseModel):
    """Client request payload to create a booking (server computes price and duration)."""

    shop_id: UUID
    staff_profile_id: UUID | None = None
    service_ids: list[UUID] = Field(min_length=1, max_length=10)
    start_at: datetime


class BookingContract(BaseModel):
    """Authoritative booking response contract."""

    id: UUID
    shop_id: UUID
    customer_user_id: UUID
    staff_profile_id: UUID
    status: BookingStatus
    start_at: datetime
    end_at: datetime
    blocked_end_at: datetime
    shop_timezone: str
    total_service_minutes: int = Field(gt=0)
    buffer_minutes: int = Field(ge=0)
    subtotal: MoneyAmount
    reschedule_count: int = Field(ge=0, le=1)


class ContractMetaResponse(BaseModel):
    """API v1 contract metadata."""

    api_version: str = "v1"
    schema_version: str = "2026-12-15"
    booking_states: list[BookingStatus]
    payment_states: list[PaymentStatus]


@api_v1_router.get(
    "/meta/contract",
    tags=["contract"],
    response_model=ContractMetaResponse,
    summary="Return API v1 contract metadata and state machine enums",
)
def get_contract_metadata() -> ContractMetaResponse:
    """Expose API v1 contract metadata for client verification."""
    return ContractMetaResponse(
        booking_states=list(BookingStatus),
        payment_states=list(PaymentStatus),
    )
