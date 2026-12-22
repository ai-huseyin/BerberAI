"""Pydantic request and response schemas for Phase 12 admin, finance, analytics, and exports."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field


class AdminSessionResponse(BaseModel):
    user_id: UUID
    display_name: str
    roles: list[str]
    permissions: list[str]
    mfa_active: bool
    step_up_valid: bool
    session_expires_at: datetime
    permission_matrix: dict[str, list[str]]


class AuditLogEntryResponse(BaseModel):
    id: UUID
    actor_user_id: UUID | None
    shop_id: UUID | None
    action: str
    entity_type: str
    entity_id: str
    correlation_id: str
    reason: str | None
    before_state: dict[str, Any] | None
    after_state: dict[str, Any] | None
    created_at: datetime


class PlanVersionCreateRequest(BaseModel):
    plan_code: str = Field(min_length=2, max_length=48)
    commission_rate: Decimal = Field(ge=Decimal("0.0000"), le=Decimal("1.0000"))
    monthly_subscription_fee: Decimal = Field(ge=Decimal("0.00"))
    currency: str = Field(default="TRY", min_length=3, max_length=3)
    effective_from: datetime | None = None
    reason: str = Field(min_length=3, max_length=500)


class PlanVersionResponse(BaseModel):
    id: UUID
    plan_code: str
    version: int
    commission_rate: Decimal
    monthly_subscription_fee: Decimal
    currency: str
    effective_from: datetime
    effective_to: datetime | None
    is_active: bool
    change_reason: str
    created_by_user_id: UUID
    created_at: datetime


class PspSettlementItemInput(BaseModel):
    psp_payment_id: str = Field(min_length=1, max_length=128)
    gross_amount: Decimal = Field(ge=Decimal("0.00"))
    currency: str = Field(default="TRY", min_length=3, max_length=3)
    status: str = Field(default="captured", min_length=1, max_length=32)


class ReconciliationRunCreateRequest(BaseModel):
    psp_provider: str = Field(default="iyzico", min_length=2, max_length=32)
    shop_id: UUID | None = None
    period_start: datetime
    period_end: datetime
    psp_items: list[PspSettlementItemInput] = Field(default_factory=list)


class ReconciliationDiscrepancyResponse(BaseModel):
    id: UUID
    run_id: UUID
    discrepancy_scope: Literal["psp_reconciliation", "internal_ledger"]
    discrepancy_type: str
    reference_id: str
    expected_amount: Decimal
    actual_amount: Decimal
    delta_amount: Decimal
    currency: str
    details: str
    status: Literal["open", "resolved", "dismissed"]
    resolution_note: str | None
    resolved_by_user_id: UUID | None
    resolved_at: datetime | None


class ReconciliationRunResponse(BaseModel):
    id: UUID
    psp_provider: str
    shop_id: UUID | None
    period_start: datetime
    period_end: datetime
    psp_total_gross: Decimal
    internal_payment_total_gross: Decimal
    internal_ledger_net_total: Decimal
    psp_discrepancy_count: int
    ledger_discrepancy_count: int
    status: str
    triggered_by_user_id: UUID
    created_at: datetime
    psp_discrepancies: list[ReconciliationDiscrepancyResponse] = Field(default_factory=list)
    ledger_discrepancies: list[ReconciliationDiscrepancyResponse] = Field(default_factory=list)


class DiscrepancyResolveRequest(BaseModel):
    decision: Literal["resolved", "dismissed"]
    reason: str = Field(min_length=3, max_length=500)


class SupportTicketCreateRequest(BaseModel):
    shop_id: UUID | None = None
    category: Literal[
        "booking_issue", "payment_issue", "account_appeal", "shop_support", "other"
    ]
    subject: str = Field(min_length=3, max_length=160)
    description: str = Field(min_length=5, max_length=1000)


class SupportTicketResolveRequest(BaseModel):
    status: Literal["in_progress", "resolved", "rejected"]
    reason: str = Field(min_length=3, max_length=500)


class SupportTicketResponse(BaseModel):
    id: UUID
    requester_user_id: UUID
    shop_id: UUID | None
    category: str
    subject: str
    description: str
    status: str
    assigned_to_user_id: UUID | None
    resolution_note: str | None
    resolved_by_user_id: UUID | None
    resolved_at: datetime | None
    created_at: datetime


class AbuseCaseDecideRequest(BaseModel):
    decision: Literal["under_review", "action_taken", "dismissed"]
    suspend_subject: bool = False
    reason: str = Field(min_length=3, max_length=500)


class AbuseCaseResponse(BaseModel):
    id: UUID
    subject_type: str
    subject_id: UUID
    signal_type: str
    severity: str
    evidence: dict[str, Any] | None
    status: str
    resolution_note: str | None
    resolved_by_user_id: UUID | None
    resolved_at: datetime | None
    created_at: datetime


class PopularServiceMetric(BaseModel):
    service_id: UUID
    service_name: str
    booking_count: int
    revenue: Decimal


class PopularHairModelMetric(BaseModel):
    model_name: str
    booking_count: int


class PeakHourMetric(BaseModel):
    hour_of_day: int
    booking_count: int


class ShopDashboardResponse(BaseModel):
    shop_id: UUID
    period_start: date
    period_end: date
    completed_bookings: int
    cancelled_bookings: int
    no_show_bookings: int
    gross_revenue: Decimal
    ledger_verified_revenue: Decimal
    currency: str
    popular_services: list[PopularServiceMetric]
    popular_hair_models: list[PopularHairModelMetric]
    peak_hours: list[PeakHourMetric]


class StaffPerformanceItem(BaseModel):
    staff_profile_id: UUID
    display_name: str
    completed_bookings: int
    cancelled_bookings: int
    no_show_bookings: int
    gross_revenue: Decimal
    average_rating: Decimal | None
    review_count: int


class StaffPerformanceResponse(BaseModel):
    shop_id: UUID
    staff: list[StaffPerformanceItem]


class LoyalCustomerMetric(BaseModel):
    customer_user_id: UUID
    masked_display_name: str
    points_balance: int
    lifetime_earned: int


class RewardRedemptionMetric(BaseModel):
    reward_id: UUID
    reward_title: str
    redemption_count: int


class ShopLoyaltyAnalyticsResponse(BaseModel):
    shop_id: UUID
    active_accounts: int
    total_points_earned: int
    total_points_redeemed: int
    top_customers: list[LoyalCustomerMetric]
    reward_redemptions: list[RewardRedemptionMetric]


class PlatformAnalyticsOverviewResponse(BaseModel):
    total_shops: int
    approved_shops: int
    suspended_shops: int
    completed_bookings: int
    cancelled_bookings: int
    no_show_bookings: int
    gross_payment_volume: Decimal
    open_support_tickets: int
    open_abuse_cases: int


class ExportCreateRequest(BaseModel):
    export_type: Literal["bookings", "reconciliation", "audit_logs", "shop_analytics"]
    shop_id: UUID | None = None
    reason: str = Field(min_length=3, max_length=500)


class ExportJobResponse(BaseModel):
    id: UUID
    export_type: str
    shop_id: UUID | None
    row_count: int
    expires_at: datetime
    download_url: str
    created_at: datetime
