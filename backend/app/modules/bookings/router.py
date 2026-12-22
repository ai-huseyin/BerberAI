"""FastAPI router for Phase 06 availability slots, booking creation, listing, and transitions."""

from __future__ import annotations

from datetime import date, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Request, Response, status
from sqlalchemy.orm import Session

from app.core.api_standards import get_correlation_id
from app.db.session import get_db_session
from app.modules.bookings.schemas import (
    BookingCreateRequest,
    BookingListResponse,
    BookingRescheduleRequest,
    BookingResponse,
    BookingTransitionRequest,
    ShopSlotsAvailabilityResponse,
)
from app.modules.bookings.service import BookingService
from app.modules.identity.dependencies import AuthContext, get_auth_context, require_shop_membership
from app.modules.shops.models import ShopMembership

bookings_router = APIRouter(tags=["bookings"])


def get_booking_service(
    db: Annotated[Session, Depends(get_db_session)],
) -> BookingService:
    return BookingService(db=db)


@bookings_router.get(
    "/shops/{shop_id}/availability/slots",
    response_model=ShopSlotsAvailabilityResponse,
    summary="List bookable [start, end) slots for a shop, date, and service selection",
)
def get_shop_available_slots(
    shop_id: UUID,
    target_date: Annotated[date, Query(alias="date")],
    service_ids: Annotated[list[UUID], Query(min_length=1, max_length=10)],
    booking_service: Annotated[BookingService, Depends(get_booking_service)],
    staff_profile_id: UUID | None = None,
    slot_step_minutes: Annotated[int, Query(ge=5, le=120)] = 15,
) -> ShopSlotsAvailabilityResponse:
    return booking_service.list_available_slots(
        shop_id,
        target_date,
        service_ids,
        staff_profile_id=staff_profile_id,
        slot_step_minutes=slot_step_minutes,
    )


@bookings_router.post(
    "/bookings",
    status_code=status.HTTP_201_CREATED,
    response_model=BookingResponse,
    summary="Create a booking atomically with server-computed pricing and idempotency",
)
def create_booking(
    payload: BookingCreateRequest,
    request: Request,
    response: Response,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    booking_service: Annotated[BookingService, Depends(get_booking_service)],
    idempotency_key: str = Header(..., alias="Idempotency-Key", min_length=1, max_length=128),
) -> BookingResponse:
    booking, is_replay = booking_service.create_booking(
        auth.user.id,
        payload,
        idempotency_key,
        correlation_id=get_correlation_id(request),
    )
    response.status_code = status.HTTP_200_OK if is_replay else status.HTTP_201_CREATED
    return booking


@bookings_router.get(
    "/bookings/me",
    response_model=BookingListResponse,
    summary="List authenticated customer's upcoming or historical bookings",
)
def list_my_bookings(
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    booking_service: Annotated[BookingService, Depends(get_booking_service)],
    status_filter: Annotated[str | None, Query(alias="status")] = None,
    upcoming_only: bool = False,
    history_only: bool = False,
) -> BookingListResponse:
    return booking_service.list_customer_bookings(
        auth.user.id,
        status_filter=status_filter,
        upcoming_only=upcoming_only,
        history_only=history_only,
    )


@bookings_router.get(
    "/shops/{shop_id}/bookings",
    response_model=BookingListResponse,
    summary="List bookings for a shop (owner/manager see all; staff see own)",
)
def list_shop_bookings(
    shop_id: UUID,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    membership: Annotated[ShopMembership, Depends(require_shop_membership())],
    booking_service: Annotated[BookingService, Depends(get_booking_service)],
    staff_profile_id: UUID | None = None,
    status_filter: Annotated[str | None, Query(alias="status")] = None,
    from_at: datetime | None = None,
    to_at: datetime | None = None,
) -> BookingListResponse:
    return booking_service.list_shop_bookings(
        shop_id,
        auth.user.id,
        membership,
        staff_profile_id=staff_profile_id,
        status_filter=status_filter,
        from_at=from_at,
        to_at=to_at,
    )


@bookings_router.get(
    "/bookings/{booking_id}",
    response_model=BookingResponse,
    summary="Get booking details including immutable item and policy snapshots",
)
def get_booking_detail(
    booking_id: UUID,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    booking_service: Annotated[BookingService, Depends(get_booking_service)],
) -> BookingResponse:
    return booking_service.get_booking_detail(booking_id, auth.user.id)


@bookings_router.post(
    "/bookings/{booking_id}/confirm",
    response_model=BookingResponse,
    summary="Confirm a pending booking (shop owner/manager/assigned staff)",
)
def confirm_booking(
    booking_id: UUID,
    request: Request,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    booking_service: Annotated[BookingService, Depends(get_booking_service)],
) -> BookingResponse:
    return booking_service.transition_booking(
        booking_id,
        auth.user.id,
        "confirmed",
        correlation_id=get_correlation_id(request),
    )


@bookings_router.post(
    "/bookings/{booking_id}/reject",
    response_model=BookingResponse,
    summary="Reject a pending booking (shop owner/manager/assigned staff)",
)
def reject_booking(
    booking_id: UUID,
    request: Request,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    booking_service: Annotated[BookingService, Depends(get_booking_service)],
    payload: BookingTransitionRequest | None = None,
) -> BookingResponse:
    return booking_service.transition_booking(
        booking_id,
        auth.user.id,
        "rejected",
        reason=payload.reason if payload else None,
        correlation_id=get_correlation_id(request),
    )


@bookings_router.post(
    "/bookings/{booking_id}/cancel",
    response_model=BookingResponse,
    summary="Cancel a booking as customer or shop",
)
def cancel_booking(
    booking_id: UUID,
    request: Request,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    booking_service: Annotated[BookingService, Depends(get_booking_service)],
    payload: BookingTransitionRequest | None = None,
) -> BookingResponse:
    return booking_service.cancel_booking_auto_actor(
        booking_id,
        auth.user.id,
        reason=payload.reason if payload else None,
        correlation_id=get_correlation_id(request),
    )


@bookings_router.post(
    "/bookings/{booking_id}/complete",
    response_model=BookingResponse,
    summary="Mark a confirmed booking as completed",
)
def complete_booking(
    booking_id: UUID,
    request: Request,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    booking_service: Annotated[BookingService, Depends(get_booking_service)],
) -> BookingResponse:
    return booking_service.transition_booking(
        booking_id,
        auth.user.id,
        "completed",
        correlation_id=get_correlation_id(request),
    )


@bookings_router.post(
    "/bookings/{booking_id}/no-show",
    response_model=BookingResponse,
    summary="Mark a confirmed booking as no-show",
)
def mark_no_show_booking(
    booking_id: UUID,
    request: Request,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    booking_service: Annotated[BookingService, Depends(get_booking_service)],
    payload: BookingTransitionRequest | None = None,
) -> BookingResponse:
    return booking_service.transition_booking(
        booking_id,
        auth.user.id,
        "no_show",
        reason=payload.reason if payload else None,
        correlation_id=get_correlation_id(request),
    )


@bookings_router.post(
    "/bookings/{booking_id}/reschedule",
    response_model=BookingResponse,
    summary="One-time reschedule of a confirmed booking to an available slot",
)
def reschedule_booking(
    booking_id: UUID,
    payload: BookingRescheduleRequest,
    request: Request,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    booking_service: Annotated[BookingService, Depends(get_booking_service)],
) -> BookingResponse:
    return booking_service.reschedule_booking(
        booking_id,
        auth.user.id,
        payload.new_start_at,
        reason=payload.reason,
        correlation_id=get_correlation_id(request),
    )
