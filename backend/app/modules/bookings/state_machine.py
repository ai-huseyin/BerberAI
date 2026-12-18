"""Authoritative booking state machine and slot hold constants."""

from __future__ import annotations

from fastapi import status

from app.core.api_standards import AppAPIError

ACTIVE_BOOKING_STATUSES: tuple[str, ...] = ("pending", "confirmed")
DEFAULT_PENDING_HOLD_MINUTES: int = 15

BOOKING_STATUS_TRANSITIONS: dict[str, frozenset[str]] = {
    "pending": frozenset(
        {
            "confirmed",
            "rejected",
            "expired",
            "cancelled_by_customer",
            "cancelled_by_shop",
        }
    ),
    "confirmed": frozenset(
        {
            "completed",
            "no_show",
            "cancelled_by_customer",
            "cancelled_by_shop",
        }
    ),
    "rejected": frozenset(),
    "expired": frozenset(),
    "cancelled_by_customer": frozenset(),
    "cancelled_by_shop": frozenset(),
    "completed": frozenset(),
    "no_show": frozenset(),
}


def assert_booking_transition(current_status: str, target_status: str) -> None:
    """Validate that a booking status transition is permitted by the state machine."""
    allowed = BOOKING_STATUS_TRANSITIONS.get(current_status)
    if allowed is None or target_status not in allowed:
        raise AppAPIError(
            status_code=status.HTTP_409_CONFLICT,
            code="INVALID_BOOKING_TRANSITION",
            message=(
                f"Cannot transition booking from '{current_status}' to '{target_status}'."
            ),
        )
