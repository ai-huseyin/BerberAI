"""Booking hold expiry worker functions."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.base import utc_now
from app.modules.admin.models import AuditLog
from app.modules.bookings.models import Booking, OutboxEvent


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        from datetime import UTC

        return dt.replace(tzinfo=UTC)
    return dt


def expire_stale_pending_bookings(
    db: Session,
    *,
    staff_profile_id: UUID | None = None,
    now: datetime | None = None,
    correlation_id: str | None = None,
    commit: bool = True,
) -> int:
    """Transition expired pending bookings to 'expired' so slots are released."""
    ref_now = _ensure_utc(now or utc_now())
    corr_id = correlation_id or f"expiry-{uuid4()}"

    stmt = select(Booking).where(
        Booking.status == "pending",
        Booking.pending_expires_at.is_not(None),
        Booking.pending_expires_at <= ref_now,
    )
    if staff_profile_id is not None:
        stmt = stmt.where(Booking.staff_profile_id == staff_profile_id)

    stale = list(db.scalars(stmt).all())
    if not stale:
        return 0

    for booking in stale:
        before = {"status": booking.status}
        booking.status = "expired"
        after = {"status": "expired", "expired_at": ref_now.isoformat()}
        db.add(
            AuditLog(
                actor_user_id=None,
                shop_id=booking.shop_id,
                action="booking.expired",
                entity_type="booking",
                entity_id=str(booking.id),
                correlation_id=corr_id,
                before_state=before,
                after_state=after,
            )
        )
        db.add(
            OutboxEvent(
                shop_id=booking.shop_id,
                aggregate_type="booking",
                aggregate_id=str(booking.id),
                event_type="booking.expired",
                payload={
                    "booking_id": str(booking.id),
                    "shop_id": str(booking.shop_id),
                    "staff_profile_id": str(booking.staff_profile_id),
                    "customer_user_id": str(booking.customer_user_id),
                    "expired_at": ref_now.isoformat(),
                },
                status="pending",
                correlation_id=corr_id,
                available_at=ref_now,
            )
        )

    if commit:
        db.commit()
    else:
        db.flush()
    return len(stale)
