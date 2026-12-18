"""Least-privilege membership permission matrix for shop roles."""

from __future__ import annotations

from enum import StrEnum

from fastapi import status

from app.core.api_standards import AppAPIError


class ShopPermission(StrEnum):
    """Granular permissions within a shop tenant."""

    SHOP_READ_INTERNAL = "shop:read_internal"
    SHOP_UPDATE_PROFILE = "shop:update_profile"
    SHOP_UPDATE_LOCATION = "shop:update_location"
    SHOP_SUBMIT_FOR_REVIEW = "shop:submit_for_review"
    SHOP_TRANSFER_OWNERSHIP = "shop:transfer_ownership"
    SHOP_CLOSE = "shop:close"

    MEDIA_UPLOAD = "media:upload"
    MEDIA_READ_PRIVATE = "media:read_private"
    MEDIA_DELETE = "media:delete"

    INVITE_STAFF = "invite:staff"
    INVITE_MANAGER = "invite:manager"
    INVITE_REVOKE = "invite:revoke"

    MEMBER_LIST = "member:list"
    MEMBER_SUSPEND_STAFF = "member:suspend_staff"
    MEMBER_SUSPEND_MANAGER = "member:suspend_manager"

    STAFF_UPDATE_ANY = "staff:update_any"
    STAFF_UPDATE_SELF = "staff:update_self"
    STAFF_VIEW_FINANCIALS = "staff:view_financials"

    SERVICE_MANAGE = "service:manage"
    SCHEDULE_MANAGE_ANY = "schedule:manage_any"
    SCHEDULE_MANAGE_SELF = "schedule:manage_self"
    BOOKING_READ_ANY = "booking:read_any"
    BOOKING_READ_SELF = "booking:read_self"
    BOOKING_MANAGE_ANY = "booking:manage_any"
    BOOKING_MANAGE_SELF = "booking:manage_self"


SHOP_PERMISSION_MATRIX: dict[str, frozenset[ShopPermission]] = {
    "owner": frozenset(ShopPermission),
    "manager": frozenset(
        {
            ShopPermission.SHOP_READ_INTERNAL,
            ShopPermission.SHOP_UPDATE_PROFILE,
            ShopPermission.SHOP_UPDATE_LOCATION,
            ShopPermission.MEDIA_UPLOAD,
            ShopPermission.MEDIA_DELETE,
            ShopPermission.INVITE_STAFF,
            ShopPermission.INVITE_REVOKE,
            ShopPermission.MEMBER_LIST,
            ShopPermission.MEMBER_SUSPEND_STAFF,
            ShopPermission.STAFF_UPDATE_ANY,
            ShopPermission.STAFF_UPDATE_SELF,
            ShopPermission.SERVICE_MANAGE,
            ShopPermission.SCHEDULE_MANAGE_ANY,
            ShopPermission.SCHEDULE_MANAGE_SELF,
            ShopPermission.BOOKING_READ_ANY,
            ShopPermission.BOOKING_READ_SELF,
            ShopPermission.BOOKING_MANAGE_ANY,
            ShopPermission.BOOKING_MANAGE_SELF,
        }
    ),
    "staff": frozenset(
        {
            ShopPermission.STAFF_UPDATE_SELF,
            ShopPermission.SCHEDULE_MANAGE_SELF,
            ShopPermission.BOOKING_READ_SELF,
            ShopPermission.BOOKING_MANAGE_SELF,
        }
    ),
}


def has_shop_permission(role: str, permission: ShopPermission) -> bool:
    """Return True if the given shop role grants the requested permission."""
    return permission in SHOP_PERMISSION_MATRIX.get(role, frozenset())


def assert_shop_permission(role: str, permission: ShopPermission) -> None:
    """Raise 403 FORBIDDEN if the shop role does not grant the requested permission."""
    if not has_shop_permission(role, permission):
        raise AppAPIError(
            status_code=status.HTTP_403_FORBIDDEN,
            code="FORBIDDEN",
            message=f"Shop role '{role}' does not have permission '{permission.value}'.",
        )
