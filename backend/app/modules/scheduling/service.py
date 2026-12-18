"""Business logic for Phase 05 scheduling, timezone/DST availability, and impact checks."""

from __future__ import annotations

from datetime import UTC, date, datetime, time
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.api_standards import AppAPIError
from app.db.base import utc_now
from app.modules.bookings.models import Booking
from app.modules.scheduling.models import Break, ScheduleException, TimeOff, WorkingHour
from app.modules.scheduling.schemas import (
    AvailabilityWindow,
    BreakCreateRequest,
    BreakResponse,
    ScheduleExceptionCreateRequest,
    ScheduleExceptionResponse,
    StaffDayAvailabilityResponse,
    TimeOffCreateRequest,
    TimeOffResponse,
    WorkingHourResponse,
    WorkingHoursUpsertRequest,
    WorkingHoursUpsertResponse,
)
from app.modules.services.schemas import AffectedBookingSummary
from app.modules.services.service import (
    ACTIVE_BOOKING_STATUSES,
    raise_if_affected_bookings_unconfirmed,
)
from app.modules.shops.models import Shop, StaffProfile


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def local_time_to_utc(
    local_date: date, local_time: time, tz: ZoneInfo, *, fold: int = 0
) -> datetime:
    """Convert a shop-local date & time to UTC, handling DST gaps and folds safely."""
    naive = datetime.combine(local_date, local_time)
    aware = naive.replace(tzinfo=tz, fold=fold)
    utc_dt = aware.astimezone(UTC)
    # Check for spring-forward gap (non-existent wall time):
    roundtrip = utc_dt.astimezone(tz)
    if roundtrip.replace(tzinfo=None) != naive and fold == 0:
        # Advance to the exact instant after the gap by re-interpreting the roundtripped wall time.
        return utc_dt
    return utc_dt


def subtract_intervals(
    base: list[tuple[datetime, datetime]],
    blocked: list[tuple[datetime, datetime]],
) -> list[tuple[datetime, datetime]]:
    """Subtract blocked UTC intervals from base UTC intervals."""
    result = list(base)
    for b_start, b_end in blocked:
        if b_end <= b_start:
            continue
        next_result: list[tuple[datetime, datetime]] = []
        for w_start, w_end in result:
            if b_end <= w_start or b_start >= w_end:
                next_result.append((w_start, w_end))
                continue
            if b_start > w_start:
                next_result.append((w_start, b_start))
            if b_end < w_end:
                next_result.append((b_end, w_end))
        result = next_result
    return sorted(result, key=lambda x: x[0])


class SchedulingService:
    """Authoritative working hours, breaks, time-off, exceptions, and availability service."""

    def __init__(self, db: Session) -> None:
        self.db = db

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
        if staff is None:
            raise AppAPIError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="STAFF_NOT_FOUND",
                message="Staff profile not found in this shop.",
            )
        return staff

    @staticmethod
    def _get_zoneinfo(tz_name: str) -> ZoneInfo:
        try:
            return ZoneInfo(tz_name)
        except ZoneInfoNotFoundError as exc:
            raise AppAPIError(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                code="INVALID_TIMEZONE",
                message=f"Unsupported shop timezone '{tz_name}'.",
            ) from exc

    def _active_future_bookings(
        self,
        shop_id: UUID,
        *,
        staff_profile_id: UUID | None = None,
        now: datetime | None = None,
    ) -> list[Booking]:
        ref_now = now or utc_now()
        stmt = (
            select(Booking)
            .where(
                Booking.shop_id == shop_id,
                Booking.status.in_(ACTIVE_BOOKING_STATUSES),
                Booking.start_at >= ref_now,
            )
            .order_by(Booking.start_at.asc())
        )
        if staff_profile_id is not None:
            stmt = stmt.where(Booking.staff_profile_id == staff_profile_id)
        return list(self.db.scalars(stmt).all())

    @staticmethod
    def _to_affected_summary(b: Booking) -> AffectedBookingSummary:
        return AffectedBookingSummary(
            booking_id=b.id,
            staff_profile_id=b.staff_profile_id,
            status=b.status,
            start_at=_ensure_utc(b.start_at),
            end_at=_ensure_utc(b.end_at),
        )

    def upsert_working_hours(
        self,
        shop_id: UUID,
        payload: WorkingHoursUpsertRequest,
        *,
        now: datetime | None = None,
    ) -> WorkingHoursUpsertResponse:
        shop = self._get_shop(shop_id)
        if payload.staff_profile_id is not None:
            self._get_staff(shop_id, payload.staff_profile_id)

        tz = self._get_zoneinfo(shop.timezone)
        bookings = self._active_future_bookings(
            shop_id, staff_profile_id=payload.staff_profile_id, now=now
        )
        by_day = {item.day_of_week: item for item in payload.hours}
        affected: list[AffectedBookingSummary] = []

        for b in bookings:
            local_start = _ensure_utc(b.start_at).astimezone(tz)
            rule = by_day.get(local_start.weekday())
            if rule is None:
                continue
            if rule.is_closed:
                affected.append(self._to_affected_summary(b))
                continue
            day_start_utc = local_time_to_utc(local_start.date(), rule.start_time, tz, fold=0)
            day_end_utc = local_time_to_utc(local_start.date(), rule.end_time, tz, fold=1)
            b_start = _ensure_utc(b.start_at)
            b_blocked_end = _ensure_utc(b.blocked_end_at)
            if b_start < day_start_utc or b_blocked_end > day_end_utc:
                affected.append(self._to_affected_summary(b))

        raise_if_affected_bookings_unconfirmed(
            affected,
            acknowledge=payload.acknowledge_affected_bookings,
            reason="Working hours update impacts existing active future bookings. "
            "Existing bookings will not be cancelled automatically; confirm acknowledgement.",
        )

        saved: list[WorkingHour] = []
        for item in payload.hours:
            existing = self.db.scalar(
                select(WorkingHour).where(
                    WorkingHour.shop_id == shop_id,
                    WorkingHour.staff_profile_id == payload.staff_profile_id,
                    WorkingHour.day_of_week == item.day_of_week,
                )
            )
            if existing is None:
                existing = WorkingHour(
                    shop_id=shop_id,
                    staff_profile_id=payload.staff_profile_id,
                    day_of_week=item.day_of_week,
                    start_time=item.start_time,
                    end_time=item.end_time,
                    is_closed=item.is_closed,
                )
                self.db.add(existing)
            else:
                existing.start_time = item.start_time
                existing.end_time = item.end_time
                existing.is_closed = item.is_closed
            saved.append(existing)

        self.db.commit()
        for row in saved:
            self.db.refresh(row)

        return WorkingHoursUpsertResponse(
            items=[
                WorkingHourResponse(
                    id=r.id,
                    shop_id=r.shop_id,
                    staff_profile_id=r.staff_profile_id,
                    day_of_week=r.day_of_week,
                    start_time=r.start_time,
                    end_time=r.end_time,
                    is_closed=r.is_closed,
                )
                for r in saved
            ],
            affected_bookings=affected,
        )

    def create_break(
        self,
        shop_id: UUID,
        payload: BreakCreateRequest,
        *,
        now: datetime | None = None,
    ) -> BreakResponse:
        shop = self._get_shop(shop_id)
        self._get_staff(shop_id, payload.staff_profile_id)
        tz = self._get_zoneinfo(shop.timezone)

        bookings = self._active_future_bookings(
            shop_id, staff_profile_id=payload.staff_profile_id, now=now
        )
        affected: list[AffectedBookingSummary] = []
        for b in bookings:
            local_start = _ensure_utc(b.start_at).astimezone(tz)
            if local_start.weekday() != payload.day_of_week:
                continue
            brk_start = local_time_to_utc(local_start.date(), payload.start_time, tz, fold=0)
            brk_end = local_time_to_utc(local_start.date(), payload.end_time, tz, fold=1)
            if _ensure_utc(b.start_at) < brk_end and _ensure_utc(b.blocked_end_at) > brk_start:
                affected.append(self._to_affected_summary(b))

        raise_if_affected_bookings_unconfirmed(
            affected,
            acknowledge=payload.acknowledge_affected_bookings,
            reason="Break overlaps existing active future bookings. "
            "Existing bookings will not be cancelled automatically; confirm acknowledgement.",
        )

        brk = Break(
            shop_id=shop_id,
            staff_profile_id=payload.staff_profile_id,
            day_of_week=payload.day_of_week,
            start_time=payload.start_time,
            end_time=payload.end_time,
            label=payload.label.strip(),
        )
        self.db.add(brk)
        self.db.commit()
        self.db.refresh(brk)
        return BreakResponse(
            id=brk.id,
            shop_id=brk.shop_id,
            staff_profile_id=brk.staff_profile_id,
            day_of_week=brk.day_of_week,
            start_time=brk.start_time,
            end_time=brk.end_time,
            label=brk.label,
            affected_bookings=affected,
        )

    def create_time_off(
        self,
        shop_id: UUID,
        created_by: UUID,
        payload: TimeOffCreateRequest,
        *,
        now: datetime | None = None,
    ) -> TimeOffResponse:
        self._get_shop(shop_id)
        if payload.staff_profile_id is not None:
            self._get_staff(shop_id, payload.staff_profile_id)

        start_utc = _ensure_utc(payload.start_at)
        end_utc = _ensure_utc(payload.end_at)
        affected: list[AffectedBookingSummary] = []

        if payload.status.value == "approved":
            bookings = self._active_future_bookings(
                shop_id, staff_profile_id=payload.staff_profile_id, now=now
            )
            for b in bookings:
                if _ensure_utc(b.start_at) < end_utc and _ensure_utc(b.blocked_end_at) > start_utc:
                    affected.append(self._to_affected_summary(b))

            raise_if_affected_bookings_unconfirmed(
                affected,
                acknowledge=payload.acknowledge_affected_bookings,
                reason="Time-off overlaps existing active future bookings. "
                "Existing bookings will not be cancelled automatically; confirm acknowledgement.",
            )

        record = TimeOff(
            shop_id=shop_id,
            staff_profile_id=payload.staff_profile_id,
            start_at=start_utc,
            end_at=end_utc,
            reason=payload.reason.strip() if payload.reason else None,
            status=payload.status.value,
            created_by=created_by,
        )
        self.db.add(record)
        self.db.commit()
        self.db.refresh(record)
        return TimeOffResponse(
            id=record.id,
            shop_id=record.shop_id,
            staff_profile_id=record.staff_profile_id,
            start_at=_ensure_utc(record.start_at),
            end_at=_ensure_utc(record.end_at),
            reason=record.reason,
            status=record.status,
            affected_bookings=affected,
        )

    def create_schedule_exception(
        self,
        shop_id: UUID,
        created_by: UUID,
        payload: ScheduleExceptionCreateRequest,
        *,
        now: datetime | None = None,
    ) -> ScheduleExceptionResponse:
        shop = self._get_shop(shop_id)
        if payload.staff_profile_id is not None:
            self._get_staff(shop_id, payload.staff_profile_id)

        tz = self._get_zoneinfo(shop.timezone)
        bookings = self._active_future_bookings(
            shop_id, staff_profile_id=payload.staff_profile_id, now=now
        )
        affected: list[AffectedBookingSummary] = []
        for b in bookings:
            local_start = _ensure_utc(b.start_at).astimezone(tz)
            if local_start.date() != payload.exception_date:
                continue
            if payload.is_closed:
                affected.append(self._to_affected_summary(b))
            else:
                assert payload.start_time is not None and payload.end_time is not None
                exc_start = local_time_to_utc(
                    payload.exception_date, payload.start_time, tz, fold=0
                )
                exc_end = local_time_to_utc(payload.exception_date, payload.end_time, tz, fold=1)
                if _ensure_utc(b.start_at) < exc_start or _ensure_utc(b.blocked_end_at) > exc_end:
                    affected.append(self._to_affected_summary(b))

        raise_if_affected_bookings_unconfirmed(
            affected,
            acknowledge=payload.acknowledge_affected_bookings,
            reason="Schedule exception impacts existing active future bookings. "
            "Existing bookings will not be cancelled automatically; confirm acknowledgement.",
        )

        exc = ScheduleException(
            shop_id=shop_id,
            staff_profile_id=payload.staff_profile_id,
            exception_date=payload.exception_date,
            exception_type=payload.exception_type.value,
            is_closed=payload.is_closed,
            start_time=payload.start_time,
            end_time=payload.end_time,
            reason=payload.reason.strip() if payload.reason else None,
            created_by=created_by,
        )
        self.db.add(exc)
        self.db.commit()
        self.db.refresh(exc)
        return ScheduleExceptionResponse(
            id=exc.id,
            shop_id=exc.shop_id,
            staff_profile_id=exc.staff_profile_id,
            exception_date=exc.exception_date,
            exception_type=exc.exception_type,
            is_closed=exc.is_closed,
            start_time=exc.start_time,
            end_time=exc.end_time,
            reason=exc.reason,
            affected_bookings=affected,
        )

    def get_staff_day_availability(
        self,
        shop_id: UUID,
        staff_profile_id: UUID,
        target_date: date,
        *,
        now: datetime | None = None,
    ) -> StaffDayAvailabilityResponse:
        """Compute timezone-aware availability for a staff member on a shop-local date.

        Precedence:
        1. Past date in shop timezone -> closed (empty windows).
        2. Shop-level ScheduleException closed (e.g. public holiday) -> closed.
        3. Staff-level ScheduleException -> overrides staff weekly hours.
        4. Staff-level WorkingHour -> overrides shop weekly hours.
        5. Shop-level ScheduleException (open override) -> overrides shop weekly hours.
        6. Shop-level WorkingHour -> default fallback.
        Then subtract staff recurring Breaks and approved shop/staff TimeOff intervals.
        """
        shop = self._get_shop(shop_id)
        self._get_staff(shop_id, staff_profile_id)
        tz = self._get_zoneinfo(shop.timezone)
        ref_now = _ensure_utc(now or utc_now())
        today_local = ref_now.astimezone(tz).date()

        if target_date < today_local:
            return StaffDayAvailabilityResponse(
                shop_id=shop.id,
                staff_profile_id=staff_profile_id,
                date=target_date,
                shop_timezone=shop.timezone,
                is_closed=True,
                source="past_date",
                windows=[],
            )

        shop_exc = self.db.scalar(
            select(ScheduleException)
            .where(
                ScheduleException.shop_id == shop_id,
                ScheduleException.staff_profile_id.is_(None),
                ScheduleException.exception_date == target_date,
            )
            .order_by(ScheduleException.created_at.desc())
        )
        if shop_exc is not None and shop_exc.is_closed:
            return StaffDayAvailabilityResponse(
                shop_id=shop.id,
                staff_profile_id=staff_profile_id,
                date=target_date,
                shop_timezone=shop.timezone,
                is_closed=True,
                source="shop_exception_closed",
                windows=[],
            )

        staff_exc = self.db.scalar(
            select(ScheduleException)
            .where(
                ScheduleException.shop_id == shop_id,
                ScheduleException.staff_profile_id == staff_profile_id,
                ScheduleException.exception_date == target_date,
            )
            .order_by(ScheduleException.created_at.desc())
        )

        day_of_week = target_date.weekday()
        staff_wh = self.db.scalar(
            select(WorkingHour).where(
                WorkingHour.shop_id == shop_id,
                WorkingHour.staff_profile_id == staff_profile_id,
                WorkingHour.day_of_week == day_of_week,
            )
        )
        shop_wh = self.db.scalar(
            select(WorkingHour).where(
                WorkingHour.shop_id == shop_id,
                WorkingHour.staff_profile_id.is_(None),
                WorkingHour.day_of_week == day_of_week,
            )
        )

        source: str
        start_t: time | None = None
        end_t: time | None = None

        if staff_exc is not None:
            if staff_exc.is_closed:
                return StaffDayAvailabilityResponse(
                    shop_id=shop.id,
                    staff_profile_id=staff_profile_id,
                    date=target_date,
                    shop_timezone=shop.timezone,
                    is_closed=True,
                    source="staff_exception_closed",
                    windows=[],
                )
            source = "staff_exception"
            start_t, end_t = staff_exc.start_time, staff_exc.end_time
        elif staff_wh is not None:
            if staff_wh.is_closed:
                return StaffDayAvailabilityResponse(
                    shop_id=shop.id,
                    staff_profile_id=staff_profile_id,
                    date=target_date,
                    shop_timezone=shop.timezone,
                    is_closed=True,
                    source="staff_working_hour_closed",
                    windows=[],
                )
            source = "staff_working_hour"
            start_t, end_t = staff_wh.start_time, staff_wh.end_time
        elif shop_exc is not None:
            source = "shop_exception"
            start_t, end_t = shop_exc.start_time, shop_exc.end_time
        elif shop_wh is not None and not shop_wh.is_closed:
            source = "shop_working_hour"
            start_t, end_t = shop_wh.start_time, shop_wh.end_time
        else:
            return StaffDayAvailabilityResponse(
                shop_id=shop.id,
                staff_profile_id=staff_profile_id,
                date=target_date,
                shop_timezone=shop.timezone,
                is_closed=True,
                source="closed_or_unconfigured",
                windows=[],
            )

        assert start_t is not None and end_t is not None
        base_start = local_time_to_utc(target_date, start_t, tz, fold=0)
        base_end = local_time_to_utc(target_date, end_t, tz, fold=1)
        if base_end <= base_start:
            return StaffDayAvailabilityResponse(
                shop_id=shop.id,
                staff_profile_id=staff_profile_id,
                date=target_date,
                shop_timezone=shop.timezone,
                is_closed=True,
                source=source,
                windows=[],
            )

        blocked: list[tuple[datetime, datetime]] = []

        # Staff recurring breaks
        breaks = self.db.scalars(
            select(Break).where(
                Break.shop_id == shop_id,
                Break.staff_profile_id == staff_profile_id,
                Break.day_of_week == day_of_week,
            )
        ).all()
        for brk in breaks:
            b_start = local_time_to_utc(target_date, brk.start_time, tz, fold=0)
            b_end = local_time_to_utc(target_date, brk.end_time, tz, fold=1)
            blocked.append((b_start, b_end))

        # Approved shop-wide or staff-specific time-off overlapping [base_start, base_end]
        time_offs = self.db.scalars(
            select(TimeOff).where(
                TimeOff.shop_id == shop_id,
                TimeOff.status == "approved",
                TimeOff.start_at < base_end,
                TimeOff.end_at > base_start,
                (
                    (TimeOff.staff_profile_id == staff_profile_id)
                    | (TimeOff.staff_profile_id.is_(None))
                ),
            )
        ).all()
        for to in time_offs:
            blocked.append((_ensure_utc(to.start_at), _ensure_utc(to.end_at)))

        # If target_date == today_local, trim any past portion before ref_now
        if target_date == today_local and ref_now > base_start:
            blocked.append((base_start, ref_now))

        windows_utc = subtract_intervals([(base_start, base_end)], blocked)
        return StaffDayAvailabilityResponse(
            shop_id=shop.id,
            staff_profile_id=staff_profile_id,
            date=target_date,
            shop_timezone=shop.timezone,
            is_closed=len(windows_utc) == 0,
            source=source,
            windows=[
                AvailabilityWindow(
                    start_at_utc=ws,
                    end_at_utc=we,
                    local_start=ws.astimezone(tz),
                    local_end=we.astimezone(tz),
                )
                for ws, we in windows_utc
            ],
        )
