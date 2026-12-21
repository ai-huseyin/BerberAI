"""Outbox event processor, retry/backoff/dead-letter worker, and 2-hour reminder scheduler."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.base import utc_now
from app.modules.bookings.models import Booking, OutboxEvent
from app.modules.notifications.models import Notification
from app.modules.notifications.providers import NotificationSmsProvider, PushProvider
from app.modules.notifications.service import NotificationService, WaitlistService
from app.modules.shops.models import Shop, StaffProfile


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def _format_local_time(dt_utc: datetime, tz_name: str) -> str:
    local_dt = _ensure_utc(dt_utc).astimezone(ZoneInfo(tz_name))
    return local_dt.strftime("%Y-%m-%d %H:%M")


def _process_single_outbox_event(
    db: Session,
    event: OutboxEvent,
    *,
    notification_service: NotificationService,
    waitlist_service: WaitlistService,
    now: datetime,
) -> None:
    payload = event.payload or {}
    event_type = event.event_type
    shop = db.get(Shop, event.shop_id)
    shop_name = shop.name if shop is not None else "Berber"
    tz_name = shop.timezone if shop is not None else "Europe/Istanbul"

    if event_type in {
        "booking.created",
        "booking.confirmed",
        "booking.rejected",
        "booking.cancelled_by_customer",
        "booking.cancelled_by_shop",
        "booking.expired",
        "booking.rescheduled",
    }:
        booking_id = UUID(str(payload["booking_id"]))
        booking = db.get(Booking, booking_id)
        customer_user_id = UUID(str(payload["customer_user_id"]))
        local_time = (
            _format_local_time(booking.start_at, booking.shop_timezone)
            if booking is not None
            else str(payload.get("start_at", ""))
        )
        template_key = event_type.replace(".", "_")
        ctx = {
            "shop_name": shop_name,
            "local_time": local_time,
            "timezone": booking.shop_timezone if booking is not None else tz_name,
            "reason": (booking.cancellation_reason if booking else "") or "",
        }
        notification_service.dispatch_notification(
            user_id=customer_user_id,
            template_key=template_key,
            idempotency_key=f"outbox:{event.id}:customer:{template_key}",
            context=ctx,
            shop_id=event.shop_id,
            booking_id=booking_id,
            outbox_event_id=event.id,
            now=now,
            raise_on_transient_failure=True,
            commit=False,
        )

        if (
            event_type
            in {"booking.cancelled_by_customer", "booking.cancelled_by_shop", "booking.expired"}
            and booking is not None
        ):
            waitlist_service.offer_next_for_cancelled_slot(
                shop_id=booking.shop_id,
                staff_profile_id=booking.staff_profile_id,
                slot_start_at=_ensure_utc(booking.start_at),
                slot_end_at=_ensure_utc(booking.blocked_end_at),
                now=now,
                correlation_id=event.correlation_id,
                commit=False,
            )

    elif event_type in {"waitlist.offered", "waitlist.offer_expired"}:
        customer_user_id = UUID(str(payload["customer_user_id"]))
        slot_start = datetime.fromisoformat(str(payload["slot_start_at"]))
        template_key = event_type.replace(".", "_")
        expires_raw = payload.get("expires_at")
        expires_local = (
            _format_local_time(datetime.fromisoformat(str(expires_raw)), tz_name)
            if expires_raw
            else ""
        )
        notification_service.dispatch_notification(
            user_id=customer_user_id,
            template_key=template_key,
            idempotency_key=f"outbox:{event.id}:customer:{template_key}",
            context={
                "shop_name": shop_name,
                "local_time": _format_local_time(slot_start, tz_name),
                "expires_at": expires_local,
            },
            shop_id=event.shop_id,
            outbox_event_id=event.id,
            now=now,
            raise_on_transient_failure=True,
            commit=False,
        )

    elif event_type in {"payment.captured", "payment.refunded"}:
        customer_user_id = UUID(str(payload["customer_user_id"]))
        template_key = event_type.replace(".", "_")
        notification_service.dispatch_notification(
            user_id=customer_user_id,
            template_key=template_key,
            idempotency_key=f"outbox:{event.id}:customer:{template_key}",
            context={"amount": str(payload.get("amount", ""))},
            shop_id=event.shop_id,
            outbox_event_id=event.id,
            now=now,
            raise_on_transient_failure=True,
            commit=False,
        )

    elif event_type == "marketing.campaign":
        customer_user_id = UUID(str(payload["customer_user_id"]))
        notification_service.dispatch_notification(
            user_id=customer_user_id,
            template_key="marketing_campaign",
            idempotency_key=f"outbox:{event.id}:customer:marketing_campaign",
            context={
                "title": str(payload.get("title", "")),
                "body": str(payload.get("body", "")),
            },
            shop_id=event.shop_id,
            outbox_event_id=event.id,
            now=now,
            raise_on_transient_failure=True,
            commit=False,
        )


def process_outbox_events(
    db: Session,
    *,
    push_provider: PushProvider | None = None,
    sms_provider: NotificationSmsProvider | None = None,
    now: datetime | None = None,
    batch_size: int = 50,
    max_retries: int | None = None,
    base_backoff_seconds: int | None = None,
) -> dict[str, int]:
    """Process due outbox events with exponential backoff retries and dead-lettering."""
    settings = get_settings()
    ref_now = _ensure_utc(now or utc_now())
    retries_limit = (
        max_retries if max_retries is not None else settings.notification_worker_max_retries
    )
    backoff_base = (
        base_backoff_seconds
        if base_backoff_seconds is not None
        else settings.notification_worker_base_backoff_seconds
    )

    events = list(
        db.scalars(
            select(OutboxEvent)
            .where(
                OutboxEvent.status == "pending",
                OutboxEvent.available_at <= ref_now,
            )
            .order_by(OutboxEvent.available_at.asc(), OutboxEvent.created_at.asc())
            .limit(batch_size)
        ).all()
    )

    notification_service = NotificationService(
        db, push_provider=push_provider, sms_provider=sms_provider
    )
    waitlist_service = WaitlistService(db)

    stats = {"dispatched": 0, "retried": 0, "dead_lettered": 0}
    for event in events:
        try:
            with db.begin_nested():
                _process_single_outbox_event(
                    db,
                    event,
                    notification_service=notification_service,
                    waitlist_service=waitlist_service,
                    now=ref_now,
                )
            event.status = "dispatched"
            event.processed_at = ref_now
            event.last_error = None
            stats["dispatched"] += 1
        except Exception as exc:
            event.retry_count += 1
            event.last_error = str(exc)[:500]
            if event.retry_count >= retries_limit:
                event.status = "dead_letter"
                event.dead_lettered_at = ref_now
                stats["dead_lettered"] += 1
            else:
                delay_seconds = backoff_base * (2 ** (event.retry_count - 1))
                event.status = "pending"
                event.available_at = ref_now + timedelta(seconds=delay_seconds)
                stats["retried"] += 1

    db.commit()
    return stats


def schedule_upcoming_booking_reminders(
    db: Session,
    *,
    push_provider: PushProvider | None = None,
    sms_provider: NotificationSmsProvider | None = None,
    now: datetime | None = None,
    lead_minutes: int | None = None,
) -> int:
    """Send timezone-aware 2-hour booking reminders to both customer and assigned staff."""
    settings = get_settings()
    ref_now = _ensure_utc(now or utc_now())
    lead = lead_minutes if lead_minutes is not None else settings.booking_reminder_lead_minutes
    horizon = ref_now + timedelta(minutes=lead)

    bookings = list(
        db.scalars(
            select(Booking)
            .where(
                Booking.status == "confirmed",
                Booking.start_at > ref_now,
                Booking.start_at <= horizon,
            )
            .order_by(Booking.start_at.asc())
        ).all()
    )
    if not bookings:
        return 0

    notif_service = NotificationService(
        db, push_provider=push_provider, sms_provider=sms_provider
    )
    sent_count = 0

    for booking in bookings:
        shop = db.get(Shop, booking.shop_id)
        shop_name = shop.name if shop is not None else "Berber"
        local_time = _format_local_time(booking.start_at, booking.shop_timezone)
        ctx = {
            "shop_name": shop_name,
            "local_time": local_time,
            "timezone": booking.shop_timezone,
        }

        recipients: list[UUID] = [booking.customer_user_id]
        staff = db.get(StaffProfile, booking.staff_profile_id)
        if staff is not None and staff.user_id is not None and staff.user_id not in recipients:
            recipients.append(staff.user_id)

        for recipient_id in recipients:
            idem_key = f"reminder_2h:{booking.id}:{recipient_id}"
            already_exists = (
                db.scalar(select(Notification.id).where(Notification.idempotency_key == idem_key))
                is not None
            )
            if already_exists:
                continue
            notif = notif_service.dispatch_notification(
                user_id=recipient_id,
                template_key="booking_reminder_2h",
                idempotency_key=idem_key,
                context=ctx,
                shop_id=booking.shop_id,
                booking_id=booking.id,
                now=ref_now,
                raise_on_transient_failure=False,
                commit=False,
            )
            if notif.status == "sent":
                sent_count += 1

    db.commit()
    return sent_count


def run_notifications_and_waitlist_cycle(
    db: Session,
    *,
    push_provider: PushProvider | None = None,
    sms_provider: NotificationSmsProvider | None = None,
    now: datetime | None = None,
) -> dict[str, int]:
    """Run one complete cycle: waitlist offer expiry, outbox dispatch, and 2h reminders."""
    ref_now = _ensure_utc(now or utc_now())
    corr_id = f"notif-worker-{uuid4()}"

    expired_offers = WaitlistService(db).expire_waitlist_offers(
        now=ref_now, correlation_id=corr_id, commit=True
    )
    outbox_stats = process_outbox_events(
        db, push_provider=push_provider, sms_provider=sms_provider, now=ref_now
    )
    reminders_sent = schedule_upcoming_booking_reminders(
        db, push_provider=push_provider, sms_provider=sms_provider, now=ref_now
    )
    return {
        "expired_waitlist_offers": expired_offers,
        "reminders_sent": reminders_sent,
        **outbox_stats,
    }
