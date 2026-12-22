"""Financial calculation, commission splitting, and Phase 00 cancellation/deposit policies."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from app.modules.bookings.models import Booking

TWO_DP = Decimal("0.01")
FREE_CANCEL_LEAD = timedelta(hours=2)


def quantize_money(value: Decimal) -> Decimal:
    """Round money deterministically to 2 decimal places."""
    return value.quantize(TWO_DP, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class FinancialSplit:
    """Authoritative breakdown of a payment across platform, PSP, tax, shop, and staff."""

    gross_amount: Decimal
    platform_commission_amount: Decimal
    psp_fee_amount: Decimal
    tax_amount: Decimal
    shop_net_amount: Decimal
    staff_earning_amount: Decimal
    commission_rate_snapshot: Decimal


def calculate_financial_split(
    *,
    gross_amount: Decimal,
    business_model: str,
    platform_commission_rate: Decimal,
    psp_fee_rate: Decimal,
    staff_commission_rate: Decimal | None,
    is_cash: bool = False,
    tax_rate: Decimal = Decimal("0.00"),
) -> FinancialSplit:
    """Compute server-authoritative commission, PSP fee, tax, shop net, and staff share."""
    gross = quantize_money(gross_amount)
    platform_fee = quantize_money(gross * platform_commission_rate)
    psp_fee = Decimal("0.00") if is_cash else quantize_money(gross * psp_fee_rate)
    tax = quantize_money(gross * tax_rate)
    distributable = max(Decimal("0.00"), gross - platform_fee - psp_fee - tax)

    if business_model == "single_cashier":
        # Single cashier: all net proceeds belong to the shop; staff commission is a reportable
        # entitlement calculated from gross/net without splitting the shop's cashbox.
        shop_net = distributable
        staff_rate = staff_commission_rate if staff_commission_rate is not None else Decimal("0.00")
        staff_earning = quantize_money(distributable * staff_rate)
    elif business_model == "chair_rental":
        # Chair rental: staff_commission_rate represents the shop owner's chair rent/cut ratio
        # (default 20% to shop if unset), remainder is the chair tenant's earning.
        shop_share_rate = (
            staff_commission_rate if staff_commission_rate is not None else Decimal("0.20")
        )
        shop_net = quantize_money(distributable * shop_share_rate)
        staff_earning = quantize_money(distributable - shop_net)
    else:
        raise ValueError(f"Unsupported business_model: {business_model}")

    return FinancialSplit(
        gross_amount=gross,
        platform_commission_amount=platform_fee,
        psp_fee_amount=psp_fee,
        tax_amount=tax,
        shop_net_amount=shop_net,
        staff_earning_amount=staff_earning,
        commission_rate_snapshot=platform_commission_rate,
    )


@dataclass(frozen=True)
class PolicyDecision:
    """Snapshot of Phase 00 cancellation/no-show deposit policy evaluation."""

    decision: (
        str  # 'free_cancel' | 'late_cancel_forfeit' | 'no_show_forfeit' | 'shop_cancel_refund'
    )
    refund_eligible: bool
    refund_ratio: Decimal
    forfeit_ratio: Decimal
    evaluated_at: datetime
    reason: str

    def to_snapshot(self) -> dict[str, Any]:
        return {
            "decision": self.decision,
            "refund_eligible": self.refund_eligible,
            "refund_ratio": str(self.refund_ratio),
            "forfeit_ratio": str(self.forfeit_ratio),
            "evaluated_at": self.evaluated_at.isoformat(),
            "reason": self.reason,
        }


def evaluate_booking_payment_policy(booking: Booking, *, now: datetime) -> PolicyDecision:
    """Evaluate Phase 00 deposit/refund rules against booking status and timestamps."""
    if booking.status == "cancelled_by_shop":
        return PolicyDecision(
            decision="shop_cancel_refund",
            refund_eligible=True,
            refund_ratio=Decimal("1.00"),
            forfeit_ratio=Decimal("0.00"),
            evaluated_at=now,
            reason="Shop-initiated cancellation entitles customer to 100% deposit refund.",
        )

    if booking.status == "no_show":
        return PolicyDecision(
            decision="no_show_forfeit",
            refund_eligible=False,
            refund_ratio=Decimal("0.00"),
            forfeit_ratio=Decimal("1.00"),
            evaluated_at=now,
            reason="Customer marked no_show; deposit is forfeited per Phase 00 policy.",
        )

    if booking.status in ("cancelled_by_customer", "rejected", "expired"):
        cancel_time = booking.cancelled_at or now
        policy = booking.cancellation_policy_snapshot or {}
        free_cancel_minutes = int(policy.get("free_cancel_before_minutes", 120))
        lead = timedelta(minutes=free_cancel_minutes)
        is_late = booking.is_late_cancellation or ((booking.start_at - cancel_time) < lead)
        if booking.status == "cancelled_by_customer" and is_late:
            return PolicyDecision(
                decision="late_cancel_forfeit",
                refund_eligible=False,
                refund_ratio=Decimal("0.00"),
                forfeit_ratio=Decimal("1.00"),
                evaluated_at=now,
                reason=(
                    f"Cancelled less than {free_cancel_minutes} minutes before start_at; "
                    "deposit is forfeited."
                ),
            )
        return PolicyDecision(
            decision="free_cancel",
            refund_eligible=True,
            refund_ratio=Decimal("1.00"),
            forfeit_ratio=Decimal("0.00"),
            evaluated_at=now,
            reason="Cancelled within free cancellation window; 100% refund eligible.",
        )

    return PolicyDecision(
        decision="active_booking",
        refund_eligible=False,
        refund_ratio=Decimal("0.00"),
        forfeit_ratio=Decimal("0.00"),
        evaluated_at=now,
        reason="Booking is not in a refundable/forfeitable terminal cancellation state.",
    )
