"""Pydantic request and response schemas for Phase 10 payments, ledger, and reconciliation."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class DigitalPaymentInitiateRequest(BaseModel):
    """Initiate a hosted checkout / tokenized digital payment (PAN/CVV strictly forbidden)."""

    model_config = ConfigDict(extra="forbid")

    booking_id: UUID
    payment_kind: Literal["deposit", "full"] = "deposit"
    scenario: str | None = Field(default=None, max_length=32)


class PaymentResponse(BaseModel):
    """Authoritative digital payment response."""

    id: UUID
    shop_id: UUID
    booking_id: UUID
    customer_user_id: UUID
    staff_profile_id: UUID | None
    psp_provider: str
    psp_payment_id: str | None
    idempotency_key: str
    payment_kind: str
    business_model_snapshot: str
    status: str
    gross_amount: Decimal
    platform_commission_amount: Decimal
    psp_fee_amount: Decimal
    tax_amount: Decimal
    commission_rate_snapshot: Decimal
    shop_net_amount: Decimal
    staff_earning_amount: Decimal
    currency: str
    checkout_url: str | None
    checkout_token: str | None
    expires_at: datetime | None
    authorized_at: datetime | None
    captured_at: datetime | None
    failed_reason: str | None
    policy_snapshot: dict[str, Any] | None
    created_at: datetime
    updated_at: datetime


class CashPaymentCreateRequest(BaseModel):
    """Create an expected cash payment for a booking."""

    model_config = ConfigDict(extra="forbid")

    booking_id: UUID


class CashPaymentVoidRequest(BaseModel):
    """Void an expected cash payment."""

    model_config = ConfigDict(extra="forbid")

    reason: str | None = Field(default=None, max_length=240)


class CashPaymentResponse(BaseModel):
    """Authoritative cash payment response."""

    id: UUID
    shop_id: UUID
    booking_id: UUID
    customer_user_id: UUID
    staff_profile_id: UUID | None
    idempotency_key: str
    business_model_snapshot: str
    status: str
    gross_amount: Decimal
    platform_commission_amount: Decimal
    shop_net_amount: Decimal
    staff_earning_amount: Decimal
    currency: str
    collected_by_user_id: UUID | None
    collected_at: datetime | None
    void_reason: str | None
    policy_snapshot: dict[str, Any] | None
    created_at: datetime
    updated_at: datetime


class RefundCreateRequest(BaseModel):
    """Create a full or partial refund for a captured payment."""

    model_config = ConfigDict(extra="forbid")

    amount: Decimal | None = Field(default=None, gt=Decimal("0.00"))
    reason: str | None = Field(default=None, max_length=240)


class RefundResponse(BaseModel):
    """Refund record response."""

    id: UUID
    shop_id: UUID
    payment_id: UUID
    idempotency_key: str
    amount: Decimal
    currency: str
    status: str
    refund_type: str
    policy_decision: str | None
    reason: str | None
    psp_refund_id: str | None
    initiated_by: UUID
    created_at: datetime
    updated_at: datetime


class PolicyApplyResponse(BaseModel):
    """Result of applying Phase 00 cancellation/no-show policy to booking payments."""

    booking_id: UUID
    decision: str
    refund_eligible: bool
    refund_amount: Decimal
    forfeited_amount: Decimal
    refund_id: UUID | None
    policy_snapshot: dict[str, Any]


class PspOnboardingUpsertRequest(BaseModel):
    """Store PSP sub-merchant onboarding status (never raw IBAN/bank credentials)."""

    model_config = ConfigDict(extra="forbid")

    staff_profile_id: UUID | None = None
    psp_provider: str = Field(default="sandbox_psp", max_length=32)
    psp_submerchant_id: str | None = Field(default=None, max_length=128)
    kyc_status: Literal["not_started", "pending", "verified", "rejected"] = "pending"
    masked_iban_last4: str | None = Field(
        default=None, min_length=4, max_length=4, pattern=r"^\d{4}$"
    )
    consent_purpose: str | None = Field(default="psp_submerchant_payout", max_length=160)
    retention_until: datetime | None = None


class PspOnboardingResponse(BaseModel):
    """PSP sub-merchant onboarding status response."""

    id: UUID
    shop_id: UUID
    staff_profile_id: UUID | None
    psp_provider: str
    psp_submerchant_id: str | None
    kyc_status: str
    masked_iban_last4: str | None
    consent_purpose: str | None
    retention_until: datetime | None
    created_at: datetime
    updated_at: datetime


class PayoutCreateRequest(BaseModel):
    """Request a settlement/payout for a shop or chair-rental staff."""

    model_config = ConfigDict(extra="forbid")

    staff_profile_id: UUID | None = None
    period_start: datetime
    period_end: datetime


class PayoutResponse(BaseModel):
    """Payout execution response."""

    id: UUID
    shop_id: UUID
    staff_profile_id: UUID | None
    business_model: str
    payout_type: str
    idempotency_key: str
    psp_provider: str
    psp_submerchant_id: str | None
    psp_payout_id: str | None
    status: str
    gross_amount: Decimal
    fee_amount: Decimal
    net_amount: Decimal
    currency: str
    period_start: datetime
    period_end: datetime
    paid_at: datetime | None
    failure_reason: str | None
    created_at: datetime
    updated_at: datetime


class WebhookAckResponse(BaseModel):
    """Webhook processing result."""

    event_id: str
    event_type: str
    processing_status: str
    payment_id: UUID | None


class LedgerEntryResponse(BaseModel):
    """Single append-only ledger entry."""

    id: UUID
    shop_id: UUID
    payment_id: UUID | None
    cash_payment_id: UUID | None
    refund_id: UUID | None
    chargeback_id: UUID | None
    payout_id: UUID | None
    booking_id: UUID | None
    staff_profile_id: UUID | None
    entry_type: str
    direction: str
    amount: Decimal
    currency: str
    account_code: str
    description: str
    created_at: datetime


class LedgerSummaryResponse(BaseModel):
    """Aggregated ledger summary scoped by business model and role."""

    shop_id: UUID
    business_model: str
    staff_profile_id: UUID | None
    currency: str
    digital_captured_gross: Decimal
    cash_collected_gross: Decimal
    platform_fees_total: Decimal
    psp_fees_total: Decimal
    tax_withheld_total: Decimal
    refunds_total: Decimal
    chargebacks_net_total: Decimal
    shop_net_earnings: Decimal
    staff_earnings_total: Decimal
    payouts_paid_total: Decimal
    entries: list[LedgerEntryResponse]


class ReconciliationReportResponse(BaseModel):
    """Reconciliation report across payments, refunds, chargebacks, payouts, and ledger."""

    shop_id: UUID
    business_model: str
    period_start: datetime
    period_end: datetime
    currency: str
    digital_payments_count: int
    digital_captured_total: Decimal
    cash_payments_count: int
    cash_collected_total: Decimal
    refunds_succeeded_total: Decimal
    chargebacks_open_total: Decimal
    chargebacks_lost_total: Decimal
    payouts_paid_total: Decimal
    ledger_debits_total: Decimal
    ledger_credits_total: Decimal
    ledger_balanced: bool
    discrepancy_amount: Decimal
    is_reconciled: bool
