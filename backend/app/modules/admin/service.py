"""Business logic for Phase 12 admin governance, finance reconciliation, analytics, and exports."""

from __future__ import annotations

import csv
import hashlib
import hmac
import io
from collections import defaultdict
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.api_standards import AppAPIError
from app.core.config import Settings
from app.modules.admin.models import (
    AbuseCase,
    AuditLog,
    ExportJob,
    PlatformPlanVersion,
    ReconciliationDiscrepancy,
    ReconciliationRun,
    ShopDailyMetric,
    SupportTicket,
)
from app.modules.admin.schemas import (
    AbuseCaseDecideRequest,
    DiscrepancyResolveRequest,
    ExportCreateRequest,
    LoyalCustomerMetric,
    PeakHourMetric,
    PlanVersionCreateRequest,
    PlatformAnalyticsOverviewResponse,
    PopularHairModelMetric,
    PopularServiceMetric,
    ReconciliationRunCreateRequest,
    RewardRedemptionMetric,
    ShopDashboardResponse,
    ShopLoyaltyAnalyticsResponse,
    StaffPerformanceItem,
    StaffPerformanceResponse,
    SupportTicketCreateRequest,
    SupportTicketResolveRequest,
)
from app.modules.bookings.models import Booking, BookingItem
from app.modules.identity.models import User
from app.modules.identity.rate_limit import RateLimitRule, SlidingWindowRateLimiter
from app.modules.payments.models import CashPayment, Chargeback, LedgerEntry, Payment
from app.modules.reviews.models import Review
from app.modules.shops.models import Shop, ShopReport, StaffProfile
from app.modules.trust_loyalty.models import (
    LoyaltyAccount,
    LoyaltyRedemption,
    LoyaltyReward,
    LoyaltyTransaction,
    TrustRiskEvent,
)


def mask_display_name(name: str | None) -> str:
    """Mask personal display name for analytics and CSV exports."""
    if not name:
        return "***"
    parts = [part for part in name.strip().split() if part]
    if not parts:
        return "***"
    return " ".join(f"{part[0]}***" for part in parts)


def _sign_export_token(
    *, export_id: UUID, expires_ts: int, secret: str
) -> str:
    msg = f"{export_id}:{expires_ts}".encode()
    return hmac.new(secret.encode("utf-8"), msg, hashlib.sha256).hexdigest()


class AdminAnalyticsService:
    """Service layer for admin governance, finance, analytics, and exports."""

    def __init__(
        self,
        *,
        db: Session,
        settings: Settings,
        rate_limiter: SlidingWindowRateLimiter,
    ) -> None:
        self.db = db
        self.settings = settings
        self.rate_limiter = rate_limiter

    def _record_audit(
        self,
        *,
        actor_user_id: UUID | None,
        action: str,
        entity_type: str,
        entity_id: str,
        correlation_id: str,
        reason: str | None,
        before_state: dict[str, object] | None,
        after_state: dict[str, object] | None,
        shop_id: UUID | None = None,
    ) -> AuditLog:
        entry = AuditLog(
            actor_user_id=actor_user_id,
            shop_id=shop_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            correlation_id=correlation_id,
            reason=reason,
            before_state=before_state,
            after_state=after_state,
        )
        self.db.add(entry)
        return entry

    # --- Audit Logs ---

    def list_audit_logs(
        self,
        *,
        entity_type: str | None = None,
        action: str | None = None,
        actor_user_id: UUID | None = None,
        shop_id: UUID | None = None,
        correlation_id: str | None = None,
        limit: int = 50,
    ) -> list[AuditLog]:
        stmt = select(AuditLog).order_by(AuditLog.created_at.desc()).limit(min(limit, 200))
        if entity_type:
            stmt = stmt.where(AuditLog.entity_type == entity_type)
        if action:
            stmt = stmt.where(AuditLog.action == action)
        if actor_user_id:
            stmt = stmt.where(AuditLog.actor_user_id == actor_user_id)
        if shop_id:
            stmt = stmt.where(AuditLog.shop_id == shop_id)
        if correlation_id:
            stmt = stmt.where(AuditLog.correlation_id == correlation_id)
        return list(self.db.scalars(stmt).all())

    # --- Versioned Commission & Plan Settings ---

    def list_plan_versions(self, *, plan_code: str | None = None) -> list[PlatformPlanVersion]:
        stmt = select(PlatformPlanVersion).order_by(
            PlatformPlanVersion.plan_code.asc(), PlatformPlanVersion.version.desc()
        )
        if plan_code:
            stmt = stmt.where(PlatformPlanVersion.plan_code == plan_code)
        return list(self.db.scalars(stmt).all())

    def create_plan_version(
        self,
        *,
        payload: PlanVersionCreateRequest,
        actor_user_id: UUID,
        correlation_id: str,
    ) -> PlatformPlanVersion:
        now = datetime.now(UTC)
        effective_from = payload.effective_from or now
        existing_versions = list(
            self.db.scalars(
                select(PlatformPlanVersion)
                .where(PlatformPlanVersion.plan_code == payload.plan_code)
                .order_by(PlatformPlanVersion.version.desc())
            ).all()
        )
        next_version = 1
        before_state: dict[str, object] | None = None
        if existing_versions:
            latest = existing_versions[0]
            next_version = latest.version + 1
            for item in existing_versions:
                if item.is_active:
                    before_state = {
                        "version": item.version,
                        "commission_rate": str(item.commission_rate),
                        "monthly_subscription_fee": str(item.monthly_subscription_fee),
                        "is_active": True,
                    }
                    item.is_active = False
                    item.effective_to = effective_from

        new_plan = PlatformPlanVersion(
            plan_code=payload.plan_code,
            version=next_version,
            commission_rate=payload.commission_rate,
            monthly_subscription_fee=payload.monthly_subscription_fee,
            currency=payload.currency.upper(),
            effective_from=effective_from,
            effective_to=None,
            is_active=True,
            change_reason=payload.reason,
            created_by_user_id=actor_user_id,
        )
        self.db.add(new_plan)
        self.db.flush()

        self._record_audit(
            actor_user_id=actor_user_id,
            action="plan.version.created",
            entity_type="platform_plan_version",
            entity_id=str(new_plan.id),
            correlation_id=correlation_id,
            reason=payload.reason,
            before_state=before_state,
            after_state={
                "plan_code": new_plan.plan_code,
                "version": new_plan.version,
                "commission_rate": str(new_plan.commission_rate),
                "monthly_subscription_fee": str(new_plan.monthly_subscription_fee),
                "currency": new_plan.currency,
                "is_active": True,
            },
        )
        self.db.commit()
        self.db.refresh(new_plan)
        return new_plan

    # --- PSP Reconciliation & Internal Ledger Discrepancies ---

    def run_reconciliation(
        self,
        *,
        payload: ReconciliationRunCreateRequest,
        actor_user_id: UUID,
        correlation_id: str,
    ) -> tuple[ReconciliationRun, list[ReconciliationDiscrepancy]]:
        if payload.period_end <= payload.period_start:
            raise AppAPIError(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                code="INVALID_PERIOD",
                message="period_end must be after period_start.",
            )

        payment_stmt = select(Payment).where(
            Payment.psp_provider == payload.psp_provider,
            Payment.created_at >= payload.period_start,
            Payment.created_at <= payload.period_end,
        )
        if payload.shop_id:
            payment_stmt = payment_stmt.where(Payment.shop_id == payload.shop_id)
        payments = list(self.db.scalars(payment_stmt).all())

        captured_payments = [
            p for p in payments if p.status in {"captured", "partially_refunded", "refunded"}
        ]
        internal_payment_total = sum(
            (p.gross_amount for p in captured_payments), Decimal("0.00")
        )
        psp_total = sum((item.gross_amount for item in payload.psp_items), Decimal("0.00"))

        ledger_stmt = select(LedgerEntry).where(
            LedgerEntry.created_at >= payload.period_start,
            LedgerEntry.created_at <= payload.period_end,
        )
        if payload.shop_id:
            ledger_stmt = ledger_stmt.where(LedgerEntry.shop_id == payload.shop_id)
        ledger_entries = list(self.db.scalars(ledger_stmt).all())

        internal_ledger_net = Decimal("0.00")
        ledger_by_payment: dict[UUID, list[LedgerEntry]] = defaultdict(list)
        for entry in ledger_entries:
            if entry.entry_type == "charge_capture":
                internal_ledger_net += entry.amount
            if entry.payment_id is not None:
                ledger_by_payment[entry.payment_id].append(entry)

        discrepancies: list[ReconciliationDiscrepancy] = []

        # 1. PSP vs Internal Payment Reconciliation
        if payload.psp_items:
            internal_by_psp_id = {
                p.psp_payment_id: p for p in captured_payments if p.psp_payment_id
            }
            seen_psp_ids: set[str] = set()
            for item in payload.psp_items:
                seen_psp_ids.add(item.psp_payment_id)
                matched = internal_by_psp_id.get(item.psp_payment_id)
                if matched is None:
                    discrepancies.append(
                        ReconciliationDiscrepancy(
                            discrepancy_scope="psp_reconciliation",
                            discrepancy_type="missing_in_internal",
                            reference_id=item.psp_payment_id,
                            expected_amount=item.gross_amount,
                            actual_amount=Decimal("0.00"),
                            delta_amount=item.gross_amount,
                            currency=item.currency.upper(),
                            details="PSP settlement item has no matching internal payment.",
                        )
                    )
                elif matched.gross_amount != item.gross_amount:
                    discrepancies.append(
                        ReconciliationDiscrepancy(
                            discrepancy_scope="psp_reconciliation",
                            discrepancy_type="amount_mismatch",
                            reference_id=item.psp_payment_id,
                            expected_amount=item.gross_amount,
                            actual_amount=matched.gross_amount,
                            delta_amount=item.gross_amount - matched.gross_amount,
                            currency=matched.currency,
                            details="PSP settlement gross_amount differs from internal payment.",
                        )
                    )
            for psp_id, p in internal_by_psp_id.items():
                if psp_id not in seen_psp_ids:
                    discrepancies.append(
                        ReconciliationDiscrepancy(
                            discrepancy_scope="psp_reconciliation",
                            discrepancy_type="missing_in_psp",
                            reference_id=psp_id,
                            expected_amount=Decimal("0.00"),
                            actual_amount=p.gross_amount,
                            delta_amount=-p.gross_amount,
                            currency=p.currency,
                            details="Internal captured payment missing from PSP settlement.",
                        )
                    )

        # 2. Internal Ledger Consistency Checks (separated from PSP discrepancies)
        for p in captured_payments:
            p_entries = ledger_by_payment.get(p.id, [])
            capture_sum = sum(
                (e.amount for e in p_entries if e.entry_type == "charge_capture"),
                Decimal("0.00"),
            )
            if capture_sum != p.gross_amount:
                discrepancies.append(
                    ReconciliationDiscrepancy(
                        discrepancy_scope="internal_ledger",
                        discrepancy_type="payment_ledger_mismatch",
                        reference_id=str(p.id),
                        expected_amount=p.gross_amount,
                        actual_amount=capture_sum,
                        delta_amount=p.gross_amount - capture_sum,
                        currency=p.currency,
                        details=(
                            "Captured payment gross_amount does not match "
                            "ledger charge_capture."
                        ),
                    )
                )
            else:
                credit_split = sum(
                    (
                        e.amount
                        for e in p_entries
                        if e.entry_type
                        in {
                            "platform_fee",
                            "psp_fee",
                            "tax_withholding",
                            "shop_earning",
                            "chair_rent_split",
                            "staff_commission",
                        }
                    ),
                    Decimal("0.00"),
                )
                if p_entries and credit_split != capture_sum:
                    discrepancies.append(
                        ReconciliationDiscrepancy(
                            discrepancy_scope="internal_ledger",
                            discrepancy_type="unbalanced_ledger_split",
                            reference_id=str(p.id),
                            expected_amount=capture_sum,
                            actual_amount=credit_split,
                            delta_amount=capture_sum - credit_split,
                            currency=p.currency,
                            details="Ledger fee/earning splits do not sum to charge_capture.",
                        )
                    )

        psp_count = sum(
            1 for d in discrepancies if d.discrepancy_scope == "psp_reconciliation"
        )
        ledger_count = sum(
            1 for d in discrepancies if d.discrepancy_scope == "internal_ledger"
        )
        run_status = "has_discrepancies" if discrepancies else "completed"

        run = ReconciliationRun(
            psp_provider=payload.psp_provider,
            shop_id=payload.shop_id,
            period_start=payload.period_start,
            period_end=payload.period_end,
            psp_total_gross=psp_total,
            internal_payment_total_gross=internal_payment_total,
            internal_ledger_net_total=internal_ledger_net,
            psp_discrepancy_count=psp_count,
            ledger_discrepancy_count=ledger_count,
            status=run_status,
            triggered_by_user_id=actor_user_id,
        )
        self.db.add(run)
        self.db.flush()

        for disc in discrepancies:
            disc.run_id = run.id
            self.db.add(disc)

        self._record_audit(
            actor_user_id=actor_user_id,
            action="reconciliation.run.created",
            entity_type="reconciliation_run",
            entity_id=str(run.id),
            correlation_id=correlation_id,
            reason=f"PSP={payload.psp_provider} reconciliation run",
            before_state=None,
            after_state={
                "status": run.status,
                "psp_discrepancy_count": psp_count,
                "ledger_discrepancy_count": ledger_count,
            },
            shop_id=payload.shop_id,
        )
        self.db.commit()
        self.db.refresh(run)
        saved_discrepancies = list(
            self.db.scalars(
                select(ReconciliationDiscrepancy).where(
                    ReconciliationDiscrepancy.run_id == run.id
                )
            ).all()
        )
        return run, saved_discrepancies

    def list_reconciliation_runs(self) -> list[ReconciliationRun]:
        return list(
            self.db.scalars(
                select(ReconciliationRun).order_by(ReconciliationRun.created_at.desc()).limit(50)
            ).all()
        )

    def get_reconciliation_run(
        self, *, run_id: UUID
    ) -> tuple[ReconciliationRun, list[ReconciliationDiscrepancy]]:
        run = self.db.scalar(select(ReconciliationRun).where(ReconciliationRun.id == run_id))
        if run is None:
            raise AppAPIError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="RECONCILIATION_RUN_NOT_FOUND",
                message="Reconciliation run not found.",
            )
        discs = list(
            self.db.scalars(
                select(ReconciliationDiscrepancy).where(
                    ReconciliationDiscrepancy.run_id == run.id
                )
            ).all()
        )
        return run, discs

    def resolve_discrepancy(
        self,
        *,
        run_id: UUID,
        discrepancy_id: UUID,
        payload: DiscrepancyResolveRequest,
        actor_user_id: UUID,
        correlation_id: str,
    ) -> ReconciliationDiscrepancy:
        disc = self.db.scalar(
            select(ReconciliationDiscrepancy).where(
                ReconciliationDiscrepancy.id == discrepancy_id,
                ReconciliationDiscrepancy.run_id == run_id,
            )
        )
        if disc is None:
            raise AppAPIError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="DISCREPANCY_NOT_FOUND",
                message="Reconciliation discrepancy not found.",
            )
        before_status = disc.status
        disc.status = payload.decision
        disc.resolution_note = payload.reason
        disc.resolved_by_user_id = actor_user_id
        disc.resolved_at = datetime.now(UTC)
        self.db.flush()

        remaining_open = self.db.scalar(
            select(func.count(ReconciliationDiscrepancy.id)).where(
                ReconciliationDiscrepancy.run_id == run_id,
                ReconciliationDiscrepancy.status == "open",
            )
        )
        if remaining_open == 0:
            run = self.db.scalar(select(ReconciliationRun).where(ReconciliationRun.id == run_id))
            if run is not None:
                run.status = "resolved"

        self._record_audit(
            actor_user_id=actor_user_id,
            action="reconciliation.discrepancy.resolved",
            entity_type="reconciliation_discrepancy",
            entity_id=str(disc.id),
            correlation_id=correlation_id,
            reason=payload.reason,
            before_state={"status": before_status},
            after_state={"status": disc.status, "scope": disc.discrepancy_scope},
        )
        self.db.commit()
        self.db.refresh(disc)
        return disc

    # --- Support Tickets ---

    def create_support_ticket(
        self,
        *,
        payload: SupportTicketCreateRequest,
        requester_user_id: UUID,
    ) -> SupportTicket:
        ticket = SupportTicket(
            requester_user_id=requester_user_id,
            shop_id=payload.shop_id,
            category=payload.category,
            subject=payload.subject,
            description=payload.description,
            status="open",
        )
        self.db.add(ticket)
        self.db.commit()
        self.db.refresh(ticket)
        return ticket

    def list_support_tickets(self, *, status_filter: str | None = None) -> list[SupportTicket]:
        stmt = select(SupportTicket).order_by(SupportTicket.created_at.desc()).limit(100)
        if status_filter:
            stmt = stmt.where(SupportTicket.status == status_filter)
        return list(self.db.scalars(stmt).all())

    def resolve_support_ticket(
        self,
        *,
        ticket_id: UUID,
        payload: SupportTicketResolveRequest,
        actor_user_id: UUID,
        correlation_id: str,
    ) -> SupportTicket:
        ticket = self.db.scalar(select(SupportTicket).where(SupportTicket.id == ticket_id))
        if ticket is None:
            raise AppAPIError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="SUPPORT_TICKET_NOT_FOUND",
                message="Support ticket not found.",
            )
        before_status = ticket.status
        ticket.status = payload.status
        ticket.resolution_note = payload.reason
        if payload.status in {"resolved", "rejected"}:
            ticket.resolved_by_user_id = actor_user_id
            ticket.resolved_at = datetime.now(UTC)
        else:
            ticket.assigned_to_user_id = actor_user_id

        self._record_audit(
            actor_user_id=actor_user_id,
            action="support.ticket.updated",
            entity_type="support_ticket",
            entity_id=str(ticket.id),
            correlation_id=correlation_id,
            reason=payload.reason,
            before_state={"status": before_status},
            after_state={"status": ticket.status},
            shop_id=ticket.shop_id,
        )
        self.db.commit()
        self.db.refresh(ticket)
        return ticket

    # --- Platform Abuse & Suspicious Activity Queue ---

    def scan_and_list_abuse_cases(self) -> list[AbuseCase]:
        # Detect open chargebacks
        open_chargebacks = list(
            self.db.scalars(
                select(Chargeback).where(Chargeback.status == "opened")
            ).all()
        )
        for cb in open_chargebacks:
            exists = self.db.scalar(
                select(AbuseCase).where(
                    AbuseCase.subject_type == "shop",
                    AbuseCase.subject_id == cb.shop_id,
                    AbuseCase.signal_type == "open_chargeback",
                    AbuseCase.status.in_(["open", "under_review"]),
                )
            )
            if exists is None:
                self.db.add(
                    AbuseCase(
                        subject_type="shop",
                        subject_id=cb.shop_id,
                        signal_type="open_chargeback",
                        severity="high",
                        evidence={"chargeback_id": str(cb.id), "amount": str(cb.amount)},
                        status="open",
                    )
                )

        # Detect high-severity trust risk events
        high_risk_events = list(
            self.db.scalars(
                select(TrustRiskEvent).where(
                    TrustRiskEvent.status == "active",
                    TrustRiskEvent.severity_points >= Decimal("15.00"),
                )
            ).all()
        )
        for ev in high_risk_events:
            exists = self.db.scalar(
                select(AbuseCase).where(
                    AbuseCase.subject_type == "user",
                    AbuseCase.subject_id == ev.customer_user_id,
                    AbuseCase.signal_type == ev.event_type,
                    AbuseCase.status.in_(["open", "under_review"]),
                )
            )
            if exists is None:
                self.db.add(
                    AbuseCase(
                        subject_type="user",
                        subject_id=ev.customer_user_id,
                        signal_type=ev.event_type,
                        severity="high" if ev.severity_points >= Decimal("25.00") else "medium",
                        evidence={"risk_event_id": str(ev.id), "shop_id": str(ev.shop_id)},
                        status="open",
                    )
                )

        # Detect shops with open shop reports
        open_shop_reports = list(
            self.db.scalars(
                select(ShopReport).where(ShopReport.status == "open")
            ).all()
        )
        for sr in open_shop_reports:
            exists = self.db.scalar(
                select(AbuseCase).where(
                    AbuseCase.subject_type == "shop",
                    AbuseCase.subject_id == sr.shop_id,
                    AbuseCase.signal_type == "shop_abuse_report",
                    AbuseCase.status.in_(["open", "under_review"]),
                )
            )
            if exists is None:
                self.db.add(
                    AbuseCase(
                        subject_type="shop",
                        subject_id=sr.shop_id,
                        signal_type="shop_abuse_report",
                        severity="medium",
                        evidence={"shop_report_id": str(sr.id), "reason": sr.reason},
                        status="open",
                    )
                )

        self.db.commit()
        return list(
            self.db.scalars(
                select(AbuseCase).order_by(AbuseCase.created_at.desc()).limit(100)
            ).all()
        )

    def decide_abuse_case(
        self,
        *,
        case_id: UUID,
        payload: AbuseCaseDecideRequest,
        actor_user_id: UUID,
        correlation_id: str,
    ) -> AbuseCase:
        case = self.db.scalar(select(AbuseCase).where(AbuseCase.id == case_id))
        if case is None:
            raise AppAPIError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="ABUSE_CASE_NOT_FOUND",
                message="Abuse case not found.",
            )
        before_status = case.status
        case.status = payload.decision
        case.resolution_note = payload.reason
        if payload.decision in {"action_taken", "dismissed"}:
            case.resolved_by_user_id = actor_user_id
            case.resolved_at = datetime.now(UTC)

        if payload.decision == "action_taken" and payload.suspend_subject:
            if case.subject_type == "shop":
                shop = self.db.scalar(select(Shop).where(Shop.id == case.subject_id))
                if shop is not None:
                    shop.approval_status = "suspended"
            elif case.subject_type == "user":
                user = self.db.scalar(select(User).where(User.id == case.subject_id))
                if user is not None:
                    user.status = "suspended"

        self._record_audit(
            actor_user_id=actor_user_id,
            action="abuse.case.decided",
            entity_type="abuse_case",
            entity_id=str(case.id),
            correlation_id=correlation_id,
            reason=payload.reason,
            before_state={"status": before_status},
            after_state={
                "status": case.status,
                "suspend_subject": payload.suspend_subject,
            },
            shop_id=case.subject_id if case.subject_type == "shop" else None,
        )
        self.db.commit()
        self.db.refresh(case)
        return case

    # --- Shop & Platform Analytics (Non-locking / Aggregated) ---

    def refresh_shop_daily_metrics(self, *, shop_id: UUID) -> None:
        """Recompute daily aggregate metrics without locking operational bookings."""
        bookings = list(
            self.db.scalars(select(Booking).where(Booking.shop_id == shop_id)).all()
        )
        payments = list(
            self.db.scalars(
                select(Payment).where(
                    Payment.shop_id == shop_id,
                    Payment.status.in_(["captured", "partially_refunded", "refunded"]),
                )
            ).all()
        )
        cash_payments = list(
            self.db.scalars(
                select(CashPayment).where(
                    CashPayment.shop_id == shop_id,
                    CashPayment.status == "collected",
                )
            ).all()
        )

        by_date: dict[date, dict[str, Any]] = defaultdict(
            lambda: {
                "completed": 0,
                "cancelled": 0,
                "no_show": 0,
                "revenue": Decimal("0.00"),
            }
        )
        for b in bookings:
            d = b.start_at.date()
            if b.status == "completed":
                by_date[d]["completed"] += 1
            elif b.status in {"cancelled_by_customer", "cancelled_by_shop"}:
                by_date[d]["cancelled"] += 1
            elif b.status == "no_show":
                by_date[d]["no_show"] += 1

        for p in payments:
            d = (p.captured_at or p.created_at).date()
            by_date[d]["revenue"] += p.gross_amount

        for cp in cash_payments:
            d = (cp.collected_at or cp.created_at).date()
            by_date[d]["revenue"] += cp.gross_amount

        for metric_date, vals in by_date.items():
            existing = self.db.scalar(
                select(ShopDailyMetric).where(
                    ShopDailyMetric.shop_id == shop_id,
                    ShopDailyMetric.metric_date == metric_date,
                )
            )
            if existing is None:
                self.db.add(
                    ShopDailyMetric(
                        shop_id=shop_id,
                        metric_date=metric_date,
                        completed_bookings=vals["completed"],
                        cancelled_bookings=vals["cancelled"],
                        no_show_bookings=vals["no_show"],
                        gross_revenue=vals["revenue"],
                    )
                )
            else:
                existing.completed_bookings = vals["completed"]
                existing.cancelled_bookings = vals["cancelled"]
                existing.no_show_bookings = vals["no_show"]
                existing.gross_revenue = vals["revenue"]
                existing.updated_at = datetime.now(UTC)
        self.db.commit()

    def get_shop_dashboard(
        self,
        *,
        shop_id: UUID,
        period_start: date | None = None,
        period_end: date | None = None,
    ) -> ShopDashboardResponse:
        shop = self.db.scalar(select(Shop).where(Shop.id == shop_id))
        if shop is None:
            raise AppAPIError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="SHOP_NOT_FOUND",
                message="Shop not found.",
            )

        self.refresh_shop_daily_metrics(shop_id=shop_id)

        today = datetime.now(UTC).date()
        start_d = period_start or (today - timedelta(days=30))
        end_d = period_end or today

        metrics = list(
            self.db.scalars(
                select(ShopDailyMetric).where(
                    ShopDailyMetric.shop_id == shop_id,
                    ShopDailyMetric.metric_date >= start_d,
                    ShopDailyMetric.metric_date <= end_d,
                )
            ).all()
        )
        completed = sum(m.completed_bookings for m in metrics)
        cancelled = sum(m.cancelled_bookings for m in metrics)
        no_show = sum(m.no_show_bookings for m in metrics)
        gross_revenue = sum((m.gross_revenue for m in metrics), Decimal("0.00"))

        ledger_entries = list(
            self.db.scalars(
                select(LedgerEntry).where(
                    LedgerEntry.shop_id == shop_id,
                    LedgerEntry.entry_type.in_(["charge_capture", "cash_collection"]),
                )
            ).all()
        )
        ledger_verified_revenue = sum(
            (
                e.amount
                for e in ledger_entries
                if start_d <= e.created_at.date() <= end_d
            ),
            Decimal("0.00"),
        )

        # Popular services, hair models, and peak hours
        bookings = list(
            self.db.scalars(
                select(Booking).where(Booking.shop_id == shop_id)
            ).all()
        )
        filtered_bookings = [
            b for b in bookings if start_d <= b.start_at.date() <= end_d
        ]
        booking_ids = {b.id for b in filtered_bookings}

        items = list(
            self.db.scalars(
                select(BookingItem).where(BookingItem.shop_id == shop_id)
            ).all()
        )
        service_counts: dict[tuple[UUID, str], dict[str, Any]] = defaultdict(
            lambda: {"count": 0, "revenue": Decimal("0.00")}
        )
        for item in items:
            if item.booking_id in booking_ids:
                key = (item.service_id, item.service_name_snapshot)
                service_counts[key]["count"] += 1
                service_counts[key]["revenue"] += item.unit_price_snapshot

        popular_services = [
            PopularServiceMetric(
                service_id=svc_id,
                service_name=svc_name,
                booking_count=vals["count"],
                revenue=vals["revenue"],
            )
            for (svc_id, svc_name), vals in sorted(
                service_counts.items(), key=lambda kv: kv[1]["count"], reverse=True
            )[:10]
        ]

        hair_model_counts: dict[str, int] = defaultdict(int)
        hour_counts: dict[int, int] = defaultdict(int)
        tz = ZoneInfo(shop.timezone)
        for b in filtered_bookings:
            if b.hair_model_snapshot and isinstance(b.hair_model_snapshot, dict):
                model_name = str(
                    b.hair_model_snapshot.get("name")
                    or b.hair_model_snapshot.get("title")
                    or "Unspecified"
                )
                hair_model_counts[model_name] += 1
            local_dt = (
                b.start_at.replace(tzinfo=UTC).astimezone(tz)
                if b.start_at.tzinfo is None
                else b.start_at.astimezone(tz)
            )
            hour_counts[local_dt.hour] += 1

        popular_hair_models = [
            PopularHairModelMetric(model_name=name, booking_count=cnt)
            for name, cnt in sorted(
                hair_model_counts.items(), key=lambda kv: kv[1], reverse=True
            )[:10]
        ]
        peak_hours = [
            PeakHourMetric(hour_of_day=hr, booking_count=cnt)
            for hr, cnt in sorted(hour_counts.items(), key=lambda kv: kv[1], reverse=True)
        ]

        return ShopDashboardResponse(
            shop_id=shop_id,
            period_start=start_d,
            period_end=end_d,
            completed_bookings=completed,
            cancelled_bookings=cancelled,
            no_show_bookings=no_show,
            gross_revenue=gross_revenue,
            ledger_verified_revenue=ledger_verified_revenue,
            currency="TRY",
            popular_services=popular_services,
            popular_hair_models=popular_hair_models,
            peak_hours=peak_hours,
        )

    def get_staff_performance(self, *, shop_id: UUID) -> StaffPerformanceResponse:
        staff_list = list(
            self.db.scalars(
                select(StaffProfile).where(StaffProfile.shop_id == shop_id)
            ).all()
        )
        bookings = list(
            self.db.scalars(select(Booking).where(Booking.shop_id == shop_id)).all()
        )
        reviews = list(
            self.db.scalars(
                select(Review).where(
                    Review.shop_id == shop_id, Review.status == "published"
                )
            ).all()
        )
        booking_staff_map = {b.id: b.staff_profile_id for b in bookings}

        result: list[StaffPerformanceItem] = []
        for sp in staff_list:
            sp_bookings = [b for b in bookings if b.staff_profile_id == sp.id]
            completed = sum(1 for b in sp_bookings if b.status == "completed")
            cancelled = sum(
                1
                for b in sp_bookings
                if b.status in {"cancelled_by_customer", "cancelled_by_shop"}
            )
            no_show = sum(1 for b in sp_bookings if b.status == "no_show")
            revenue = sum(
                (b.subtotal_amount for b in sp_bookings if b.status == "completed"),
                Decimal("0.00"),
            )
            sp_reviews = [
                r for r in reviews if booking_staff_map.get(r.booking_id) == sp.id
            ]
            avg_rating = (
                (
                    Decimal(sum(r.rating for r in sp_reviews))
                    / Decimal(len(sp_reviews))
                ).quantize(Decimal("0.01"))
                if sp_reviews
                else None
            )
            result.append(
                StaffPerformanceItem(
                    staff_profile_id=sp.id,
                    display_name=sp.display_name,
                    completed_bookings=completed,
                    cancelled_bookings=cancelled,
                    no_show_bookings=no_show,
                    gross_revenue=revenue,
                    average_rating=avg_rating,
                    review_count=len(sp_reviews),
                )
            )
        return StaffPerformanceResponse(shop_id=shop_id, staff=result)

    def get_shop_loyalty_analytics(self, *, shop_id: UUID) -> ShopLoyaltyAnalyticsResponse:
        accounts = list(
            self.db.scalars(
                select(LoyaltyAccount)
                .where(LoyaltyAccount.shop_id == shop_id)
                .order_by(LoyaltyAccount.points_balance.desc())
            ).all()
        )
        user_ids = [a.customer_user_id for a in accounts[:10]]
        users_by_id = (
            {
                u.id: u
                for u in self.db.scalars(
                    select(User).where(User.id.in_(user_ids))
                ).all()
            }
            if user_ids
            else {}
        )
        account_customer = {a.id: a.customer_user_id for a in accounts}
        txns = list(
            self.db.scalars(
                select(LoyaltyTransaction).where(LoyaltyTransaction.shop_id == shop_id)
            ).all()
        )
        earned_by_customer: dict[UUID, int] = defaultdict(int)
        total_earned = 0
        total_redeemed = 0
        for txn in txns:
            if txn.points_delta > 0:
                cid = account_customer.get(txn.loyalty_account_id)
                if cid is not None:
                    earned_by_customer[cid] += txn.points_delta
                total_earned += txn.points_delta
            elif txn.points_delta < 0:
                total_redeemed += abs(txn.points_delta)

        top_customers = [
            LoyalCustomerMetric(
                customer_user_id=a.customer_user_id,
                masked_display_name=mask_display_name(
                    users_by_id[a.customer_user_id].display_name
                    if a.customer_user_id in users_by_id
                    else None
                ),
                points_balance=a.points_balance,
                lifetime_earned=earned_by_customer.get(a.customer_user_id, a.points_balance),
            )
            for a in accounts[:10]
        ]

        rewards = {
            r.id: r.name
            for r in self.db.scalars(
                select(LoyaltyReward).where(LoyaltyReward.shop_id == shop_id)
            ).all()
        }
        redemptions = list(
            self.db.scalars(
                select(LoyaltyRedemption).where(LoyaltyRedemption.shop_id == shop_id)
            ).all()
        )
        redemption_counts: dict[UUID, int] = defaultdict(int)
        for red in redemptions:
            redemption_counts[red.reward_id] += 1

        reward_metrics = [
            RewardRedemptionMetric(
                reward_id=rid,
                reward_title=rewards.get(rid, "Reward"),
                redemption_count=cnt,
            )
            for rid, cnt in sorted(
                redemption_counts.items(), key=lambda kv: kv[1], reverse=True
            )
        ]
        return ShopLoyaltyAnalyticsResponse(
            shop_id=shop_id,
            active_accounts=len(accounts),
            total_points_earned=total_earned,
            total_points_redeemed=total_redeemed,
            top_customers=top_customers,
            reward_redemptions=reward_metrics,
        )

    def get_platform_overview(self) -> PlatformAnalyticsOverviewResponse:
        total_shops = self.db.scalar(select(func.count(Shop.id))) or 0
        approved_shops = (
            self.db.scalar(
                select(func.count(Shop.id)).where(Shop.approval_status == "approved")
            )
            or 0
        )
        suspended_shops = (
            self.db.scalar(
                select(func.count(Shop.id)).where(Shop.approval_status == "suspended")
            )
            or 0
        )
        completed_bookings = (
            self.db.scalar(
                select(func.count(Booking.id)).where(Booking.status == "completed")
            )
            or 0
        )
        cancelled_bookings = (
            self.db.scalar(
                select(func.count(Booking.id)).where(
                    Booking.status.in_(["cancelled_by_customer", "cancelled_by_shop"])
                )
            )
            or 0
        )
        no_show_bookings = (
            self.db.scalar(
                select(func.count(Booking.id)).where(Booking.status == "no_show")
            )
            or 0
        )
        gross_volume = self.db.scalar(
            select(func.coalesce(func.sum(Payment.gross_amount), Decimal("0.00"))).where(
                Payment.status.in_(["captured", "partially_refunded", "refunded"])
            )
        ) or Decimal("0.00")
        open_support = (
            self.db.scalar(
                select(func.count(SupportTicket.id)).where(
                    SupportTicket.status.in_(["open", "in_progress"])
                )
            )
            or 0
        )
        open_abuse = (
            self.db.scalar(
                select(func.count(AbuseCase.id)).where(
                    AbuseCase.status.in_(["open", "under_review"])
                )
            )
            or 0
        )
        return PlatformAnalyticsOverviewResponse(
            total_shops=total_shops,
            approved_shops=approved_shops,
            suspended_shops=suspended_shops,
            completed_bookings=completed_bookings,
            cancelled_bookings=cancelled_bookings,
            no_show_bookings=no_show_bookings,
            gross_payment_volume=gross_volume,
            open_support_tickets=open_support,
            open_abuse_cases=open_abuse,
        )

    # --- Secure, Masked, Rate-Limited, Time-Limited CSV Exports ---

    def create_export_job(
        self,
        *,
        payload: ExportCreateRequest,
        actor_user_id: UUID,
        correlation_id: str,
        is_shop_scoped: bool = False,
    ) -> tuple[ExportJob, str]:
        if is_shop_scoped and payload.shop_id is None:
            raise AppAPIError(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                code="SHOP_ID_REQUIRED",
                message="shop_id is required for shop-scoped exports.",
            )

        self.rate_limiter.check_and_record(
            key=str(actor_user_id),
            rule=RateLimitRule(
                scope="export",
                limit=self.settings.export_rate_limit_per_15m,
                window_seconds=900,
            ),
        )

        buf = io.StringIO()
        writer = csv.writer(buf)
        row_count = 0

        if payload.export_type in {"bookings", "shop_analytics"}:
            writer.writerow(
                [
                    "booking_id_masked",
                    "shop_id",
                    "customer_masked",
                    "status",
                    "start_at",
                    "subtotal_amount",
                    "currency",
                ]
            )
            stmt = select(Booking).order_by(Booking.start_at.desc()).limit(500)
            if payload.shop_id:
                stmt = stmt.where(Booking.shop_id == payload.shop_id)
            for b in self.db.scalars(stmt).all():
                writer.writerow(
                    [
                        f"{str(b.id)[:8]}***",
                        str(b.shop_id),
                        f"user_{str(b.customer_user_id)[:6]}***",
                        b.status,
                        b.start_at.isoformat(),
                        str(b.subtotal_amount),
                        b.currency,
                    ]
                )
                row_count += 1
        elif payload.export_type == "reconciliation":
            writer.writerow(
                [
                    "run_id",
                    "psp_provider",
                    "psp_total_gross",
                    "internal_payment_total_gross",
                    "internal_ledger_net_total",
                    "psp_discrepancies",
                    "ledger_discrepancies",
                    "status",
                ]
            )
            for run in self.list_reconciliation_runs():
                writer.writerow(
                    [
                        str(run.id),
                        run.psp_provider,
                        str(run.psp_total_gross),
                        str(run.internal_payment_total_gross),
                        str(run.internal_ledger_net_total),
                        run.psp_discrepancy_count,
                        run.ledger_discrepancy_count,
                        run.status,
                    ]
                )
                row_count += 1
        else:  # audit_logs
            writer.writerow(
                [
                    "audit_id",
                    "actor_masked",
                    "action",
                    "entity_type",
                    "entity_id",
                    "correlation_id",
                    "reason",
                    "created_at",
                ]
            )
            for log in self.list_audit_logs(shop_id=payload.shop_id, limit=500):
                writer.writerow(
                    [
                        str(log.id),
                        f"user_{str(log.actor_user_id)[:6]}***"
                        if log.actor_user_id
                        else "system",
                        log.action,
                        log.entity_type,
                        log.entity_id,
                        log.correlation_id,
                        log.reason or "",
                        log.created_at.isoformat(),
                    ]
                )
                row_count += 1

        expires_at = datetime.now(UTC) + timedelta(
            seconds=self.settings.export_signed_url_ttl_seconds
        )
        job = ExportJob(
            requested_by_user_id=actor_user_id,
            shop_id=payload.shop_id,
            export_type=payload.export_type,
            row_count=row_count,
            csv_content=buf.getvalue(),
            reason=payload.reason,
            correlation_id=correlation_id,
            expires_at=expires_at,
        )
        self.db.add(job)
        self.db.flush()

        expires_ts = int(expires_at.timestamp())
        sig = _sign_export_token(
            export_id=job.id,
            expires_ts=expires_ts,
            secret=self.settings.media_signing_secret,
        )
        download_url = (
            f"/api/v1/admin/exports/{job.id}/download?expires={expires_ts}&token={sig}"
        )

        self._record_audit(
            actor_user_id=actor_user_id,
            action="export.job.created",
            entity_type="export_job",
            entity_id=str(job.id),
            correlation_id=correlation_id,
            reason=payload.reason,
            before_state=None,
            after_state={
                "export_type": payload.export_type,
                "row_count": row_count,
                "expires_at": expires_at.isoformat(),
            },
            shop_id=payload.shop_id,
        )
        self.db.commit()
        self.db.refresh(job)
        return job, download_url

    def download_export_job(
        self,
        *,
        export_id: UUID,
        expires: int,
        token: str,
        actor_user_id: UUID,
        correlation_id: str,
    ) -> ExportJob:
        expected_sig = _sign_export_token(
            export_id=export_id,
            expires_ts=expires,
            secret=self.settings.media_signing_secret,
        )
        if not hmac.compare_digest(expected_sig, token):
            raise AppAPIError(
                status_code=status.HTTP_403_FORBIDDEN,
                code="INVALID_EXPORT_TOKEN",
                message="Invalid export download signature.",
            )
        now_ts = int(datetime.now(UTC).timestamp())
        if now_ts > expires:
            raise AppAPIError(
                status_code=status.HTTP_410_GONE,
                code="EXPORT_LINK_EXPIRED",
                message="Export download link has expired.",
            )
        job = self.db.scalar(select(ExportJob).where(ExportJob.id == export_id))
        if job is None:
            raise AppAPIError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="EXPORT_NOT_FOUND",
                message="Export job not found.",
            )
        if job.requested_by_user_id != actor_user_id:
            raise AppAPIError(
                status_code=status.HTTP_403_FORBIDDEN,
                code="EXPORT_ACCESS_DENIED",
                message="Only the requesting actor can download this export.",
            )

        job.downloaded_at = datetime.now(UTC)
        self._record_audit(
            actor_user_id=actor_user_id,
            action="export.job.downloaded",
            entity_type="export_job",
            entity_id=str(job.id),
            correlation_id=correlation_id,
            reason=job.reason,
            before_state=None,
            after_state={"export_type": job.export_type, "row_count": job.row_count},
            shop_id=job.shop_id,
        )
        self.db.commit()
        return job
