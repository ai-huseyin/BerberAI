"""Dedicated state machines for digital, cash, refund, chargeback, and payout flows."""

from __future__ import annotations

from fastapi import status

from app.core.api_standards import AppAPIError


class StateMachine:
    """Generic finite state machine validator."""

    def __init__(self, name: str, transitions: dict[str, frozenset[str]]) -> None:
        self.name = name
        self.transitions = transitions

    def ensure_transition(self, current: str, target: str) -> None:
        """Raise 409 Conflict if transitioning from current to target is not allowed."""
        allowed = self.transitions.get(current, frozenset())
        if target not in allowed:
            raise AppAPIError(
                status_code=status.HTTP_409_CONFLICT,
                code="invalid_payment_state_transition",
                message=f"Invalid {self.name} transition from '{current}' to '{target}'.",
            )


DIGITAL_PAYMENT_SM = StateMachine(
    name="digital_payment",
    transitions={
        "initiated": frozenset(
            {"requires_action", "authorized", "captured", "failed", "cancelled"}
        ),
        "requires_action": frozenset({"authorized", "captured", "failed", "cancelled"}),
        "authorized": frozenset({"captured", "cancelled", "failed"}),
        "captured": frozenset({"partially_refunded", "refunded"}),
        "partially_refunded": frozenset({"partially_refunded", "refunded"}),
        "refunded": frozenset(),
        "failed": frozenset(),
        "cancelled": frozenset(),
    },
)

CASH_PAYMENT_SM = StateMachine(
    name="cash_payment",
    transitions={
        "expected": frozenset({"collected", "voided"}),
        "collected": frozenset({"partially_refunded", "refunded"}),
        "partially_refunded": frozenset({"partially_refunded", "refunded"}),
        "refunded": frozenset(),
        "voided": frozenset(),
    },
)

REFUND_SM = StateMachine(
    name="refund",
    transitions={
        "pending": frozenset({"succeeded", "failed"}),
        "succeeded": frozenset(),
        "failed": frozenset(),
    },
)

CHARGEBACK_SM = StateMachine(
    name="chargeback",
    transitions={
        "opened": frozenset({"under_review", "won", "lost"}),
        "under_review": frozenset({"won", "lost"}),
        "won": frozenset(),
        "lost": frozenset(),
    },
)

PAYOUT_SM = StateMachine(
    name="payout",
    transitions={
        "pending": frozenset({"processing", "paid", "failed", "blocked_onboarding"}),
        "processing": frozenset({"paid", "failed"}),
        "blocked_onboarding": frozenset({"pending", "processing", "paid"}),
        "paid": frozenset(),
        "failed": frozenset(),
    },
)
