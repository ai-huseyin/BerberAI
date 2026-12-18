"""Business logic for Phase 05 service catalog, staff-service mapping, and combinations."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.api_standards import AppAPIError, ErrorDetail
from app.db.base import utc_now
from app.modules.bookings.models import Booking, BookingItem
from app.modules.services.models import (
    Service,
    ServiceCombination,
    ServiceCombinationItem,
    StaffService,
)
from app.modules.services.schemas import (
    AffectedBookingSummary,
    BookingSnapshotItemPreview,
    BookingSnapshotPreview,
    CombinationItemInput,
    CombinationQuoteRequest,
    ServiceCombinationCreateRequest,
    ServiceCombinationItemResponse,
    ServiceCombinationResponse,
    ServiceCreateRequest,
    ServiceResponse,
    ServiceUpdateRequest,
    StaffServiceAssignRequest,
    StaffServiceResponse,
)
from app.modules.shops.models import Shop, StaffProfile

ACTIVE_BOOKING_STATUSES = ("pending", "confirmed")


def raise_if_affected_bookings_unconfirmed(
    affected: list[AffectedBookingSummary],
    *,
    acknowledge: bool,
    reason: str,
) -> None:
    """Require explicit shop acknowledgement when active future bookings are impacted."""
    if not affected or acknowledge:
        return
    raise AppAPIError(
        status_code=status.HTTP_409_CONFLICT,
        code="AFFECTED_BOOKINGS_CONFIRMATION_REQUIRED",
        message=reason,
        details=[
            ErrorDetail(
                field="affected_bookings",
                reason=(
                    f"booking_id={item.booking_id},"
                    f"status={item.status},"
                    f"start_at={item.start_at.isoformat()}"
                ),
            )
            for item in affected
        ],
    )


def compute_combination_totals(
    steps: list[tuple[int, int | None, int, int, Decimal]],
) -> tuple[int, int, Decimal]:
    """Compute total duration, buffer, and price for ordered/parallel service steps.

    Each tuple is: (sequence_order, parallel_group, duration_minutes, buffer_minutes, price_amount).
    Sequential items (parallel_group is None) add their duration.
    Items sharing the same non-null parallel_group run concurrently and contribute max(duration).
    """
    ordered = sorted(steps, key=lambda s: s[0])
    total_duration = 0
    seen_groups: dict[int, int] = {}
    max_buffer = 0
    total_price = Decimal("0.00")

    for _seq, parallel_group, duration, buffer_mins, price in ordered:
        total_price += price
        if buffer_mins > max_buffer:
            max_buffer = buffer_mins
        if parallel_group is None:
            total_duration += duration
        else:
            prev = seen_groups.get(parallel_group, 0)
            if duration > prev:
                seen_groups[parallel_group] = duration

    total_duration += sum(seen_groups.values())
    return total_duration, max_buffer, total_price.quantize(Decimal("0.01"))


class CatalogService:
    """Authoritative service catalog, staff-skill, combination, and snapshot service."""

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

    def _get_service(self, shop_id: UUID, service_id: UUID) -> Service:
        svc = self.db.scalar(
            select(Service).where(
                Service.id == service_id,
                Service.shop_id == shop_id,
                Service.deleted_at.is_(None),
            )
        )
        if svc is None:
            raise AppAPIError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="SERVICE_NOT_FOUND",
                message="Service not found in this shop.",
            )
        return svc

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

    def _find_affected_bookings_for_service(
        self,
        shop_id: UUID,
        service_id: UUID,
        *,
        staff_profile_id: UUID | None = None,
        now: datetime | None = None,
    ) -> list[AffectedBookingSummary]:
        ref_now = now or utc_now()
        stmt = (
            select(Booking)
            .join(BookingItem, BookingItem.booking_id == Booking.id)
            .where(
                Booking.shop_id == shop_id,
                Booking.status.in_(ACTIVE_BOOKING_STATUSES),
                Booking.start_at >= ref_now,
                BookingItem.service_id == service_id,
            )
            .order_by(Booking.start_at.asc())
        )
        if staff_profile_id is not None:
            stmt = stmt.where(Booking.staff_profile_id == staff_profile_id)
        rows = self.db.scalars(stmt).unique().all()
        return [
            AffectedBookingSummary(
                booking_id=b.id,
                staff_profile_id=b.staff_profile_id,
                status=b.status,
                start_at=b.start_at,
                end_at=b.end_at,
            )
            for b in rows
        ]

    @staticmethod
    def _to_service_response(
        svc: Service,
        affected: list[AffectedBookingSummary] | None = None,
    ) -> ServiceResponse:
        return ServiceResponse(
            id=svc.id,
            shop_id=svc.shop_id,
            name=svc.name,
            description=svc.description,
            category=svc.category,
            duration_minutes=svc.duration_minutes,
            buffer_minutes=svc.buffer_minutes,
            price_amount=svc.price_amount,
            currency=svc.currency,
            is_active=svc.is_active,
            sort_order=svc.sort_order,
            created_at=svc.created_at,
            updated_at=svc.updated_at,
            affected_bookings=affected or [],
        )

    def create_service(self, shop_id: UUID, payload: ServiceCreateRequest) -> ServiceResponse:
        self._get_shop(shop_id)
        svc = Service(
            shop_id=shop_id,
            name=payload.name.strip(),
            description=payload.description.strip() if payload.description else None,
            category=payload.category.value,
            duration_minutes=payload.duration_minutes,
            buffer_minutes=payload.buffer_minutes,
            price_amount=payload.price_amount,
            currency=payload.currency,
            is_active=payload.is_active,
            sort_order=payload.sort_order,
        )
        self.db.add(svc)
        self.db.commit()
        self.db.refresh(svc)
        return self._to_service_response(svc)

    def list_services(
        self,
        shop_id: UUID,
        *,
        category: str | None = None,
        include_inactive: bool = False,
    ) -> list[ServiceResponse]:
        self._get_shop(shop_id)
        stmt = select(Service).where(Service.shop_id == shop_id, Service.deleted_at.is_(None))
        if not include_inactive:
            stmt = stmt.where(Service.is_active.is_(True))
        if category:
            stmt = stmt.where(Service.category == category)
        stmt = stmt.order_by(Service.sort_order.asc(), Service.name.asc())
        return [self._to_service_response(s) for s in self.db.scalars(stmt).all()]

    def update_service(
        self,
        shop_id: UUID,
        service_id: UUID,
        payload: ServiceUpdateRequest,
    ) -> ServiceResponse:
        svc = self._get_service(shop_id, service_id)
        will_impact = any(
            v is not None
            for v in (
                payload.duration_minutes,
                payload.buffer_minutes,
                payload.price_amount,
                payload.is_active,
            )
        )
        affected: list[AffectedBookingSummary] = []
        if will_impact:
            affected = self._find_affected_bookings_for_service(shop_id, service_id)
            raise_if_affected_bookings_unconfirmed(
                affected,
                acknowledge=payload.acknowledge_affected_bookings,
                reason="Service update impacts existing active future bookings. "
                "Existing bookings will not be cancelled automatically; confirm acknowledgement.",
            )

        if payload.name is not None:
            svc.name = payload.name.strip()
        if payload.description is not None:
            svc.description = payload.description.strip() or None
        if payload.category is not None:
            svc.category = payload.category.value
        if payload.duration_minutes is not None:
            svc.duration_minutes = payload.duration_minutes
        if payload.buffer_minutes is not None:
            svc.buffer_minutes = payload.buffer_minutes
        if payload.price_amount is not None:
            svc.price_amount = payload.price_amount
        if payload.currency is not None:
            svc.currency = payload.currency
        if payload.is_active is not None:
            svc.is_active = payload.is_active
        if payload.sort_order is not None:
            svc.sort_order = payload.sort_order

        self.db.commit()
        self.db.refresh(svc)
        return self._to_service_response(svc, affected=affected)

    def delete_service(
        self,
        shop_id: UUID,
        service_id: UUID,
        *,
        acknowledge_affected_bookings: bool = False,
    ) -> list[AffectedBookingSummary]:
        svc = self._get_service(shop_id, service_id)
        affected = self._find_affected_bookings_for_service(shop_id, service_id)
        raise_if_affected_bookings_unconfirmed(
            affected,
            acknowledge=acknowledge_affected_bookings,
            reason="Deactivating/deleting this service impacts existing active future bookings.",
        )
        svc.is_active = False
        svc.deleted_at = utc_now()
        self.db.commit()
        return affected

    def upsert_staff_service(
        self,
        shop_id: UUID,
        staff_profile_id: UUID,
        payload: StaffServiceAssignRequest,
    ) -> StaffServiceResponse:
        self._get_shop(shop_id)
        self._get_staff(shop_id, staff_profile_id)
        svc = self._get_service(shop_id, payload.service_id)

        affected = self._find_affected_bookings_for_service(
            shop_id, payload.service_id, staff_profile_id=staff_profile_id
        )
        raise_if_affected_bookings_unconfirmed(
            affected,
            acknowledge=payload.acknowledge_affected_bookings,
            reason="Updating staff-service assignment impacts existing active future bookings.",
        )

        mapping = self.db.scalar(
            select(StaffService).where(
                StaffService.shop_id == shop_id,
                StaffService.staff_profile_id == staff_profile_id,
                StaffService.service_id == payload.service_id,
            )
        )
        if mapping is None:
            mapping = StaffService(
                shop_id=shop_id,
                staff_profile_id=staff_profile_id,
                service_id=payload.service_id,
                custom_duration_minutes=payload.custom_duration_minutes,
                custom_price_amount=payload.custom_price_amount,
                currency=payload.currency or svc.currency,
                is_active=payload.is_active,
            )
            self.db.add(mapping)
        else:
            mapping.custom_duration_minutes = payload.custom_duration_minutes
            mapping.custom_price_amount = payload.custom_price_amount
            if payload.currency is not None:
                mapping.currency = payload.currency
            mapping.is_active = payload.is_active

        self.db.commit()
        self.db.refresh(mapping)
        return self._to_staff_service_response(mapping, svc, affected=affected)

    def list_staff_services(
        self,
        shop_id: UUID,
        staff_profile_id: UUID,
        *,
        include_inactive: bool = False,
    ) -> list[StaffServiceResponse]:
        self._get_shop(shop_id)
        self._get_staff(shop_id, staff_profile_id)
        stmt = (
            select(StaffService, Service)
            .join(Service, Service.id == StaffService.service_id)
            .where(
                StaffService.shop_id == shop_id,
                StaffService.staff_profile_id == staff_profile_id,
                Service.deleted_at.is_(None),
            )
        )
        if not include_inactive:
            stmt = stmt.where(StaffService.is_active.is_(True), Service.is_active.is_(True))
        stmt = stmt.order_by(Service.sort_order.asc(), Service.name.asc())
        rows = self.db.execute(stmt).all()
        return [self._to_staff_service_response(mapping, svc) for mapping, svc in rows]

    @staticmethod
    def _to_staff_service_response(
        mapping: StaffService,
        svc: Service,
        affected: list[AffectedBookingSummary] | None = None,
    ) -> StaffServiceResponse:
        return StaffServiceResponse(
            id=mapping.id,
            shop_id=mapping.shop_id,
            staff_profile_id=mapping.staff_profile_id,
            service_id=svc.id,
            service_name=svc.name,
            effective_duration_minutes=(
                mapping.custom_duration_minutes
                if mapping.custom_duration_minutes is not None
                else svc.duration_minutes
            ),
            effective_price_amount=(
                mapping.custom_price_amount
                if mapping.custom_price_amount is not None
                else svc.price_amount
            ),
            custom_duration_minutes=mapping.custom_duration_minutes,
            custom_price_amount=mapping.custom_price_amount,
            currency=mapping.currency or svc.currency,
            is_active=mapping.is_active,
            affected_bookings=affected or [],
        )

    def create_combination(
        self,
        shop_id: UUID,
        payload: ServiceCombinationCreateRequest,
    ) -> ServiceCombinationResponse:
        self._get_shop(shop_id)
        seen_service_ids: set[UUID] = set()
        resolved_services: dict[UUID, Service] = {}
        for item in payload.items:
            if item.service_id in seen_service_ids:
                raise AppAPIError(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    code="DUPLICATE_COMBINATION_SERVICE",
                    message="Each service may appear at most once in a combination.",
                )
            seen_service_ids.add(item.service_id)
            resolved_services[item.service_id] = self._get_service(shop_id, item.service_id)

        combo = ServiceCombination(
            shop_id=shop_id,
            name=payload.name.strip(),
            description=payload.description.strip() if payload.description else None,
            is_active=payload.is_active,
            sort_order=payload.sort_order,
        )
        self.db.add(combo)
        self.db.flush()

        for item in payload.items:
            self.db.add(
                ServiceCombinationItem(
                    shop_id=shop_id,
                    combination_id=combo.id,
                    service_id=item.service_id,
                    sequence_order=item.sequence_order,
                    parallel_group=item.parallel_group,
                )
            )
        self.db.commit()
        self.db.refresh(combo)
        return self._build_combination_response(combo)

    def list_combinations(
        self, shop_id: UUID, *, include_inactive: bool = False
    ) -> list[ServiceCombinationResponse]:
        self._get_shop(shop_id)
        stmt = select(ServiceCombination).where(
            ServiceCombination.shop_id == shop_id,
            ServiceCombination.deleted_at.is_(None),
        )
        if not include_inactive:
            stmt = stmt.where(ServiceCombination.is_active.is_(True))
        stmt = stmt.order_by(ServiceCombination.sort_order.asc(), ServiceCombination.name.asc())
        combos = self.db.scalars(stmt).all()
        return [self._build_combination_response(c) for c in combos]

    def _build_combination_response(
        self,
        combo: ServiceCombination,
        *,
        staff_profile_id: UUID | None = None,
    ) -> ServiceCombinationResponse:
        rows = self.db.execute(
            select(ServiceCombinationItem, Service)
            .join(Service, Service.id == ServiceCombinationItem.service_id)
            .where(ServiceCombinationItem.combination_id == combo.id)
            .order_by(ServiceCombinationItem.sequence_order.asc())
        ).all()
        inputs = [
            CombinationItemInput(
                service_id=item.service_id,
                sequence_order=item.sequence_order,
                parallel_group=item.parallel_group,
            )
            for item, _svc in rows
        ]
        snapshot = self.build_booking_snapshot(
            combo.shop_id,
            staff_profile_id=staff_profile_id,
            items=inputs,
        )
        resp_items = [
            ServiceCombinationItemResponse(
                service_id=snap_item.service_id,
                service_name=snap_item.service_name_snapshot,
                sequence_order=snap_item.sort_order,
                parallel_group=snap_item.parallel_group,
                effective_duration_minutes=snap_item.duration_minutes_snapshot,
                buffer_minutes=next(
                    svc.buffer_minutes for _i, svc in rows if svc.id == snap_item.service_id
                ),
                effective_price_amount=snap_item.unit_price_snapshot,
                currency=snap_item.currency,
            )
            for snap_item in snapshot.items
        ]
        return ServiceCombinationResponse(
            id=combo.id,
            shop_id=combo.shop_id,
            name=combo.name,
            description=combo.description,
            is_active=combo.is_active,
            sort_order=combo.sort_order,
            total_duration_minutes=snapshot.total_service_minutes,
            total_buffer_minutes=snapshot.buffer_minutes,
            total_price_amount=snapshot.subtotal_amount,
            currency=snapshot.currency,
            items=resp_items,
        )

    def quote_combination(
        self,
        shop_id: UUID,
        payload: CombinationQuoteRequest,
    ) -> BookingSnapshotPreview:
        if payload.combination_id is not None:
            combo = self.db.scalar(
                select(ServiceCombination).where(
                    ServiceCombination.id == payload.combination_id,
                    ServiceCombination.shop_id == shop_id,
                    ServiceCombination.deleted_at.is_(None),
                )
            )
            if combo is None:
                raise AppAPIError(
                    status_code=status.HTTP_404_NOT_FOUND,
                    code="COMBINATION_NOT_FOUND",
                    message="Service combination not found.",
                )
            combo_items = self.db.scalars(
                select(ServiceCombinationItem)
                .where(ServiceCombinationItem.combination_id == combo.id)
                .order_by(ServiceCombinationItem.sequence_order.asc())
            ).all()
            items = [
                CombinationItemInput(
                    service_id=ci.service_id,
                    sequence_order=ci.sequence_order,
                    parallel_group=ci.parallel_group,
                )
                for ci in combo_items
            ]
        else:
            items = list(payload.items or [])

        return self.build_booking_snapshot(
            shop_id=shop_id,
            staff_profile_id=payload.staff_profile_id,
            items=items,
            require_active=True,
        )

    def build_booking_snapshot(
        self,
        shop_id: UUID,
        *,
        staff_profile_id: UUID | None,
        items: list[CombinationItemInput],
        require_active: bool = False,
    ) -> BookingSnapshotPreview:
        """Resolve authoritative service prices, durations, and sequence into a booking snapshot."""
        shop = self._get_shop(shop_id)
        if staff_profile_id is not None:
            self._get_staff(shop_id, staff_profile_id)

        staff_overrides: dict[UUID, StaffService] = {}
        if staff_profile_id is not None:
            mappings = self.db.scalars(
                select(StaffService).where(
                    StaffService.shop_id == shop_id,
                    StaffService.staff_profile_id == staff_profile_id,
                )
            ).all()
            staff_overrides = {m.service_id: m for m in mappings}

        ordered_items = sorted(items, key=lambda x: x.sequence_order)
        snapshot_items: list[BookingSnapshotItemPreview] = []
        calc_steps: list[tuple[int, int | None, int, int, Decimal]] = []

        for item in ordered_items:
            svc = self._get_service(shop_id, item.service_id)
            if require_active and not svc.is_active:
                raise AppAPIError(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    code="SERVICE_INACTIVE",
                    message=f"Service '{svc.name}' is not active.",
                )

            duration = svc.duration_minutes
            price = svc.price_amount
            currency = svc.currency

            if staff_profile_id is not None:
                mapping = staff_overrides.get(svc.id)
                if mapping is None or not mapping.is_active:
                    raise AppAPIError(
                        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                        code="STAFF_SERVICE_NOT_ASSIGNED",
                        message=f"Staff member is not assigned to service '{svc.name}'.",
                    )
                if mapping.custom_duration_minutes is not None:
                    duration = mapping.custom_duration_minutes
                if mapping.custom_price_amount is not None:
                    price = mapping.custom_price_amount
                if mapping.currency:
                    currency = mapping.currency

            calc_steps.append(
                (item.sequence_order, item.parallel_group, duration, svc.buffer_minutes, price)
            )
            snapshot_items.append(
                BookingSnapshotItemPreview(
                    service_id=svc.id,
                    service_name_snapshot=svc.name,
                    duration_minutes_snapshot=duration,
                    unit_price_snapshot=price,
                    currency=currency,
                    sort_order=item.sequence_order,
                    parallel_group=item.parallel_group,
                )
            )

        total_duration, total_buffer, subtotal = compute_combination_totals(calc_steps)
        snapshot_currency = snapshot_items[0].currency if snapshot_items else shop.currency
        return BookingSnapshotPreview(
            shop_id=shop.id,
            staff_profile_id=staff_profile_id,
            shop_timezone=shop.timezone,
            total_service_minutes=total_duration,
            buffer_minutes=total_buffer,
            subtotal_amount=subtotal,
            currency=snapshot_currency,
            items=snapshot_items,
        )
