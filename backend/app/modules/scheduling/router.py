"""FastAPI router for Phase 05 working hours, breaks, time-off, exceptions, and availability."""

from __future__ import annotations

from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.db.session import get_db_session
from app.modules.identity.dependencies import AuthContext, get_auth_context, require_shop_membership
from app.modules.scheduling.schemas import (
    BreakCreateRequest,
    BreakResponse,
    ScheduleExceptionCreateRequest,
    ScheduleExceptionResponse,
    StaffDayAvailabilityResponse,
    TimeOffCreateRequest,
    TimeOffResponse,
    WorkingHoursUpsertRequest,
    WorkingHoursUpsertResponse,
)
from app.modules.scheduling.service import SchedulingService
from app.modules.shops.models import ShopMembership
from app.modules.shops.permissions import ShopPermission, assert_shop_permission

scheduling_router = APIRouter(prefix="/shops/{shop_id}", tags=["scheduling"])


def get_scheduling_service(
    db: Annotated[Session, Depends(get_db_session)],
) -> SchedulingService:
    return SchedulingService(db=db)


@scheduling_router.put(
    "/working-hours",
    response_model=WorkingHoursUpsertResponse,
    summary="Upsert weekly working hours for a shop or a specific staff member",
)
def upsert_working_hours(
    shop_id: UUID,
    payload: WorkingHoursUpsertRequest,
    membership: Annotated[ShopMembership, Depends(require_shop_membership())],
    scheduling: Annotated[SchedulingService, Depends(get_scheduling_service)],
) -> WorkingHoursUpsertResponse:
    assert_shop_permission(membership.role, ShopPermission.SCHEDULE_MANAGE_ANY)
    return scheduling.upsert_working_hours(shop_id, payload)


@scheduling_router.post(
    "/breaks",
    status_code=status.HTTP_201_CREATED,
    response_model=BreakResponse,
    summary="Create a recurring daily break for a staff member",
)
def create_break(
    shop_id: UUID,
    payload: BreakCreateRequest,
    membership: Annotated[ShopMembership, Depends(require_shop_membership())],
    scheduling: Annotated[SchedulingService, Depends(get_scheduling_service)],
) -> BreakResponse:
    assert_shop_permission(membership.role, ShopPermission.SCHEDULE_MANAGE_ANY)
    return scheduling.create_break(shop_id, payload)


@scheduling_router.post(
    "/time-off",
    status_code=status.HTTP_201_CREATED,
    response_model=TimeOffResponse,
    summary="Create a UTC time-off block for a shop or staff member",
)
def create_time_off(
    shop_id: UUID,
    payload: TimeOffCreateRequest,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    membership: Annotated[ShopMembership, Depends(require_shop_membership())],
    scheduling: Annotated[SchedulingService, Depends(get_scheduling_service)],
) -> TimeOffResponse:
    assert_shop_permission(membership.role, ShopPermission.SCHEDULE_MANAGE_ANY)
    return scheduling.create_time_off(shop_id, auth.user.id, payload)


@scheduling_router.post(
    "/schedule-exceptions",
    status_code=status.HTTP_201_CREATED,
    response_model=ScheduleExceptionResponse,
    summary="Create a public holiday or one-off date schedule exception",
)
def create_schedule_exception(
    shop_id: UUID,
    payload: ScheduleExceptionCreateRequest,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    membership: Annotated[ShopMembership, Depends(require_shop_membership())],
    scheduling: Annotated[SchedulingService, Depends(get_scheduling_service)],
) -> ScheduleExceptionResponse:
    assert_shop_permission(membership.role, ShopPermission.SCHEDULE_MANAGE_ANY)
    return scheduling.create_schedule_exception(shop_id, auth.user.id, payload)


@scheduling_router.get(
    "/staff/{staff_profile_id}/availability",
    response_model=StaffDayAvailabilityResponse,
    summary="Compute timezone-aware availability windows for a staff member on a local date",
)
def get_staff_day_availability(
    shop_id: UUID,
    staff_profile_id: UUID,
    scheduling: Annotated[SchedulingService, Depends(get_scheduling_service)],
    target_date: Annotated[date, Query(alias="date")],
) -> StaffDayAvailabilityResponse:
    return scheduling.get_staff_day_availability(shop_id, staff_profile_id, target_date)
