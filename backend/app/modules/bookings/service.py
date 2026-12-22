"""Authoritative Phase 06 availability calculation, booking creation, and state transitions."""

from __future__ import annotations

import hashlib
import json
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, date, datetime, timedelta
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from fastapi import status
from sqlalchemy import inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.api_standards import AppAPIError, MoneyAmount
from app.db.base import utc_now
from app.modules.admin.models import AuditLog
from app.modules.bookings.models import (
    Booking,
    BookingIdempotencyKey,
    BookingItem,
    OutboxEvent,
)
from app.modules.bookings.schemas import (
    BookingCreateRequest,
    BookingItemResponse,
    BookingListResponse,
    BookingResponse,
    CancellationPolicySnapshot,
    HairModelSnapshot,
    ShopSlotsAvailabilityResponse,
    SlotAvailabilityItem,
)
from app.modules.bookings.state_machine import (
    ACTIVE_BOOKING_STATUSES,
    DEFAULT_PENDING_HOLD_MINUTES,
    assert_booking_transition,
)
from app.modules.bookings.worker import expire_stale_pending_bookings
from app.modules.scheduling.service import SchedulingService, subtract_intervals
from app.modules.services.schemas import BookingSnapshotPreview, CombinationItemInput
from app.modules.services.service import CatalogService
from app.modules.shops.models import Shop, ShopMembership, StaffProfile
from app.modules.shops.permissions import ShopPermission, has_shop_permission
from app.modules.trust_loyalty.service import TrustLoyaltyService

SLOT_UNAVAILABLE_MESSAGE = "Bu saat dolu, başka saat seç"

_SQLITE_STAFF_LOCKS_GUARD = threading.Lock()
_SQLITE_STAFF_LOCKS: dict[UUID, threading.Lock] = {}


@contextmanager
def _sqlite_staff_write_lock(db: Session, staff_profile_id: UUID) -> Iterator[None]:
    """Serialize concurrent SQLite booking writes per staff (Postgres uses GiST + FOR UPDATE)."""
    bind = db.get_bind()
    if bind.dialect.name != "sqlite":
        yield
        return
    with _SQLITE_STAFF_LOCKS_GUARD:
        lock = _SQLITE_STAFF_LOCKS.setdefault(staff_profile_id, threading.Lock())
    with lock:
        yield


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def _merge_intervals(
    intervals: list[tuple[datetime, datetime]],
    *,
    bridge_gap_seconds: int = 1,
) -> list[tuple[datetime, datetime]]:
    """Merge overlapping or directly adjacent [start, end) UTC intervals."""
    if not intervals:
        return []
    ordered = sorted(intervals, key=lambda x: x[0])
    merged: list[tuple[datetime, datetime]] = [ordered[0]]
    gap = timedelta(seconds=bridge_gap_seconds)
    for start, end in ordered[1:]:
        prev_start, prev_end = merged[-1]
        if start <= prev_end + gap:
            merged[-1] = (prev_start, max(prev_end, end))
        else:
            merged.append((start, end))
    return merged


def _is_within_windows(
    start_utc: datetime,
    end_utc: datetime,
    windows: list[tuple[datetime, datetime]],
) -> bool:
    return any(w_start <= start_utc and end_utc <= w_end for w_start, w_end in windows)


def _compute_request_hash(payload: BookingCreateRequest) -> str:
    canonical = {
        "shop_id": str(payload.shop_id),
        "staff_profile_id": str(payload.staff_profile_id) if payload.staff_profile_id else None,
        "service_ids": [str(sid) for sid in payload.service_ids],
        "start_at": _ensure_utc(payload.start_at).isoformat(),
        "booking_source": payload.booking_source,
        "hair_model": payload.hair_model.model_dump(mode="json") if payload.hair_model else None,
    }
    raw = json.dumps(canonical, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


class BookingService:
    """Authoritative booking engine with DB exclusion handling, idempotency, and audit/outbox."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.catalog = CatalogService(db)
        self.scheduling = SchedulingService(db)

    def _get_shop(self, shop_id: UUID) -> Shop:
        shop = self.db.get(Shop, shop_id)
        if shop is None or shop.deleted_at is not None:
            raise AppAPIError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="SHOP_NOT_FOUND",
                message="Shop not found.",
            )
        return shop

    def _get_staff(self, shop_id: UUID, staff_profile_id: UUID) -> StaffProfile:
        staff = self.db.scalar(
            select(StaffProfile).where(
                StaffProfile.id == staff_profile_id,
                StaffProfile.shop_id == shop_id,
            )
        )
        if staff is None or not staff.is_bookable:
            raise AppAPIError(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                code="STAFF_NOT_BOOKABLE",
                message="Staff profile is not active or bookable in this shop.",
            )
        return staff

    def _get_active_membership(self, shop_id: UUID, user_id: UUID) -> ShopMembership | None:
        return self.db.scalar(
            select(ShopMembership).where(
                ShopMembership.shop_id == shop_id,
                ShopMembership.user_id == user_id,
                ShopMembership.status == "active",
            )
        )

    def _to_combination_inputs(self, service_ids: list[UUID]) -> list[CombinationItemInput]:
        return [
            CombinationItemInput(service_id=sid, sequence_order=idx)
            for idx, sid in enumerate(service_ids)
        ]

    def _active_staff_bookings_in_range(
        self,
        staff_profile_id: UUID,
        range_start: datetime,
        range_end: datetime,
        *,
        ref_now: datetime,
        for_update: bool = False,
        exclude_booking_id: UUID | None = None,
    ) -> list[Booking]:
        stmt = select(Booking).where(
            Booking.staff_profile_id == staff_profile_id,
            Booking.status.in_(ACTIVE_BOOKING_STATUSES),
            Booking.start_at < range_end,
            Booking.blocked_end_at > range_start,
        )
        if exclude_booking_id is not None:
            stmt = stmt.where(Booking.id != exclude_booking_id)
        if for_update:
            stmt = stmt.with_for_update()
        rows = list(self.db.scalars(stmt).all())
        active: list[Booking] = []
        for row in rows:
            if (
                row.status == "pending"
                and row.pending_expires_at is not None
                and _ensure_utc(row.pending_expires_at) <= ref_now
            ):
                continue
            active.append(row)
        return active

    def _staff_windows_for_range(
        self,
        shop_id: UUID,
        staff_profile_id: UUID,
        start_utc: datetime,
        end_utc: datetime,
        tz: ZoneInfo,
        *,
        ref_now: datetime,
    ) -> list[tuple[datetime, datetime]]:
        start_local_date = start_utc.astimezone(tz).date()
        end_local_date = (end_utc - timedelta(seconds=1)).astimezone(tz).date()
        raw_windows: list[tuple[datetime, datetime]] = []

        cursor_date = start_local_date
        while cursor_date <= end_local_date:
            day_avail = self.scheduling.get_staff_day_availability(
                shop_id,
                staff_profile_id,
                cursor_date,
                now=ref_now,
            )
            for w in day_avail.windows:
                raw_windows.append((_ensure_utc(w.start_at_utc), _ensure_utc(w.end_at_utc)))
            cursor_date += timedelta(days=1)

        return _merge_intervals(raw_windows)

    def _to_booking_response(self, booking: Booking) -> BookingResponse:
        items = list(
            self.db.scalars(
                select(BookingItem)
                .where(BookingItem.booking_id == booking.id)
                .order_by(BookingItem.sort_order.asc())
            ).all()
        )
        hair_model = (
            HairModelSnapshot.model_validate(booking.hair_model_snapshot)
            if booking.hair_model_snapshot is not None
            else None
        )
        policy = (
            CancellationPolicySnapshot.model_validate(booking.cancellation_policy_snapshot)
            if booking.cancellation_policy_snapshot is not None
            else None
        )
        return BookingResponse(
            id=booking.id,
            shop_id=booking.shop_id,
            customer_user_id=booking.customer_user_id,
            staff_profile_id=booking.staff_profile_id,
            staff_display_name_snapshot=booking.staff_display_name_snapshot,
            status=booking.status,
            booking_source=booking.booking_source,
            start_at=_ensure_utc(booking.start_at),
            end_at=_ensure_utc(booking.end_at),
            blocked_end_at=_ensure_utc(booking.blocked_end_at),
            shop_timezone=booking.shop_timezone,
            total_service_minutes=booking.total_service_minutes,
            buffer_minutes=booking.buffer_minutes,
            subtotal=MoneyAmount(amount=booking.subtotal_amount, currency=booking.currency),
            reschedule_count=booking.reschedule_count,
            pending_expires_at=(
                _ensure_utc(booking.pending_expires_at)
                if booking.pending_expires_at is not None
                else None
            ),
            is_late_cancellation=booking.is_late_cancellation,
            cancellation_reason=booking.cancellation_reason,
            cancelled_at=(
                _ensure_utc(booking.cancelled_at) if booking.cancelled_at is not None else None
            ),
            completed_at=(
                _ensure_utc(booking.completed_at) if booking.completed_at is not None else None
            ),
            hair_model_snapshot=hair_model,
            cancellation_policy_snapshot=policy,
            items=[
                BookingItemResponse(
                    id=it.id,
                    service_id=it.service_id,
                    service_name_snapshot=it.service_name_snapshot,
                    duration_minutes_snapshot=it.duration_minutes_snapshot,
                    unit_price=MoneyAmount(amount=it.unit_price_snapshot, currency=it.currency),
                    sort_order=it.sort_order,
                )
                for it in items
            ],
            created_at=_ensure_utc(booking.created_at),
            updated_at=_ensure_utc(booking.updated_at),
        )

    def list_available_slots(
        self,
        shop_id: UUID,
        target_date: date,
        service_ids: list[UUID],
        *,
        staff_profile_id: UUID | None = None,
        slot_step_minutes: int = 15,
        now: datetime | None = None,
    ) -> ShopSlotsAvailabilityResponse:
        """Compute bookable [start, end) slots factoring schedule, breaks, and bookings."""
        shop = self._get_shop(shop_id)
        tz = self.scheduling._get_zoneinfo(shop.timezone)
        ref_now = _ensure_utc(now or utc_now())
        combo_inputs = self._to_combination_inputs(service_ids)

        base_snapshot = self.catalog.build_booking_snapshot(
            shop_id,
            staff_profile_id=staff_profile_id,
            items=combo_inputs,
            require_active=True,
        )

        if staff_profile_id is not None:
            staff_list = [self._get_staff(shop_id, staff_profile_id)]
        else:
            staff_list = list(
                self.db.scalars(
                    select(StaffProfile)
                    .where(
                        StaffProfile.shop_id == shop_id,
                        StaffProfile.is_bookable.is_(True),
                    )
                    .order_by(StaffProfile.display_name.asc())
                ).all()
            )

        slots: list[SlotAvailabilityItem] = []
        step_delta = timedelta(minutes=slot_step_minutes)

        for staff in staff_list:
            try:
                staff_snap = self.catalog.build_booking_snapshot(
                    shop_id,
                    staff_profile_id=staff.id,
                    items=combo_inputs,
                    require_active=True,
                )
            except AppAPIError:
                continue

            total_service_delta = timedelta(minutes=staff_snap.total_service_minutes)
            total_blocked_delta = timedelta(
                minutes=staff_snap.total_service_minutes + staff_snap.buffer_minutes
            )

            day_avail = self.scheduling.get_staff_day_availability(
                shop_id, staff.id, target_date, now=ref_now
            )
            if day_avail.is_closed or not day_avail.windows:
                continue

            base_windows = [
                (_ensure_utc(w.start_at_utc), _ensure_utc(w.end_at_utc)) for w in day_avail.windows
            ]
            min_start = base_windows[0][0]
            max_end = base_windows[-1][1]

            # Include next day's early hours if a late-night service could cross midnight
            next_day_avail = self.scheduling.get_staff_day_availability(
                shop_id, staff.id, target_date + timedelta(days=1), now=ref_now
            )
            if next_day_avail.windows:
                extended_windows = _merge_intervals(
                    base_windows
                    + [
                        (_ensure_utc(w.start_at_utc), _ensure_utc(w.end_at_utc))
                        for w in next_day_avail.windows
                    ]
                )
                max_end = max(max_end, extended_windows[-1][1])
            else:
                extended_windows = base_windows

            active_bookings = self._active_staff_bookings_in_range(
                staff.id, min_start, max_end, ref_now=ref_now
            )
            blocked_intervals = [
                (_ensure_utc(b.start_at), _ensure_utc(b.blocked_end_at)) for b in active_bookings
            ]
            free_windows = subtract_intervals(extended_windows, blocked_intervals)

            for w_start, w_end in free_windows:
                cursor = w_start
                while cursor + total_blocked_delta <= w_end:
                    # Only emit slots whose start falls on the requested local date
                    if cursor.astimezone(tz).date() == target_date:
                        slot_end = cursor + total_service_delta
                        slot_blocked_end = cursor + total_blocked_delta
                        slots.append(
                            SlotAvailabilityItem(
                                staff_profile_id=staff.id,
                                staff_display_name=staff.display_name,
                                start_at_utc=cursor,
                                end_at_utc=slot_end,
                                blocked_end_at_utc=slot_blocked_end,
                                local_start=cursor.astimezone(tz),
                                local_end=slot_end.astimezone(tz),
                            )
                        )
                    cursor += step_delta

        slots.sort(key=lambda s: (s.start_at_utc, s.staff_display_name))
        return ShopSlotsAvailabilityResponse(
            shop_id=shop.id,
            date=target_date,
            shop_timezone=shop.timezone,
            total_service_minutes=base_snapshot.total_service_minutes,
            buffer_minutes=base_snapshot.buffer_minutes,
            subtotal=MoneyAmount(
                amount=base_snapshot.subtotal_amount,
                currency=base_snapshot.currency,
            ),
            slots=slots,
        )

    def create_booking(
        self,
        actor_user_id: UUID,
        payload: BookingCreateRequest,
        idempotency_key: str,
        *,
        correlation_id: str | None = None,
        now: datetime | None = None,
        commit: bool = True,
    ) -> tuple[BookingResponse, bool]:
        """Create a booking atomically with idempotency, server pricing, and outbox event.

        Returns (BookingResponse, is_idempotent_replay).
        """
        ref_now = _ensure_utc(now or utc_now())
        corr_id = correlation_id or f"req-{uuid4()}"
        req_hash = _compute_request_hash(payload)

        existing_idem = self.db.scalar(
            select(BookingIdempotencyKey).where(
                BookingIdempotencyKey.shop_id == payload.shop_id,
                BookingIdempotencyKey.customer_user_id == actor_user_id,
                BookingIdempotencyKey.idempotency_key == idempotency_key,
            )
        )
        if existing_idem is not None:
            if existing_idem.request_hash != req_hash:
                raise AppAPIError(
                    status_code=status.HTTP_409_CONFLICT,
                    code="IDEMPOTENCY_KEY_REUSE_MISMATCH",
                    message="Idempotency-Key was already used with a different booking payload.",
                )
            existing_booking = self.db.get(Booking, existing_idem.booking_id)
            if existing_booking is not None:
                return self._to_booking_response(existing_booking), True

        shop = self._get_shop(payload.shop_id)
        tz = self.scheduling._get_zoneinfo(shop.timezone)
        start_utc = _ensure_utc(payload.start_at)
        if start_utc < ref_now:
            raise AppAPIError(
                status_code=status.HTTP_409_CONFLICT,
                code="SLOT_IN_PAST",
                message=SLOT_UNAVAILABLE_MESSAGE,
            )

        if payload.booking_source == "walk_in":
            membership = self._get_active_membership(shop.id, actor_user_id)
            if membership is None or not (
                has_shop_permission(membership.role, ShopPermission.BOOKING_MANAGE_ANY)
                or has_shop_permission(membership.role, ShopPermission.BOOKING_MANAGE_SELF)
            ):
                raise AppAPIError(
                    status_code=status.HTTP_403_FORBIDDEN,
                    code="FORBIDDEN",
                    message="Only active shop staff or managers can create walk-in bookings.",
                )

        combo_inputs = self._to_combination_inputs(payload.service_ids)

        if payload.staff_profile_id is not None:
            candidate_staff = [self._get_staff(shop.id, payload.staff_profile_id)]
        else:
            candidate_staff = list(
                self.db.scalars(
                    select(StaffProfile)
                    .where(
                        StaffProfile.shop_id == shop.id,
                        StaffProfile.is_bookable.is_(True),
                    )
                    .order_by(StaffProfile.display_name.asc())
                ).all()
            )
            if not candidate_staff:
                raise AppAPIError(
                    status_code=status.HTTP_409_CONFLICT,
                    code="SLOT_UNAVAILABLE",
                    message=SLOT_UNAVAILABLE_MESSAGE,
                )

        for staff in candidate_staff:
            try:
                snap = self.catalog.build_booking_snapshot(
                    shop.id,
                    staff_profile_id=staff.id,
                    items=combo_inputs,
                    require_active=True,
                )
            except AppAPIError:
                if payload.staff_profile_id is not None:
                    raise
                continue

            cand_end = start_utc + timedelta(minutes=snap.total_service_minutes)
            cand_blocked_end = cand_end + timedelta(minutes=snap.buffer_minutes)

            with _sqlite_staff_write_lock(self.db, staff.id):
                # Lock staff row on PostgreSQL alongside GiST exclusion constraint
                self.db.scalar(
                    select(StaffProfile.id).where(StaffProfile.id == staff.id).with_for_update()
                )

                # Release any expired pending holds for this staff inside the same transaction
                expire_stale_pending_bookings(
                    self.db,
                    staff_profile_id=staff.id,
                    now=ref_now,
                    correlation_id=corr_id,
                    commit=False,
                )

                windows = self._staff_windows_for_range(
                    shop.id, staff.id, start_utc, cand_blocked_end, tz, ref_now=ref_now
                )
                if not _is_within_windows(start_utc, cand_blocked_end, windows):
                    continue

                conflicts = self._active_staff_bookings_in_range(
                    staff.id,
                    start_utc,
                    cand_blocked_end,
                    ref_now=ref_now,
                    for_update=True,
                )
                if conflicts:
                    continue

                return self._persist_booking_in_tx(
                    shop=shop,
                    staff=staff,
                    actor_user_id=actor_user_id,
                    payload=payload,
                    idempotency_key=idempotency_key,
                    req_hash=req_hash,
                    corr_id=corr_id,
                    ref_now=ref_now,
                    start_utc=start_utc,
                    end_utc=cand_end,
                    blocked_end_utc=cand_blocked_end,
                    snapshot=snap,
                    commit=commit,
                )

        raise AppAPIError(
            status_code=status.HTTP_409_CONFLICT,
            code="SLOT_CONFLICT",
            message=SLOT_UNAVAILABLE_MESSAGE,
        )

    def _persist_booking_in_tx(
        self,
        *,
        shop: Shop,
        staff: StaffProfile,
        actor_user_id: UUID,
        payload: BookingCreateRequest,
        idempotency_key: str,
        req_hash: str,
        corr_id: str,
        ref_now: datetime,
        start_utc: datetime,
        end_utc: datetime,
        blocked_end_utc: datetime,
        snapshot: BookingSnapshotPreview,
        commit: bool = True,
    ) -> tuple[BookingResponse, bool]:
        initial_status = "confirmed" if shop.booking_approval_mode == "auto" else "pending"
        pending_expires_at = (
            ref_now + timedelta(minutes=DEFAULT_PENDING_HOLD_MINUTES)
            if initial_status == "pending"
            else None
        )
        if inspect(self.db.get_bind()).has_table("shop_trust_policies"):
            trust_service = TrustLoyaltyService(self.db)
            shop_policy = trust_service.get_shop_policy(shop.id)
            deposit_eval = trust_service.evaluate_deposit_requirement(
                shop.id,
                actor_user_id,
                subtotal_amount=snapshot.subtotal_amount,
                now=ref_now,
            )
            policy_snapshot = CancellationPolicySnapshot(
                free_cancel_before_minutes=shop_policy.free_cancel_before_minutes,
                reschedule_before_minutes=shop_policy.reschedule_before_minutes,
                no_show_grace_minutes=shop_policy.late_tolerance_minutes,
                allow_reschedule=shop_policy.max_reschedules_per_booking > 0,
                max_reschedules=shop_policy.max_reschedules_per_booking,
                deposit_required=deposit_eval.deposit_required,
                deposit_rate=str(deposit_eval.deposit_rate),
                deposit_reason=deposit_eval.reason,
            ).model_dump(mode="json")
        else:
            policy_snapshot = CancellationPolicySnapshot().model_dump(mode="json")

        booking = Booking(
            shop_id=shop.id,
            customer_user_id=actor_user_id,
            staff_profile_id=staff.id,
            status=initial_status,
            booking_source=payload.booking_source,
            start_at=start_utc,
            end_at=end_utc,
            blocked_end_at=blocked_end_utc,
            total_service_minutes=snapshot.total_service_minutes,
            buffer_minutes=snapshot.buffer_minutes,
            subtotal_amount=snapshot.subtotal_amount,
            currency=snapshot.currency,
            shop_timezone=shop.timezone,
            pending_expires_at=pending_expires_at,
            reschedule_count=0,
            staff_display_name_snapshot=staff.display_name,
            hair_model_snapshot=(
                payload.hair_model.model_dump(mode="json") if payload.hair_model else None
            ),
            cancellation_policy_snapshot=policy_snapshot,
        )
        self.db.add(booking)
        self.db.flush()

        for snap_item in snapshot.items:
            self.db.add(
                BookingItem(
                    shop_id=shop.id,
                    booking_id=booking.id,
                    service_id=snap_item.service_id,
                    service_name_snapshot=snap_item.service_name_snapshot,
                    duration_minutes_snapshot=snap_item.duration_minutes_snapshot,
                    unit_price_snapshot=snap_item.unit_price_snapshot,
                    currency=snap_item.currency,
                    sort_order=snap_item.sort_order,
                )
            )

        self.db.add(
            BookingIdempotencyKey(
                shop_id=shop.id,
                customer_user_id=actor_user_id,
                idempotency_key=idempotency_key,
                request_hash=req_hash,
                booking_id=booking.id,
                response_status_code=status.HTTP_201_CREATED,
            )
        )
        self.db.add(
            AuditLog(
                actor_user_id=actor_user_id,
                shop_id=shop.id,
                action="booking.created",
                entity_type="booking",
                entity_id=str(booking.id),
                correlation_id=corr_id,
                before_state=None,
                after_state={
                    "status": initial_status,
                    "staff_profile_id": str(staff.id),
                    "start_at": start_utc.isoformat(),
                    "blocked_end_at": blocked_end_utc.isoformat(),
                    "subtotal_amount": str(snapshot.subtotal_amount),
                },
            )
        )
        self.db.add(
            OutboxEvent(
                shop_id=shop.id,
                aggregate_type="booking",
                aggregate_id=str(booking.id),
                event_type="booking.created",
                payload={
                    "booking_id": str(booking.id),
                    "shop_id": str(shop.id),
                    "customer_user_id": str(actor_user_id),
                    "staff_profile_id": str(staff.id),
                    "status": initial_status,
                    "start_at": start_utc.isoformat(),
                    "end_at": end_utc.isoformat(),
                },
                status="pending",
                correlation_id=corr_id,
                available_at=ref_now,
            )
        )

        try:
            if commit:
                self.db.commit()
            else:
                self.db.flush()
        except IntegrityError as exc:
            self.db.rollback()
            race_idem = self.db.scalar(
                select(BookingIdempotencyKey).where(
                    BookingIdempotencyKey.shop_id == payload.shop_id,
                    BookingIdempotencyKey.customer_user_id == actor_user_id,
                    BookingIdempotencyKey.idempotency_key == idempotency_key,
                )
            )
            if race_idem is not None:
                if race_idem.request_hash != req_hash:
                    raise AppAPIError(
                        status_code=status.HTTP_409_CONFLICT,
                        code="IDEMPOTENCY_KEY_REUSE_MISMATCH",
                        message=(
                            "Idempotency-Key was already used with a different booking payload."
                        ),
                    ) from exc
                existing_booking = self.db.get(Booking, race_idem.booking_id)
                if existing_booking is not None:
                    return self._to_booking_response(existing_booking), True

            raise AppAPIError(
                status_code=status.HTTP_409_CONFLICT,
                code="SLOT_CONFLICT",
                message=SLOT_UNAVAILABLE_MESSAGE,
            ) from exc

        self.db.refresh(booking)
        return self._to_booking_response(booking), False

    def _assert_can_view_booking(self, booking: Booking, actor_user_id: UUID) -> None:
        if booking.customer_user_id == actor_user_id:
            return
        membership = self._get_active_membership(booking.shop_id, actor_user_id)
        if membership is None:
            raise AppAPIError(
                status_code=status.HTTP_403_FORBIDDEN,
                code="FORBIDDEN",
                message="You do not have access to this booking.",
            )
        if has_shop_permission(membership.role, ShopPermission.BOOKING_READ_ANY):
            return
        if has_shop_permission(membership.role, ShopPermission.BOOKING_READ_SELF):
            own_staff = self.db.scalar(
                select(StaffProfile).where(
                    StaffProfile.id == booking.staff_profile_id,
                    StaffProfile.shop_id == booking.shop_id,
                    StaffProfile.user_id == actor_user_id,
                )
            )
            if own_staff is not None:
                return
        raise AppAPIError(
            status_code=status.HTTP_403_FORBIDDEN,
            code="FORBIDDEN",
            message="You do not have access to this booking.",
        )

    def get_booking_detail(self, booking_id: UUID, actor_user_id: UUID) -> BookingResponse:
        booking = self.db.get(Booking, booking_id)
        if booking is None:
            raise AppAPIError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="BOOKING_NOT_FOUND",
                message="Booking not found.",
            )
        self._assert_can_view_booking(booking, actor_user_id)
        return self._to_booking_response(booking)

    def list_customer_bookings(
        self,
        customer_user_id: UUID,
        *,
        status_filter: str | None = None,
        upcoming_only: bool = False,
        history_only: bool = False,
        now: datetime | None = None,
    ) -> BookingListResponse:
        ref_now = _ensure_utc(now or utc_now())
        stmt = select(Booking).where(Booking.customer_user_id == customer_user_id)
        if status_filter is not None:
            stmt = stmt.where(Booking.status == status_filter)
        if upcoming_only:
            stmt = stmt.where(
                Booking.status.in_(ACTIVE_BOOKING_STATUSES),
                Booking.start_at >= ref_now,
            )
        elif history_only:
            stmt = stmt.where(
                (~Booking.status.in_(ACTIVE_BOOKING_STATUSES)) | (Booking.start_at < ref_now)
            )
        stmt = stmt.order_by(Booking.start_at.desc())
        rows = list(self.db.scalars(stmt).all())
        return BookingListResponse(
            items=[self._to_booking_response(b) for b in rows],
            total=len(rows),
        )

    def list_shop_bookings(
        self,
        shop_id: UUID,
        actor_user_id: UUID,
        membership: ShopMembership,
        *,
        staff_profile_id: UUID | None = None,
        status_filter: str | None = None,
        from_at: datetime | None = None,
        to_at: datetime | None = None,
    ) -> BookingListResponse:
        stmt = select(Booking).where(Booking.shop_id == shop_id)

        if has_shop_permission(membership.role, ShopPermission.BOOKING_READ_ANY):
            if staff_profile_id is not None:
                stmt = stmt.where(Booking.staff_profile_id == staff_profile_id)
        elif has_shop_permission(membership.role, ShopPermission.BOOKING_READ_SELF):
            own_staff = self.db.scalar(
                select(StaffProfile).where(
                    StaffProfile.shop_id == shop_id,
                    StaffProfile.user_id == actor_user_id,
                )
            )
            if own_staff is None:
                return BookingListResponse(items=[], total=0)
            if staff_profile_id is not None and staff_profile_id != own_staff.id:
                raise AppAPIError(
                    status_code=status.HTTP_403_FORBIDDEN,
                    code="FORBIDDEN",
                    message="Staff members can only view their own bookings.",
                )
            stmt = stmt.where(Booking.staff_profile_id == own_staff.id)
        else:
            raise AppAPIError(
                status_code=status.HTTP_403_FORBIDDEN,
                code="FORBIDDEN",
                message="You do not have permission to list shop bookings.",
            )

        if status_filter is not None:
            stmt = stmt.where(Booking.status == status_filter)
        if from_at is not None:
            stmt = stmt.where(Booking.start_at >= _ensure_utc(from_at))
        if to_at is not None:
            stmt = stmt.where(Booking.start_at < _ensure_utc(to_at))

        stmt = stmt.order_by(Booking.start_at.asc())
        rows = list(self.db.scalars(stmt).all())
        return BookingListResponse(
            items=[self._to_booking_response(b) for b in rows],
            total=len(rows),
        )

    def transition_booking(
        self,
        booking_id: UUID,
        actor_user_id: UUID,
        target_status: str,
        *,
        reason: str | None = None,
        correlation_id: str | None = None,
        now: datetime | None = None,
    ) -> BookingResponse:
        ref_now = _ensure_utc(now or utc_now())
        corr_id = correlation_id or f"req-{uuid4()}"

        booking = self.db.get(Booking, booking_id)
        if booking is None:
            raise AppAPIError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="BOOKING_NOT_FOUND",
                message="Booking not found.",
            )

        # Auto-expire stale pending booking before evaluating state transition
        if (
            booking.status == "pending"
            and booking.pending_expires_at is not None
            and _ensure_utc(booking.pending_expires_at) <= ref_now
        ):
            expire_stale_pending_bookings(
                self.db,
                staff_profile_id=booking.staff_profile_id,
                now=ref_now,
                correlation_id=corr_id,
                commit=True,
            )
            self.db.refresh(booking)

        if target_status == "cancelled_by_customer":
            if booking.customer_user_id != actor_user_id:
                raise AppAPIError(
                    status_code=status.HTTP_403_FORBIDDEN,
                    code="FORBIDDEN",
                    message="Only the booking customer can perform a customer cancellation.",
                )
        else:
            membership = self._get_active_membership(booking.shop_id, actor_user_id)
            if membership is None:
                raise AppAPIError(
                    status_code=status.HTTP_403_FORBIDDEN,
                    code="FORBIDDEN",
                    message="You do not have permission to update this booking.",
                )
            if not has_shop_permission(membership.role, ShopPermission.BOOKING_MANAGE_ANY):
                if not has_shop_permission(membership.role, ShopPermission.BOOKING_MANAGE_SELF):
                    raise AppAPIError(
                        status_code=status.HTTP_403_FORBIDDEN,
                        code="FORBIDDEN",
                        message="You do not have permission to update this booking.",
                    )
                own_staff = self.db.scalar(
                    select(StaffProfile).where(
                        StaffProfile.id == booking.staff_profile_id,
                        StaffProfile.shop_id == booking.shop_id,
                        StaffProfile.user_id == actor_user_id,
                    )
                )
                if own_staff is None:
                    raise AppAPIError(
                        status_code=status.HTTP_403_FORBIDDEN,
                        code="FORBIDDEN",
                        message="Staff can only manage their own bookings.",
                    )

        assert_booking_transition(booking.status, target_status)

        if target_status == "no_show":
            policy = booking.cancellation_policy_snapshot or {}
            grace_minutes = int(policy.get("no_show_grace_minutes", 10))
            earliest_no_show = _ensure_utc(booking.start_at) + timedelta(minutes=grace_minutes)
            if ref_now < earliest_no_show:
                raise AppAPIError(
                    status_code=status.HTTP_409_CONFLICT,
                    code="NO_SHOW_TOO_EARLY",
                    message=(
                        f"Booking cannot be marked no_show before {grace_minutes} minutes "
                        "after start_at."
                    ),
                )

        before_state = {"status": booking.status}
        booking.status = target_status
        trust_enabled = inspect(self.db.get_bind()).has_table("shop_trust_policies")
        trust_service = TrustLoyaltyService(self.db) if trust_enabled else None

        if target_status == "confirmed":
            booking.pending_expires_at = None
        elif target_status in {"cancelled_by_customer", "cancelled_by_shop"}:
            booking.cancelled_at = ref_now
            booking.cancellation_reason = reason
            policy = booking.cancellation_policy_snapshot or {}
            free_before_min = int(policy.get("free_cancel_before_minutes", 120))
            if target_status == "cancelled_by_customer":
                minutes_until_start = (_ensure_utc(booking.start_at) - ref_now).total_seconds() / 60
                booking.is_late_cancellation = minutes_until_start < free_before_min
                if booking.is_late_cancellation and trust_service is not None:
                    trust_service.record_late_cancellation(
                        booking,
                        actor_user_id,
                        now=ref_now,
                        correlation_id=corr_id,
                        commit=False,
                    )
            if trust_service is not None:
                trust_service.reverse_booking_loyalty(
                    booking,
                    actor_user_id,
                    reason=reason or f"Booking {target_status}",
                    now=ref_now,
                    correlation_id=corr_id,
                    commit=False,
                )
        elif target_status == "rejected":
            booking.cancellation_reason = reason
            if trust_service is not None:
                trust_service.reverse_booking_loyalty(
                    booking,
                    actor_user_id,
                    reason=reason or "Booking rejected",
                    now=ref_now,
                    correlation_id=corr_id,
                    commit=False,
                )
        elif target_status == "completed":
            booking.completed_at = ref_now
            if trust_service is not None:
                trust_service.earn_points_for_completed_booking(
                    booking,
                    actor_user_id,
                    now=ref_now,
                    correlation_id=corr_id,
                    commit=False,
                )
        elif target_status == "no_show":
            if trust_service is not None:
                trust_service.record_no_show_incident(
                    booking,
                    actor_user_id,
                    evidence_note=reason,
                    now=ref_now,
                    correlation_id=corr_id,
                    commit=False,
                )

        after_state = {
            "status": booking.status,
            "is_late_cancellation": booking.is_late_cancellation,
            "cancellation_reason": booking.cancellation_reason,
        }

        self.db.add(
            AuditLog(
                actor_user_id=actor_user_id,
                shop_id=booking.shop_id,
                action=f"booking.{target_status}",
                entity_type="booking",
                entity_id=str(booking.id),
                correlation_id=corr_id,
                before_state=before_state,
                after_state=after_state,
            )
        )
        self.db.add(
            OutboxEvent(
                shop_id=booking.shop_id,
                aggregate_type="booking",
                aggregate_id=str(booking.id),
                event_type=f"booking.{target_status}",
                payload={
                    "booking_id": str(booking.id),
                    "shop_id": str(booking.shop_id),
                    "customer_user_id": str(booking.customer_user_id),
                    "staff_profile_id": str(booking.staff_profile_id),
                    "status": target_status,
                },
                status="pending",
                correlation_id=corr_id,
                available_at=ref_now,
            )
        )
        self.db.commit()
        self.db.refresh(booking)
        return self._to_booking_response(booking)

    def cancel_booking_auto_actor(
        self,
        booking_id: UUID,
        actor_user_id: UUID,
        *,
        reason: str | None = None,
        correlation_id: str | None = None,
        now: datetime | None = None,
    ) -> BookingResponse:
        """Cancel a booking as either customer or shop staff/owner based on actor identity."""
        booking = self.db.get(Booking, booking_id)
        if booking is None:
            raise AppAPIError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="BOOKING_NOT_FOUND",
                message="Booking not found.",
            )
        if booking.customer_user_id == actor_user_id:
            target = "cancelled_by_customer"
        else:
            target = "cancelled_by_shop"
        return self.transition_booking(
            booking_id,
            actor_user_id,
            target,
            reason=reason,
            correlation_id=correlation_id,
            now=now,
        )

    def reschedule_booking(
        self,
        booking_id: UUID,
        actor_user_id: UUID,
        new_start_at: datetime,
        *,
        reason: str | None = None,
        correlation_id: str | None = None,
        now: datetime | None = None,
    ) -> BookingResponse:
        """Atomically reschedule a confirmed booking once without creating double-booking."""
        ref_now = _ensure_utc(now or utc_now())
        new_start_utc = _ensure_utc(new_start_at)
        corr_id = correlation_id or f"req-{uuid4()}"

        booking = self.db.get(Booking, booking_id)
        if booking is None:
            raise AppAPIError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="BOOKING_NOT_FOUND",
                message="Booking not found.",
            )

        if booking.customer_user_id != actor_user_id:
            membership = self._get_active_membership(booking.shop_id, actor_user_id)
            if membership is None or not has_shop_permission(
                membership.role, ShopPermission.BOOKING_MANAGE_ANY
            ):
                raise AppAPIError(
                    status_code=status.HTTP_403_FORBIDDEN,
                    code="FORBIDDEN",
                    message="You do not have permission to reschedule this booking.",
                )

        if booking.status != "confirmed":
            raise AppAPIError(
                status_code=status.HTTP_409_CONFLICT,
                code="BOOKING_NOT_RESCHEDULABLE",
                message="Only confirmed bookings can be rescheduled.",
            )

        policy = booking.cancellation_policy_snapshot or {}
        max_reschedules = int(policy.get("max_reschedules", 1))
        reschedule_before_min = int(policy.get("reschedule_before_minutes", 120))
        if booking.reschedule_count >= max_reschedules:
            raise AppAPIError(
                status_code=status.HTTP_409_CONFLICT,
                code="RESCHEDULE_LIMIT_REACHED",
                message="Booking has already been rescheduled the maximum allowed times.",
            )

        if ref_now > _ensure_utc(booking.start_at) - timedelta(minutes=reschedule_before_min):
            raise AppAPIError(
                status_code=status.HTTP_409_CONFLICT,
                code="RESCHEDULE_WINDOW_CLOSED",
                message=(
                    f"Bookings can only be rescheduled at least {reschedule_before_min} minutes "
                    "before start_at."
                ),
            )

        if new_start_utc <= ref_now:
            raise AppAPIError(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                code="INVALID_RESCHEDULE_TIME",
                message="New booking start time must be in the future.",
            )

        shop = self._get_shop(booking.shop_id)
        new_end_utc = new_start_utc + timedelta(minutes=booking.total_service_minutes)
        new_blocked_end_utc = new_end_utc + timedelta(minutes=booking.buffer_minutes)

        with _sqlite_staff_write_lock(self.db, booking.staff_profile_id):
            windows = self._staff_windows_for_range(
                shop.id,
                booking.staff_profile_id,
                new_start_utc,
                new_blocked_end_utc,
                ZoneInfo(shop.timezone),
                ref_now=ref_now,
            )
            if not _is_within_windows(new_start_utc, new_blocked_end_utc, windows):
                raise AppAPIError(
                    status_code=status.HTTP_409_CONFLICT,
                    code="SLOT_OUTSIDE_WORKING_HOURS",
                    message="Requested reschedule slot is outside staff working hours.",
                )

            conflicts = self._active_staff_bookings_in_range(
                booking.staff_profile_id,
                new_start_utc,
                new_blocked_end_utc,
                ref_now=ref_now,
                for_update=True,
                exclude_booking_id=booking.id,
            )
            if conflicts:
                raise AppAPIError(
                    status_code=status.HTTP_409_CONFLICT,
                    code="SLOT_CONFLICT",
                    message="Requested reschedule slot conflicts with an existing booking.",
                )

            before_state = {
                "start_at": _ensure_utc(booking.start_at).isoformat(),
                "end_at": _ensure_utc(booking.end_at).isoformat(),
                "reschedule_count": booking.reschedule_count,
            }
            booking.start_at = new_start_utc
            booking.end_at = new_end_utc
            booking.blocked_end_at = new_blocked_end_utc
            booking.reschedule_count += 1

            self.db.add(
                AuditLog(
                    actor_user_id=actor_user_id,
                    shop_id=booking.shop_id,
                    action="booking.rescheduled",
                    entity_type="booking",
                    entity_id=str(booking.id),
                    correlation_id=corr_id,
                    before_state=before_state,
                    after_state={
                        "start_at": new_start_utc.isoformat(),
                        "end_at": new_end_utc.isoformat(),
                        "reschedule_count": booking.reschedule_count,
                        "reason": reason,
                    },
                )
            )
            self.db.add(
                OutboxEvent(
                    shop_id=booking.shop_id,
                    aggregate_type="booking",
                    aggregate_id=str(booking.id),
                    event_type="booking.rescheduled",
                    payload={
                        "booking_id": str(booking.id),
                        "shop_id": str(booking.shop_id),
                        "customer_user_id": str(booking.customer_user_id),
                        "staff_profile_id": str(booking.staff_profile_id),
                        "new_start_at": new_start_utc.isoformat(),
                    },
                    status="pending",
                    correlation_id=corr_id,
                    available_at=ref_now,
                )
            )
            try:
                self.db.commit()
            except IntegrityError as exc:
                self.db.rollback()
                raise AppAPIError(
                    status_code=status.HTTP_409_CONFLICT,
                    code="SLOT_CONFLICT",
                    message="Requested reschedule slot conflicts with an existing booking.",
                ) from exc

        self.db.refresh(booking)
        return self._to_booking_response(booking)
