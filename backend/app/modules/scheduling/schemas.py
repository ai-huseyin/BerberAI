"""Pydantic schemas for Phase 05 working hours, breaks, time-off, exceptions, and availability."""

from __future__ import annotations

from datetime import date, datetime, time
from enum import StrEnum
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

from app.modules.services.schemas import AffectedBookingSummary


class ScheduleExceptionType(StrEnum):
    """Supported date-specific schedule exception types."""

    PUBLIC_HOLIDAY = "public_holiday"
    ONE_OFF_OVERRIDE = "one_off_override"
    ONE_OFF_CLOSED = "one_off_closed"


class TimeOffStatus(StrEnum):
    """Time-off approval statuses."""

    APPROVED = "approved"
    PENDING = "pending"
    CANCELLED = "cancelled"


class WorkingHourUpsertItem(BaseModel):
    """Single weekday working-hour entry (0=Monday .. 6=Sunday)."""

    day_of_week: int = Field(ge=0, le=6)
    start_time: time
    end_time: time
    is_closed: bool = False

    @model_validator(mode="after")
    def validate_times(self) -> WorkingHourUpsertItem:
        if not self.is_closed and self.end_time <= self.start_time:
            raise ValueError("end_time must be after start_time when not closed.")
        return self


class WorkingHoursUpsertRequest(BaseModel):
    """Batch upsert working hours for a shop or a specific staff member."""

    staff_profile_id: UUID | None = None
    hours: list[WorkingHourUpsertItem] = Field(min_length=1, max_length=7)
    acknowledge_affected_bookings: bool = False


class WorkingHourResponse(BaseModel):
    """Stored working-hour record."""

    id: UUID
    shop_id: UUID
    staff_profile_id: UUID | None
    day_of_week: int
    start_time: time
    end_time: time
    is_closed: bool


class WorkingHoursUpsertResponse(BaseModel):
    """Result of upserting working hours, including any impacted active bookings."""

    items: list[WorkingHourResponse]
    affected_bookings: list[AffectedBookingSummary] = Field(default_factory=list)


class BreakCreateRequest(BaseModel):
    """Create a recurring daily break for a staff member."""

    staff_profile_id: UUID
    day_of_week: int = Field(ge=0, le=6)
    start_time: time
    end_time: time
    label: str = Field(default="Mola", min_length=1, max_length=80)
    acknowledge_affected_bookings: bool = False

    @model_validator(mode="after")
    def validate_times(self) -> BreakCreateRequest:
        if self.end_time <= self.start_time:
            raise ValueError("Break end_time must be after start_time.")
        return self


class BreakResponse(BaseModel):
    """Recurring break record."""

    id: UUID
    shop_id: UUID
    staff_profile_id: UUID
    day_of_week: int
    start_time: time
    end_time: time
    label: str
    affected_bookings: list[AffectedBookingSummary] = Field(default_factory=list)


class TimeOffCreateRequest(BaseModel):
    """Create a UTC time-off / holiday block for a shop or staff member."""

    staff_profile_id: UUID | None = None
    start_at: datetime
    end_at: datetime
    reason: str | None = Field(default=None, max_length=200)
    status: TimeOffStatus = TimeOffStatus.APPROVED
    acknowledge_affected_bookings: bool = False

    @model_validator(mode="after")
    def validate_range(self) -> TimeOffCreateRequest:
        if self.start_at.tzinfo is None or self.end_at.tzinfo is None:
            raise ValueError("start_at and end_at must be timezone-aware datetimes.")
        if self.end_at <= self.start_at:
            raise ValueError("end_at must be after start_at.")
        return self


class TimeOffResponse(BaseModel):
    """Time-off record."""

    id: UUID
    shop_id: UUID
    staff_profile_id: UUID | None
    start_at: datetime
    end_at: datetime
    reason: str | None
    status: str
    affected_bookings: list[AffectedBookingSummary] = Field(default_factory=list)


class ScheduleExceptionCreateRequest(BaseModel):
    """Create a public holiday or one-off date schedule exception."""

    staff_profile_id: UUID | None = None
    exception_date: date
    exception_type: ScheduleExceptionType
    is_closed: bool = False
    start_time: time | None = None
    end_time: time | None = None
    reason: str | None = Field(default=None, max_length=200)
    acknowledge_affected_bookings: bool = False

    @model_validator(mode="after")
    def validate_hours(self) -> ScheduleExceptionCreateRequest:
        if not self.is_closed:
            if self.start_time is None or self.end_time is None:
                raise ValueError("start_time and end_time are required when is_closed is False.")
            if self.end_time <= self.start_time:
                raise ValueError("end_time must be after start_time.")
        return self


class ScheduleExceptionResponse(BaseModel):
    """Schedule exception record."""

    id: UUID
    shop_id: UUID
    staff_profile_id: UUID | None
    exception_date: date
    exception_type: str
    is_closed: bool
    start_time: time | None
    end_time: time | None
    reason: str | None
    affected_bookings: list[AffectedBookingSummary] = Field(default_factory=list)


class AvailabilityWindow(BaseModel):
    """Timezone-aware availability window in both UTC and shop local time."""

    start_at_utc: datetime
    end_at_utc: datetime
    local_start: datetime
    local_end: datetime


class StaffDayAvailabilityResponse(BaseModel):
    """Computed availability for a staff member on a given shop-local date."""

    shop_id: UUID
    staff_profile_id: UUID
    date: date
    shop_timezone: str
    is_closed: bool
    source: str
    windows: list[AvailabilityWindow]
