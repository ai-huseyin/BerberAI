"""Notification delivery, device token, preference, and waitlist services."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

from fastapi import status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.api_standards import AppAPIError
from app.core.config import get_settings
from app.db.base import utc_now
from app.modules.admin.models import AuditLog
from app.modules.bookings.models import OutboxEvent
from app.modules.bookings.schemas import BookingCreateRequest, BookingResponse
from app.modules.bookings.service import BookingService
from app.modules.notifications.models import (
    DevicePushToken,
    Notification,
    NotificationPreference,
    WaitlistEntry,
    WaitlistOffer,
)
from app.modules.notifications.providers import (
    InvalidPushTokenError,
    NotificationSmsProvider,
    ProviderUnavailableError,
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
    NotificationResponse,
    OutboxDeadLetterItem,
    WaitlistEntryResponse,
    WaitlistJoinRequest,
    WaitlistMyListResponse,
    WaitlistOfferResponse,
)
from app.modules.notifications.templates import render_template
from app.modules.services.models import Service
from app.modules.shops.models import Shop, StaffProfile


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


class NotificationService:
    """Manages push tokens, notification preferences, and idempotent push/SMS delivery."""

    def __init__(
        self,
        db: Session,
        *,
        push_provider: PushProvider | None = None,
        sms_provider: NotificationSmsProvider | None = None,
    ) -> None:
        self.db = db
        self.push_provider = push_provider
        self.sms_provider = sms_provider

    def _to_device_response(self, row: DevicePushToken) -> DevicePushTokenResponse:
        return DevicePushTokenResponse(
            id=row.id,
            user_id=row.user_id,
            device_id=row.device_id,
            platform=row.platform,  # type: ignore[arg-type]
            is_active=row.is_active,
            invalidated_at=(
                _ensure_utc(row.invalidated_at) if row.invalidated_at is not None else None
            ),
            invalidation_reason=row.invalidation_reason,
            last_seen_at=_ensure_utc(row.last_seen_at),
        )

    def _to_preference_response(
        self, pref: NotificationPreference
    ) -> NotificationPreferenceResponse:
        return NotificationPreferenceResponse(
            user_id=pref.user_id,
            transactional_push_enabled=pref.transactional_push_enabled,
            transactional_sms_fallback_enabled=pref.transactional_sms_fallback_enabled,
            marketing_push_enabled=pref.marketing_push_enabled,
            marketing_sms_enabled=pref.marketing_sms_enabled,
            marketing_unsubscribed_at=(
                _ensure_utc(pref.marketing_unsubscribed_at)
                if pref.marketing_unsubscribed_at is not None
                else None
            ),
            has_sms_phone=pref.sms_phone_e164 is not None,
        )

    def to_notification_response(self, row: Notification) -> NotificationResponse:
        return NotificationResponse(
            id=row.id,
            user_id=row.user_id,
            shop_id=row.shop_id,
            booking_id=row.booking_id,
            channel=row.channel,
            category=row.category,
            template_key=row.template_key,
            status=row.status,
            idempotency_key=row.idempotency_key,
            payload_json=row.payload_json,
            retry_count=row.retry_count,
            last_error=row.last_error,
            sent_at=_ensure_utc(row.sent_at) if row.sent_at is not None else None,
            created_at=_ensure_utc(row.created_at),
        )

    def register_device_token(
        self,
        user_id: UUID,
        payload: DevicePushTokenRegisterRequest,
        *,
        now: datetime | None = None,
    ) -> DevicePushTokenResponse:
        ref_now = _ensure_utc(now or utc_now())
        existing = self.db.scalar(
            select(DevicePushToken).where(
                DevicePushToken.user_id == user_id,
                DevicePushToken.device_id == payload.device_id,
            )
        )
        if existing is not None:
            existing.platform = payload.platform
            existing.token = payload.token
            existing.is_active = True
            existing.invalidated_at = None
            existing.invalidation_reason = None
            existing.last_seen_at = ref_now
            row = existing
        else:
            row = DevicePushToken(
                user_id=user_id,
                device_id=payload.device_id,
                platform=payload.platform,
                token=payload.token,
                is_active=True,
                last_seen_at=ref_now,
            )
            self.db.add(row)

        self.db.commit()
        self.db.refresh(row)
        return self._to_device_response(row)

    def unregister_device_token(
        self,
        user_id: UUID,
        device_id: str,
        *,
        now: datetime | None = None,
    ) -> DevicePushTokenResponse:
        ref_now = _ensure_utc(now or utc_now())
        row = self.db.scalar(
            select(DevicePushToken).where(
                DevicePushToken.user_id == user_id,
                DevicePushToken.device_id == device_id,
            )
        )
        if row is None:
            raise AppAPIError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="DEVICE_TOKEN_NOT_FOUND",
                message="Device push token not found.",
            )
        row.is_active = False
        row.invalidated_at = ref_now
        row.invalidation_reason = "user_logout"
        self.db.commit()
        self.db.refresh(row)
        return self._to_device_response(row)

    def list_device_tokens(
        self,
        user_id: UUID,
        *,
        active_only: bool = True,
    ) -> DevicePushTokenListResponse:
        stmt = select(DevicePushToken).where(DevicePushToken.user_id == user_id)
        if active_only:
            stmt = stmt.where(DevicePushToken.is_active.is_(True))
        stmt = stmt.order_by(DevicePushToken.last_seen_at.desc())
        rows = list(self.db.scalars(stmt).all())
        return DevicePushTokenListResponse(
            items=[self._to_device_response(r) for r in rows]
        )

    def _get_or_create_pref_row(self, user_id: UUID) -> NotificationPreference:
        pref = self.db.scalar(
            select(NotificationPreference).where(NotificationPreference.user_id == user_id)
        )
        if pref is None:
            pref = NotificationPreference(user_id=user_id)
            self.db.add(pref)
            self.db.flush()
        return pref

    def get_preferences(self, user_id: UUID) -> NotificationPreferenceResponse:
        pref = self._get_or_create_pref_row(user_id)
        self.db.commit()
        self.db.refresh(pref)
        return self._to_preference_response(pref)

    def update_preferences(
        self,
        user_id: UUID,
        payload: NotificationPreferenceUpdateRequest,
        *,
        now: datetime | None = None,
    ) -> NotificationPreferenceResponse:
        ref_now = _ensure_utc(now or utc_now())
        pref = self._get_or_create_pref_row(user_id)
        if payload.transactional_push_enabled is not None:
            pref.transactional_push_enabled = payload.transactional_push_enabled
        if payload.transactional_sms_fallback_enabled is not None:
            pref.transactional_sms_fallback_enabled = payload.transactional_sms_fallback_enabled
        if payload.marketing_push_enabled is not None:
            pref.marketing_push_enabled = payload.marketing_push_enabled
        if payload.marketing_sms_enabled is not None:
            pref.marketing_sms_enabled = payload.marketing_sms_enabled
        if payload.sms_phone_e164 is not None:
            pref.sms_phone_e164 = payload.sms_phone_e164

        if pref.marketing_push_enabled or pref.marketing_sms_enabled:
            pref.marketing_unsubscribed_at = None
        elif payload.marketing_push_enabled is False or payload.marketing_sms_enabled is False:
            if not pref.marketing_push_enabled and not pref.marketing_sms_enabled:
                pref.marketing_unsubscribed_at = ref_now

        self.db.commit()
        self.db.refresh(pref)
        return self._to_preference_response(pref)

    def unsubscribe_marketing(
        self,
        user_id: UUID,
        *,
        now: datetime | None = None,
    ) -> NotificationPreferenceResponse:
        ref_now = _ensure_utc(now or utc_now())
        pref = self._get_or_create_pref_row(user_id)
        pref.marketing_push_enabled = False
        pref.marketing_sms_enabled = False
        pref.marketing_unsubscribed_at = ref_now
        self.db.commit()
        self.db.refresh(pref)
        return self._to_preference_response(pref)

    def list_user_notifications(self, user_id: UUID) -> NotificationListResponse:
        rows = list(
            self.db.scalars(
                select(Notification)
                .where(Notification.user_id == user_id)
                .order_by(Notification.created_at.desc())
            ).all()
        )
        return NotificationListResponse(
            items=[self.to_notification_response(r) for r in rows]
        )

    def dispatch_notification(
        self,
        *,
        user_id: UUID,
        template_key: str,
        idempotency_key: str,
        context: dict[str, Any] | None = None,
        shop_id: UUID | None = None,
        booking_id: UUID | None = None,
        outbox_event_id: UUID | None = None,
        now: datetime | None = None,
        raise_on_transient_failure: bool = True,
        commit: bool = True,
    ) -> Notification:
        """Deliver a notification with idempotency, preference checks, and SMS fallback."""
        ref_now = _ensure_utc(now or utc_now())
        existing = self.db.scalar(
            select(Notification).where(Notification.idempotency_key == idempotency_key)
        )
        if existing is not None:
            return existing

        rendered = render_template(template_key, context)
        pref = self._get_or_create_pref_row(user_id)

        if rendered.category == "marketing":
            push_allowed = (
                pref.marketing_push_enabled and pref.marketing_unsubscribed_at is None
            )
            sms_allowed = (
                pref.marketing_sms_enabled and pref.marketing_unsubscribed_at is None
            )
            if not push_allowed and not sms_allowed:
                return self._record_notification(
                    user_id=user_id,
                    shop_id=shop_id,
                    booking_id=booking_id,
                    outbox_event_id=outbox_event_id,
                    channel="in_app",
                    category=rendered.category,
                    template_key=template_key,
                    status="skipped",
                    idempotency_key=idempotency_key,
                    payload_json={"reason": "marketing_opt_out"},
                    commit=commit,
                )
        else:
            push_allowed = pref.transactional_push_enabled
            sms_allowed = (
                pref.transactional_sms_fallback_enabled and rendered.sms_fallback_eligible
            )

        transient_error: Exception | None = None

        if push_allowed and self.push_provider is not None:
            active_tokens = list(
                self.db.scalars(
                    select(DevicePushToken).where(
                        DevicePushToken.user_id == user_id,
                        DevicePushToken.is_active.is_(True),
                    )
                ).all()
            )
            delivered_msg_id: str | None = None
            for token_row in active_tokens:
                try:
                    delivered_msg_id = self.push_provider.send_push(
                        token=token_row.token,
                        platform=token_row.platform,
                        title=rendered.title,
                        body=rendered.body,
                        data={
                            "template_key": template_key,
                            "booking_id": str(booking_id) if booking_id else None,
                            "shop_id": str(shop_id) if shop_id else None,
                        },
                    )
                except InvalidPushTokenError:
                    token_row.is_active = False
                    token_row.invalidated_at = ref_now
                    token_row.invalidation_reason = "provider_invalid_token"
                except ProviderUnavailableError as exc:
                    transient_error = exc
                    break

            if delivered_msg_id is not None:
                return self._record_notification(
                    user_id=user_id,
                    shop_id=shop_id,
                    booking_id=booking_id,
                    outbox_event_id=outbox_event_id,
                    channel="push",
                    category=rendered.category,
                    template_key=template_key,
                    status="sent",
                    idempotency_key=idempotency_key,
                    payload_json={"title": rendered.title, "body": rendered.body},
                    provider_message_id=delivered_msg_id,
                    sent_at=ref_now,
                    commit=commit,
                )

        if sms_allowed and pref.sms_phone_e164 and self.sms_provider is not None:
            if self.sms_provider.is_available():
                try:
                    sms_id = self.sms_provider.send_sms(
                        e164_phone=pref.sms_phone_e164,
                        message=rendered.sms_body,
                    )
                    return self._record_notification(
                        user_id=user_id,
                        shop_id=shop_id,
                        booking_id=booking_id,
                        outbox_event_id=outbox_event_id,
                        channel="sms",
                        category=rendered.category,
                        template_key=template_key,
                        status="sent",
                        idempotency_key=idempotency_key,
                        payload_json={"title": rendered.title, "fallback": True},
                        provider_message_id=sms_id,
                        sent_at=ref_now,
                        commit=commit,
                    )
                except ProviderUnavailableError as exc:
                    transient_error = exc
            else:
                transient_error = ProviderUnavailableError("SMS provider unavailable")

        if transient_error is not None and raise_on_transient_failure:
            if commit:
                self.db.commit()
            else:
                self.db.flush()
            raise transient_error

        return self._record_notification(
            user_id=user_id,
            shop_id=shop_id,
            booking_id=booking_id,
            outbox_event_id=outbox_event_id,
            channel="in_app",
            category=rendered.category,
            template_key=template_key,
            status="skipped" if transient_error is None else "failed",
            idempotency_key=idempotency_key,
            payload_json={"title": rendered.title, "body": rendered.body},
            last_error=(
                str(transient_error) if transient_error is not None else "no_reachable_channel"
            ),
            commit=commit,
        )

    def _record_notification(
        self,
        *,
        user_id: UUID,
        shop_id: UUID | None,
        booking_id: UUID | None,
        outbox_event_id: UUID | None,
        channel: str,
        category: str,
        template_key: str,
        status: str,
        idempotency_key: str,
        payload_json: dict[str, Any] | None = None,
        provider_message_id: str | None = None,
        last_error: str | None = None,
        sent_at: datetime | None = None,
        commit: bool = True,
    ) -> Notification:
        row = Notification(
            user_id=user_id,
            shop_id=shop_id,
            booking_id=booking_id,
            outbox_event_id=outbox_event_id,
            channel=channel,
            category=category,
            template_key=template_key,
            status=status,
            idempotency_key=idempotency_key,
            payload_json=payload_json,
            provider_message_id=provider_message_id,
            last_error=last_error,
            sent_at=sent_at,
        )
        self.db.add(row)
        if commit:
            self.db.commit()
            self.db.refresh(row)
        else:
            self.db.flush()
        return row

    def get_dead_letter_report(self) -> DeadLetterReportResponse:
        outbox_rows = list(
            self.db.scalars(
                select(OutboxEvent)
                .where(OutboxEvent.status == "dead_letter")
                .order_by(OutboxEvent.created_at.desc())
            ).all()
        )
        failed_notif_rows = list(
            self.db.scalars(
                select(Notification)
                .where(Notification.status.in_(("failed", "dead_letter")))
                .order_by(Notification.created_at.desc())
            ).all()
        )
        return DeadLetterReportResponse(
            outbox_dead_letters=[
                OutboxDeadLetterItem(
                    id=r.id,
                    shop_id=r.shop_id,
                    aggregate_type=r.aggregate_type,
                    aggregate_id=r.aggregate_id,
                    event_type=r.event_type,
                    status=r.status,
                    retry_count=r.retry_count,
                    last_error=r.last_error,
                    dead_lettered_at=(
                        _ensure_utc(r.dead_lettered_at)
                        if r.dead_lettered_at is not None
                        else None
                    ),
                    created_at=_ensure_utc(r.created_at),
                )
                for r in outbox_rows
            ],
            failed_notifications=[
                self.to_notification_response(r) for r in failed_notif_rows
            ],
        )


class WaitlistService:
    """FIFO waitlist queue with DB-constrained single-slot offers and atomic booking accept."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def _to_entry_response(self, row: WaitlistEntry) -> WaitlistEntryResponse:
        return WaitlistEntryResponse(
            id=row.id,
            shop_id=row.shop_id,
            customer_user_id=row.customer_user_id,
            staff_profile_id=row.staff_profile_id,
            service_ids=[UUID(s) for s in row.service_ids_json],
            window_start_at=_ensure_utc(row.window_start_at),
            window_end_at=_ensure_utc(row.window_end_at),
            offer_ttl_minutes=row.offer_ttl_minutes,
            status=row.status,
            offered_at=_ensure_utc(row.offered_at) if row.offered_at is not None else None,
            offer_expires_at=(
                _ensure_utc(row.offer_expires_at) if row.offer_expires_at is not None else None
            ),
            accepted_booking_id=row.accepted_booking_id,
            created_at=_ensure_utc(row.created_at),
        )

    def _to_offer_response(self, row: WaitlistOffer) -> WaitlistOfferResponse:
        return WaitlistOfferResponse(
            id=row.id,
            waitlist_entry_id=row.waitlist_entry_id,
            shop_id=row.shop_id,
            staff_profile_id=row.staff_profile_id,
            customer_user_id=row.customer_user_id,
            slot_start_at=_ensure_utc(row.slot_start_at),
            slot_end_at=_ensure_utc(row.slot_end_at),
            status=row.status,
            expires_at=_ensure_utc(row.expires_at),
            accepted_at=_ensure_utc(row.accepted_at) if row.accepted_at is not None else None,
            booking_id=row.booking_id,
        )

    def join_waitlist(
        self,
        customer_user_id: UUID,
        payload: WaitlistJoinRequest,
        *,
        now: datetime | None = None,
    ) -> WaitlistEntryResponse:
        _ = _ensure_utc(now or utc_now())
        shop = self.db.get(Shop, payload.shop_id)
        if shop is None or not shop.is_active:
            raise AppAPIError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="SHOP_NOT_FOUND",
                message="Shop not found or inactive.",
            )
        if payload.staff_profile_id is not None:
            staff = self.db.get(StaffProfile, payload.staff_profile_id)
            if staff is None or staff.shop_id != shop.id or not staff.is_bookable:
                raise AppAPIError(
                    status_code=status.HTTP_404_NOT_FOUND,
                    code="STAFF_NOT_FOUND",
                    message="Staff profile not found in this shop.",
                )

        services = list(
            self.db.scalars(
                select(Service).where(
                    Service.shop_id == shop.id,
                    Service.id.in_(payload.service_ids),
                    Service.is_active.is_(True),
                )
            ).all()
        )
        if len(services) != len(set(payload.service_ids)):
            raise AppAPIError(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                code="INVALID_SERVICE_SELECTION",
                message="One or more selected services are invalid or inactive.",
            )

        ttl = payload.offer_ttl_minutes or get_settings().waitlist_default_offer_ttl_minutes
        entry = WaitlistEntry(
            shop_id=shop.id,
            customer_user_id=customer_user_id,
            staff_profile_id=payload.staff_profile_id,
            service_ids_json=[str(s) for s in payload.service_ids],
            window_start_at=_ensure_utc(payload.window_start_at),
            window_end_at=_ensure_utc(payload.window_end_at),
            offer_ttl_minutes=ttl,
            status="waiting",
        )
        self.db.add(entry)
        self.db.commit()
        self.db.refresh(entry)
        return self._to_entry_response(entry)

    def list_my_waitlist(self, customer_user_id: UUID) -> WaitlistMyListResponse:
        entries = list(
            self.db.scalars(
                select(WaitlistEntry)
                .where(WaitlistEntry.customer_user_id == customer_user_id)
                .order_by(WaitlistEntry.created_at.desc())
            ).all()
        )
        offers = list(
            self.db.scalars(
                select(WaitlistOffer)
                .where(WaitlistOffer.customer_user_id == customer_user_id)
                .order_by(WaitlistOffer.created_at.desc())
            ).all()
        )
        return WaitlistMyListResponse(
            entries=[self._to_entry_response(e) for e in entries],
            offers=[self._to_offer_response(o) for o in offers],
        )

    def cancel_waitlist_entry(
        self,
        entry_id: UUID,
        customer_user_id: UUID,
    ) -> WaitlistEntryResponse:
        entry = self.db.get(WaitlistEntry, entry_id)
        if entry is None:
            raise AppAPIError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="WAITLIST_ENTRY_NOT_FOUND",
                message="Waitlist entry not found.",
            )
        if entry.customer_user_id != customer_user_id:
            raise AppAPIError(
                status_code=status.HTTP_403_FORBIDDEN,
                code="FORBIDDEN",
                message="Cannot cancel another customer's waitlist entry.",
            )
        if entry.status in {"accepted", "cancelled", "expired"}:
            raise AppAPIError(
                status_code=status.HTTP_409_CONFLICT,
                code="WAITLIST_ENTRY_FINAL",
                message=f"Waitlist entry is already {entry.status}.",
            )
        entry.status = "cancelled"
        pending_offers = list(
            self.db.scalars(
                select(WaitlistOffer).where(
                    WaitlistOffer.waitlist_entry_id == entry.id,
                    WaitlistOffer.status == "pending",
                )
            ).all()
        )
        for offer in pending_offers:
            offer.status = "cancelled"
            offer.active_slot_key = None
        self.db.commit()
        self.db.refresh(entry)
        return self._to_entry_response(entry)

    def offer_next_for_cancelled_slot(
        self,
        *,
        shop_id: UUID,
        staff_profile_id: UUID,
        slot_start_at: datetime,
        slot_end_at: datetime,
        now: datetime | None = None,
        correlation_id: str | None = None,
        commit: bool = True,
    ) -> WaitlistOfferResponse | None:
        """Offer a freed slot to the earliest eligible waiting customer using a DB unique lock."""
        ref_now = _ensure_utc(now or utc_now())
        start_utc = _ensure_utc(slot_start_at)
        end_utc = _ensure_utc(slot_end_at)
        if start_utc <= ref_now:
            return None

        corr_id = correlation_id or f"waitlist-{uuid4()}"
        active_slot_key = f"{staff_profile_id}:{start_utc.isoformat()}"

        existing_hold = self.db.scalar(
            select(WaitlistOffer).where(WaitlistOffer.active_slot_key == active_slot_key)
        )
        if existing_hold is not None:
            return None

        candidates = list(
            self.db.scalars(
                select(WaitlistEntry)
                .where(
                    WaitlistEntry.shop_id == shop_id,
                    WaitlistEntry.status == "waiting",
                    WaitlistEntry.window_start_at <= start_utc,
                    WaitlistEntry.window_end_at >= end_utc,
                    (WaitlistEntry.staff_profile_id.is_(None))
                    | (WaitlistEntry.staff_profile_id == staff_profile_id),
                )
                .order_by(WaitlistEntry.created_at.asc(), WaitlistEntry.id.asc())
            ).all()
        )
        if not candidates:
            return None

        entry = candidates[0]
        expires_at = ref_now + timedelta(minutes=entry.offer_ttl_minutes)
        offer = WaitlistOffer(
            waitlist_entry_id=entry.id,
            shop_id=shop_id,
            staff_profile_id=staff_profile_id,
            customer_user_id=entry.customer_user_id,
            slot_start_at=start_utc,
            slot_end_at=end_utc,
            status="pending",
            active_slot_key=active_slot_key,
            expires_at=expires_at,
        )
        try:
            with self.db.begin_nested():
                self.db.add(offer)
                self.db.flush()
        except IntegrityError:
            return None

        entry.status = "offered"
        entry.offered_at = ref_now
        entry.offer_expires_at = expires_at

        self.db.add(
            OutboxEvent(
                shop_id=shop_id,
                aggregate_type="waitlist_offer",
                aggregate_id=str(offer.id),
                event_type="waitlist.offered",
                payload={
                    "offer_id": str(offer.id),
                    "waitlist_entry_id": str(entry.id),
                    "shop_id": str(shop_id),
                    "staff_profile_id": str(staff_profile_id),
                    "customer_user_id": str(entry.customer_user_id),
                    "slot_start_at": start_utc.isoformat(),
                    "slot_end_at": end_utc.isoformat(),
                    "expires_at": expires_at.isoformat(),
                },
                status="pending",
                correlation_id=corr_id,
                available_at=ref_now,
            )
        )

        if commit:
            self.db.commit()
            self.db.refresh(offer)
        else:
            self.db.flush()
        return self._to_offer_response(offer)

    def accept_offer(
        self,
        offer_id: UUID,
        customer_user_id: UUID,
        *,
        now: datetime | None = None,
        correlation_id: str | None = None,
    ) -> BookingResponse:
        """Atomically accept a waitlist offer and create the booking in one transaction."""
        ref_now = _ensure_utc(now or utc_now())
        corr_id = correlation_id or f"waitlist-accept-{uuid4()}"

        offer = self.db.get(WaitlistOffer, offer_id)
        if offer is None:
            raise AppAPIError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="WAITLIST_OFFER_NOT_FOUND",
                message="Waitlist offer not found.",
            )
        if offer.customer_user_id != customer_user_id:
            raise AppAPIError(
                status_code=status.HTTP_403_FORBIDDEN,
                code="FORBIDDEN",
                message="Cannot accept another customer's waitlist offer.",
            )
        if offer.status != "pending":
            raise AppAPIError(
                status_code=status.HTTP_409_CONFLICT,
                code="WAITLIST_OFFER_NOT_PENDING",
                message=f"Waitlist offer is {offer.status}.",
            )
        entry = self.db.get(WaitlistEntry, offer.waitlist_entry_id)
        if entry is None:
            raise AppAPIError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="WAITLIST_ENTRY_NOT_FOUND",
                message="Waitlist entry not found.",
            )

        if _ensure_utc(offer.expires_at) <= ref_now:
            offer.status = "expired"
            offer.active_slot_key = None
            entry.status = "expired"
            self.db.commit()
            raise AppAPIError(
                status_code=status.HTTP_409_CONFLICT,
                code="WAITLIST_OFFER_EXPIRED",
                message="Waitlist offer has expired.",
            )

        booking_payload = BookingCreateRequest(
            shop_id=offer.shop_id,
            staff_profile_id=offer.staff_profile_id,
            service_ids=[UUID(s) for s in entry.service_ids_json],
            start_at=_ensure_utc(offer.slot_start_at),
        )
        booking_resp, _ = BookingService(self.db).create_booking(
            customer_user_id,
            booking_payload,
            idempotency_key=f"waitlist-offer-{offer.id}",
            correlation_id=corr_id,
            now=ref_now,
            commit=False,
        )

        offer.status = "accepted"
        offer.accepted_at = ref_now
        offer.booking_id = booking_resp.id
        entry.status = "accepted"
        entry.accepted_booking_id = booking_resp.id

        self.db.add(
            AuditLog(
                actor_user_id=customer_user_id,
                shop_id=offer.shop_id,
                action="waitlist.offer_accepted",
                entity_type="waitlist_offer",
                entity_id=str(offer.id),
                correlation_id=corr_id,
                before_state={"status": "pending"},
                after_state={"status": "accepted", "booking_id": str(booking_resp.id)},
            )
        )
        self.db.commit()
        return booking_resp

    def expire_waitlist_offers(
        self,
        *,
        now: datetime | None = None,
        correlation_id: str | None = None,
        commit: bool = True,
    ) -> int:
        """Expire timed-out waitlist offers and promote the next waiting customer."""
        ref_now = _ensure_utc(now or utc_now())
        corr_id = correlation_id or f"waitlist-expire-{uuid4()}"

        expired_offers = list(
            self.db.scalars(
                select(WaitlistOffer)
                .where(
                    WaitlistOffer.status == "pending",
                    WaitlistOffer.expires_at <= ref_now,
                )
                .order_by(WaitlistOffer.expires_at.asc())
            ).all()
        )
        if not expired_offers:
            return 0

        for offer in expired_offers:
            offer.status = "expired"
            offer.active_slot_key = None
            entry = self.db.get(WaitlistEntry, offer.waitlist_entry_id)
            if entry is not None and entry.status == "offered":
                entry.status = "expired"

            self.db.add(
                OutboxEvent(
                    shop_id=offer.shop_id,
                    aggregate_type="waitlist_offer",
                    aggregate_id=str(offer.id),
                    event_type="waitlist.offer_expired",
                    payload={
                        "offer_id": str(offer.id),
                        "shop_id": str(offer.shop_id),
                        "staff_profile_id": str(offer.staff_profile_id),
                        "customer_user_id": str(offer.customer_user_id),
                        "slot_start_at": _ensure_utc(offer.slot_start_at).isoformat(),
                    },
                    status="pending",
                    correlation_id=corr_id,
                    available_at=ref_now,
                )
            )
            self.db.flush()

            self.offer_next_for_cancelled_slot(
                shop_id=offer.shop_id,
                staff_profile_id=offer.staff_profile_id,
                slot_start_at=_ensure_utc(offer.slot_start_at),
                slot_end_at=_ensure_utc(offer.slot_end_at),
                now=ref_now,
                correlation_id=corr_id,
                commit=False,
            )

        if commit:
            self.db.commit()
        else:
            self.db.flush()
        return len(expired_offers)
