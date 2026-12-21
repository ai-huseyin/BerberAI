"""FastAPI routers for Phase 09 notifications, device tokens, preferences, and waitlist."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.core.api_standards import get_correlation_id
from app.db.session import get_db_session
from app.modules.bookings.schemas import BookingResponse
from app.modules.identity.dependencies import (
    AuthContext,
    get_auth_context,
    require_platform_roles,
)
from app.modules.notifications.providers import (
    InMemoryNotificationSmsProvider,
    InMemoryPushProvider,
    NotificationSmsProvider,
    PushProvider,
)
from app.modules.notifications.schemas import (
    DeadLetterReportResponse,
    DevicePushTokenListResponse,
    DevicePushTokenRegisterRequest,
    DevicePushTokenResponse,
    NotificationListResponse,
    NotificationPreferenceResponse,
    NotificationPreferenceUpdateRequest,
    WaitlistEntryResponse,
    WaitlistJoinRequest,
    WaitlistMyListResponse,
)
from app.modules.notifications.service import NotificationService, WaitlistService

notifications_router = APIRouter(prefix="/notifications", tags=["notifications"])
waitlist_router = APIRouter(prefix="/waitlist", tags=["waitlist"])
admin_notifications_router = APIRouter(
    prefix="/admin/notifications", tags=["admin-notifications"]
)

_DEFAULT_PUSH_PROVIDER = InMemoryPushProvider()
_DEFAULT_SMS_PROVIDER = InMemoryNotificationSmsProvider()


def get_push_provider() -> PushProvider:
    return _DEFAULT_PUSH_PROVIDER


def get_notification_sms_provider() -> NotificationSmsProvider:
    return _DEFAULT_SMS_PROVIDER


def get_notification_service(
    db: Annotated[Session, Depends(get_db_session)],
    push_provider: Annotated[PushProvider, Depends(get_push_provider)],
    sms_provider: Annotated[NotificationSmsProvider, Depends(get_notification_sms_provider)],
) -> NotificationService:
    return NotificationService(db=db, push_provider=push_provider, sms_provider=sms_provider)


def get_waitlist_service(
    db: Annotated[Session, Depends(get_db_session)],
) -> WaitlistService:
    return WaitlistService(db=db)


@notifications_router.post(
    "/devices",
    status_code=status.HTTP_200_OK,
    response_model=DevicePushTokenResponse,
    summary="Register or refresh a mobile/web push token for the authenticated user",
)
def register_device_token(
    payload: DevicePushTokenRegisterRequest,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    service: Annotated[NotificationService, Depends(get_notification_service)],
) -> DevicePushTokenResponse:
    return service.register_device_token(auth.user.id, payload)


@notifications_router.get(
    "/devices",
    response_model=DevicePushTokenListResponse,
    summary="List active device push tokens for the authenticated user",
)
def list_device_tokens(
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    service: Annotated[NotificationService, Depends(get_notification_service)],
    active_only: bool = True,
) -> DevicePushTokenListResponse:
    return service.list_device_tokens(auth.user.id, active_only=active_only)


@notifications_router.delete(
    "/devices/{device_id}",
    response_model=DevicePushTokenResponse,
    summary="Unregister/deactivate a device push token on logout",
)
def unregister_device_token(
    device_id: str,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    service: Annotated[NotificationService, Depends(get_notification_service)],
) -> DevicePushTokenResponse:
    return service.unregister_device_token(auth.user.id, device_id)


@notifications_router.get(
    "/preferences",
    response_model=NotificationPreferenceResponse,
    summary="Get notification preferences for the authenticated user",
)
def get_preferences(
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    service: Annotated[NotificationService, Depends(get_notification_service)],
) -> NotificationPreferenceResponse:
    return service.get_preferences(auth.user.id)


@notifications_router.put(
    "/preferences",
    response_model=NotificationPreferenceResponse,
    summary="Update transactional and marketing notification preferences",
)
def update_preferences(
    payload: NotificationPreferenceUpdateRequest,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    service: Annotated[NotificationService, Depends(get_notification_service)],
) -> NotificationPreferenceResponse:
    return service.update_preferences(auth.user.id, payload)


@notifications_router.post(
    "/preferences/unsubscribe-marketing",
    response_model=NotificationPreferenceResponse,
    summary="Opt out of all marketing push and SMS notifications",
)
def unsubscribe_marketing(
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    service: Annotated[NotificationService, Depends(get_notification_service)],
) -> NotificationPreferenceResponse:
    return service.unsubscribe_marketing(auth.user.id)


@notifications_router.get(
    "/me",
    response_model=NotificationListResponse,
    summary="List notifications for the authenticated user",
)
def list_my_notifications(
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    service: Annotated[NotificationService, Depends(get_notification_service)],
) -> NotificationListResponse:
    return service.list_user_notifications(auth.user.id)


@waitlist_router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=WaitlistEntryResponse,
    summary="Join a shop waitlist for a preferred time window",
)
def join_waitlist(
    payload: WaitlistJoinRequest,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    service: Annotated[WaitlistService, Depends(get_waitlist_service)],
) -> WaitlistEntryResponse:
    return service.join_waitlist(auth.user.id, payload)


@waitlist_router.get(
    "/me",
    response_model=WaitlistMyListResponse,
    summary="List authenticated customer's waitlist entries and active offers",
)
def list_my_waitlist(
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    service: Annotated[WaitlistService, Depends(get_waitlist_service)],
) -> WaitlistMyListResponse:
    return service.list_my_waitlist(auth.user.id)


@waitlist_router.delete(
    "/{entry_id}",
    response_model=WaitlistEntryResponse,
    summary="Cancel a waitlist entry",
)
def cancel_waitlist_entry(
    entry_id: UUID,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    service: Annotated[WaitlistService, Depends(get_waitlist_service)],
) -> WaitlistEntryResponse:
    return service.cancel_waitlist_entry(entry_id, auth.user.id)


@waitlist_router.post(
    "/offers/{offer_id}/accept",
    status_code=status.HTTP_201_CREATED,
    response_model=BookingResponse,
    summary="Atomically accept a waitlist slot offer and create a booking",
)
def accept_waitlist_offer(
    offer_id: UUID,
    request: Request,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    service: Annotated[WaitlistService, Depends(get_waitlist_service)],
) -> BookingResponse:
    return service.accept_offer(
        offer_id,
        auth.user.id,
        correlation_id=get_correlation_id(request),
    )


@admin_notifications_router.get(
    "/dead-letter",
    response_model=DeadLetterReportResponse,
    summary="Inspect dead-lettered outbox events and failed notifications",
)
def get_dead_letter_report(
    _auth: Annotated[AuthContext, Depends(require_platform_roles("platform_admin", "support"))],
    service: Annotated[NotificationService, Depends(get_notification_service)],
) -> DeadLetterReportResponse:
    return service.get_dead_letter_report()
