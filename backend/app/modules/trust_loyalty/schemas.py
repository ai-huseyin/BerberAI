"""Pydantic schemas for Phase 11 trust, cancellation/no-show policies, disputes, and loyalty."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.core.api_standards import MoneyAmount


class ShopTrustPolicyResponse(BaseModel):
    """Configurable per-shop cancellation, no-show, deposit, and loyalty policy."""

    shop_id: UUID
    free_cancel_before_minutes: int = Field(ge=0)
    reschedule_before_minutes: int = Field(ge=0)
    max_reschedules_per_booking: int = Field(ge=0, le=1)
    late_tolerance_minutes: int = Field(ge=0)
    deposit_mode: Literal["never", "risk_based", "always"]
    deposit_rate: Decimal = Field(ge=0, le=1)
    risk_no_show_threshold: int = Field(ge=1)
    risk_trust_score_threshold: Decimal = Field(ge=0, le=100)
    risk_event_ttl_days: int = Field(ge=1)
    loyalty_enabled: bool
    loyalty_points_per_currency: Decimal = Field(ge=0)
    loyalty_point_expiry_days: int = Field(ge=1)
    loyalty_daily_earn_cap: int = Field(ge=0)
    updated_at: datetime


class ShopTrustPolicyUpdateRequest(BaseModel):
    """Update payload for shop trust and loyalty policy."""

    free_cancel_before_minutes: int = Field(default=120, ge=0, le=10080)
    reschedule_before_minutes: int = Field(default=120, ge=0, le=10080)
    max_reschedules_per_booking: int = Field(default=1, ge=0, le=1)
    late_tolerance_minutes: int = Field(default=10, ge=0, le=120)
    deposit_mode: Literal["never", "risk_based", "always"] = "risk_based"
    deposit_rate: Decimal = Field(default=Decimal("0.2000"), ge=0, le=1)
    risk_no_show_threshold: int = Field(default=2, ge=1, le=20)
    risk_trust_score_threshold: Decimal = Field(default=Decimal("70.00"), ge=0, le=100)
    risk_event_ttl_days: int = Field(default=90, ge=1, le=365)
    loyalty_enabled: bool = True
    loyalty_points_per_currency: Decimal = Field(default=Decimal("0.10"), ge=0, le=100)
    loyalty_point_expiry_days: int = Field(default=365, ge=1, le=1825)
    loyalty_daily_earn_cap: int = Field(default=500, ge=0, le=100000)


class DepositEvaluationResponse(BaseModel):
    """Transparent pre-booking deposit requirement evaluation."""

    shop_id: UUID
    customer_user_id: UUID
    deposit_required: bool
    deposit_rate: Decimal
    deposit_amount: MoneyAmount | None = None
    reason: str
    exemption_active: bool


class BehaviorRuleItem(BaseModel):
    """Plain-language behavior rule shown to customers."""

    code: str
    title: str
    description: str


class TrustRiskEventPublicResponse(BaseModel):
    """Customer-facing risk event (omits internal scoring weights)."""

    id: UUID
    shop_id: UUID
    booking_id: UUID | None = None
    event_type: str
    purpose: str
    explanation: str
    status: str
    expires_at: datetime
    can_dispute: bool
    created_at: datetime


class CustomerTrustSummaryResponse(BaseModel):
    """Customer trust standing, behavior rules, and active risk events for a shop."""

    shop_id: UUID
    status_label: Literal["good_standing", "caution", "deposit_required"]
    deposit_required_for_next_booking: bool
    deposit_reason: str
    exemption_active: bool
    no_show_count: int = Field(ge=0)
    late_cancel_count: int = Field(ge=0)
    behavior_rules: list[BehaviorRuleItem]
    active_risk_events: list[TrustRiskEventPublicResponse]


class TrustDisputeCreateRequest(BaseModel):
    """Customer dispute/appeal payload for a no-show or risk event."""

    reason: str = Field(min_length=5, max_length=500)
    evidence_note: str | None = Field(default=None, max_length=500)


class TrustDisputeResolveRequest(BaseModel):
    """Shop or admin resolution of a customer dispute."""

    decision: Literal["upheld", "rejected"]
    resolution_note: str = Field(min_length=3, max_length=500)


class TrustDisputeResponse(BaseModel):
    """Trust dispute / appeal record."""

    id: UUID
    shop_id: UUID
    customer_user_id: UUID
    risk_event_id: UUID
    booking_id: UUID | None = None
    status: str
    reason: str
    evidence_note: str | None = None
    resolution_note: str | None = None
    resolved_by_user_id: UUID | None = None
    resolved_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class TrustDisputeListResponse(BaseModel):
    """List of trust disputes."""

    items: list[TrustDisputeResponse]
    total: int = Field(ge=0)


class CustomerExemptionCreateRequest(BaseModel):
    """Grant deposit exemption to a loyal/VIP customer."""

    customer_user_id: UUID
    exemption_type: Literal["loyal_customer", "vip", "manual_waiver"] = "loyal_customer"
    reason: str = Field(min_length=3, max_length=280)
    expires_at: datetime | None = None


class CustomerExemptionResponse(BaseModel):
    """Customer exemption record."""

    id: UUID
    shop_id: UUID
    customer_user_id: UUID
    exemption_type: str
    reason: str
    is_active: bool
    expires_at: datetime | None = None
    granted_by_user_id: UUID | None = None
    revoked_by_user_id: UUID | None = None
    revoked_at: datetime | None = None
    created_at: datetime


class CustomerExemptionListResponse(BaseModel):
    """List of customer exemptions for a shop."""

    items: list[CustomerExemptionResponse]
    total: int = Field(ge=0)


class LoyaltyAccountResponse(BaseModel):
    """Customer loyalty account balance summary."""

    id: UUID
    shop_id: UUID
    customer_user_id: UUID
    points_balance: int = Field(ge=0)
    no_show_count: int = Field(ge=0)
    late_cancel_count: int = Field(ge=0)
    updated_at: datetime


class LoyaltyTransactionResponse(BaseModel):
    """Append-only loyalty ledger transaction."""

    id: UUID
    shop_id: UUID
    loyalty_account_id: UUID
    booking_id: UUID | None = None
    reversed_transaction_id: UUID | None = None
    tx_type: str
    points_delta: int
    note: str
    expires_at: datetime | None = None
    created_at: datetime


class LoyaltyRewardCreateRequest(BaseModel):
    """Create a shop loyalty reward."""

    name: str = Field(min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=280)
    reward_type: Literal["free_addon_service", "discount_amount", "discount_percent"]
    points_cost: int = Field(gt=0, le=1000000)
    service_id: UUID | None = None
    discount_amount: Decimal | None = Field(default=None, ge=0)
    discount_percent: int | None = Field(default=None, ge=1, le=100)


class LoyaltyRewardResponse(BaseModel):
    """Loyalty reward catalog item."""

    id: UUID
    shop_id: UUID
    name: str
    description: str | None = None
    reward_type: str
    points_cost: int
    service_id: UUID | None = None
    discount_amount: Decimal | None = None
    discount_percent: int | None = None
    is_active: bool
    created_at: datetime


class LoyaltySummaryResponse(BaseModel):
    """Customer's loyalty balance, ledger history, and available rewards at a shop."""

    account: LoyaltyAccountResponse
    transactions: list[LoyaltyTransactionResponse]
    available_rewards: list[LoyaltyRewardResponse]


class LoyaltyAccountListResponse(BaseModel):
    """All loyalty accounts for the authenticated customer."""

    items: list[LoyaltyAccountResponse]
    total: int = Field(ge=0)


class LoyaltyRedeemRequest(BaseModel):
    """Atomically redeem a loyalty reward onto an active booking."""

    reward_id: UUID
    booking_id: UUID


class LoyaltyRedemptionResponse(BaseModel):
    """Atomic loyalty redemption record."""

    id: UUID
    shop_id: UUID
    loyalty_account_id: UUID
    reward_id: UUID
    booking_id: UUID
    loyalty_transaction_id: UUID
    points_spent: int
    discount_applied_amount: Decimal
    status: str
    reversed_at: datetime | None = None
    created_at: datetime
