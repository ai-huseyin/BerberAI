"""FastAPI router for Phase 05 service catalog, staff-service mapping, and combinations."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.db.session import get_db_session
from app.modules.identity.dependencies import require_shop_membership
from app.modules.services.schemas import (
    AffectedBookingSummary,
    BookingSnapshotPreview,
    CombinationQuoteRequest,
    ServiceCombinationCreateRequest,
    ServiceCombinationResponse,
    ServiceCreateRequest,
    ServiceResponse,
    ServiceUpdateRequest,
    StaffServiceAssignRequest,
    StaffServiceResponse,
)
from app.modules.services.service import CatalogService
from app.modules.shops.models import ShopMembership
from app.modules.shops.permissions import ShopPermission, assert_shop_permission

services_router = APIRouter(prefix="/shops/{shop_id}", tags=["services"])


def get_catalog_service(
    db: Annotated[Session, Depends(get_db_session)],
) -> CatalogService:
    return CatalogService(db=db)


@services_router.post(
    "/services",
    status_code=status.HTTP_201_CREATED,
    response_model=ServiceResponse,
    summary="Create a service in a shop catalog",
)
def create_service(
    shop_id: UUID,
    payload: ServiceCreateRequest,
    membership: Annotated[ShopMembership, Depends(require_shop_membership())],
    catalog: Annotated[CatalogService, Depends(get_catalog_service)],
) -> ServiceResponse:
    assert_shop_permission(membership.role, ShopPermission.SERVICE_MANAGE)
    return catalog.create_service(shop_id, payload)


@services_router.get(
    "/services",
    response_model=list[ServiceResponse],
    summary="List services for a shop",
)
def list_services(
    shop_id: UUID,
    catalog: Annotated[CatalogService, Depends(get_catalog_service)],
    category: str | None = Query(default=None),
    include_inactive: bool = Query(default=False),
) -> list[ServiceResponse]:
    return catalog.list_services(shop_id, category=category, include_inactive=include_inactive)


@services_router.patch(
    "/services/{service_id}",
    response_model=ServiceResponse,
    summary="Update a service (requires acknowledgement if active bookings are impacted)",
)
def update_service(
    shop_id: UUID,
    service_id: UUID,
    payload: ServiceUpdateRequest,
    membership: Annotated[ShopMembership, Depends(require_shop_membership())],
    catalog: Annotated[CatalogService, Depends(get_catalog_service)],
) -> ServiceResponse:
    assert_shop_permission(membership.role, ShopPermission.SERVICE_MANAGE)
    return catalog.update_service(shop_id, service_id, payload)


@services_router.delete(
    "/services/{service_id}",
    response_model=list[AffectedBookingSummary],
    summary="Soft-delete a service (returns any impacted active bookings)",
)
def delete_service(
    shop_id: UUID,
    service_id: UUID,
    membership: Annotated[ShopMembership, Depends(require_shop_membership())],
    catalog: Annotated[CatalogService, Depends(get_catalog_service)],
    acknowledge_affected_bookings: bool = Query(default=False),
) -> list[AffectedBookingSummary]:
    assert_shop_permission(membership.role, ShopPermission.SERVICE_MANAGE)
    return catalog.delete_service(
        shop_id,
        service_id,
        acknowledge_affected_bookings=acknowledge_affected_bookings,
    )


@services_router.put(
    "/staff/{staff_profile_id}/services",
    response_model=StaffServiceResponse,
    summary="Assign or update a staff-service skill with optional duration/price override",
)
def upsert_staff_service(
    shop_id: UUID,
    staff_profile_id: UUID,
    payload: StaffServiceAssignRequest,
    membership: Annotated[ShopMembership, Depends(require_shop_membership())],
    catalog: Annotated[CatalogService, Depends(get_catalog_service)],
) -> StaffServiceResponse:
    assert_shop_permission(membership.role, ShopPermission.SERVICE_MANAGE)
    return catalog.upsert_staff_service(shop_id, staff_profile_id, payload)


@services_router.get(
    "/staff/{staff_profile_id}/services",
    response_model=list[StaffServiceResponse],
    summary="List services assigned to a staff member",
)
def list_staff_services(
    shop_id: UUID,
    staff_profile_id: UUID,
    catalog: Annotated[CatalogService, Depends(get_catalog_service)],
    include_inactive: bool = Query(default=False),
) -> list[StaffServiceResponse]:
    return catalog.list_staff_services(shop_id, staff_profile_id, include_inactive=include_inactive)


@services_router.post(
    "/service-combinations",
    status_code=status.HTTP_201_CREATED,
    response_model=ServiceCombinationResponse,
    summary="Create a named service combination with ordered and parallel steps",
)
def create_service_combination(
    shop_id: UUID,
    payload: ServiceCombinationCreateRequest,
    membership: Annotated[ShopMembership, Depends(require_shop_membership())],
    catalog: Annotated[CatalogService, Depends(get_catalog_service)],
) -> ServiceCombinationResponse:
    assert_shop_permission(membership.role, ShopPermission.SERVICE_MANAGE)
    return catalog.create_combination(shop_id, payload)


@services_router.get(
    "/service-combinations",
    response_model=list[ServiceCombinationResponse],
    summary="List service combinations for a shop",
)
def list_service_combinations(
    shop_id: UUID,
    catalog: Annotated[CatalogService, Depends(get_catalog_service)],
    include_inactive: bool = Query(default=False),
) -> list[ServiceCombinationResponse]:
    return catalog.list_combinations(shop_id, include_inactive=include_inactive)


@services_router.post(
    "/service-combinations/quote",
    response_model=BookingSnapshotPreview,
    summary="Compute authoritative duration, price, and booking snapshot preview",
)
def quote_service_combination(
    shop_id: UUID,
    payload: CombinationQuoteRequest,
    catalog: Annotated[CatalogService, Depends(get_catalog_service)],
) -> BookingSnapshotPreview:
    return catalog.quote_combination(shop_id, payload)
