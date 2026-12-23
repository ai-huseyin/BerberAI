"""Service layer for Phase 11 trust policies, risk events, disputes, exemptions, and loyalty."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any
from uuid import UUID, uuid4

from fastapi import status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.api_standards import AppAPIError, MoneyAmount
from app.db.base import utc_now
from app.modules.admin.models import AuditLog
from app.modules.bookings.models import Booking, OutboxEvent
from app.modules.services.models import Service
from app.modules.shops.models import Shop, ShopMembership
from app.modules.shops.permissions import ShopPermission, has_shop_permission
from app.modules.trust_loyalty.models import (
    CustomerExemption,
    LoyaltyAccount,
    LoyaltyRedemption,
    LoyaltyReward,
    LoyaltyTransaction,
    ShopTrustPolicy,
    TrustDispute,
    TrustRiskEvent,
)
from app.modules.trust_loyalty.schemas import (
    BehaviorRuleItem,
    CustomerExemptionCreateRequest,
    CustomerExemptionListResponse,
    CustomerExemptionResponse,
    CustomerTrustSummaryResponse,
    DepositEvaluationResponse,
    LoyaltyAccountListResponse,
    LoyaltyAccountResponse,
    LoyaltyRedeemRequest,
    LoyaltyRedemptionResponse,
    LoyaltyRewardCreateRequest,
    LoyaltyRewardResponse,
    LoyaltySummaryResponse,
    LoyaltyTransactionResponse,
    ShopTrustPolicyResponse,
    ShopTrustPolicyUpdateRequest,
    TrustDisputeCreateRequest,
    TrustDisputeListResponse,
    TrustDisputeResolveRequest,
    TrustDisputeResponse,
    TrustRiskEventPublicResponse,
)

DEFAULT_FREE_CANCEL_MINUTES = 120
DEFAULT_RESCHEDULE_MINUTES = 120
DEFAULT_MAX_RESCHEDULES = 1
DEFAULT_LATE_TOLERANCE_MINUTES = 10
DEFAULT_DEPOSIT_MODE = "risk_based"
DEFAULT_DEPOSIT_RATE = Decimal("0.2000")
DEFAULT_RISK_NOSHOW_THRESHOLD = 2
DEFAULT_RISK_TRUST_THRESHOLD = Decimal("70.00")
DEFAULT_RISK_TTL_DAYS = 90
DEFAULT_LOYALTY_RATE = Decimal("0.10")
DEFAULT_LOYALTY_EXPIRY_DAYS = 365
DEFAULT_LOYALTY_DAILY_CAP = 500


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


class TrustLoyaltyService:
    """Authoritative domain service for cancellation/no-show policies, trust, and loyalty."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def _get_shop_or_404(self, shop_id: UUID) -> Shop:
        shop = self.db.get(Shop, shop_id)
        if shop is None:
            raise AppAPIError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="SHOP_NOT_FOUND",
                message="Shop not found.",
            )
        return shop

    def _assert_shop_manager(self, shop_id: UUID, actor_user_id: UUID) -> ShopMembership:
        membership = self.db.scalar(
            select(ShopMembership).where(
                ShopMembership.shop_id == shop_id,
                ShopMembership.user_id == actor_user_id,
                ShopMembership.status == "active",
            )
        )
        if membership is None or not (
            has_shop_permission(membership.role, ShopPermission.BOOKING_MANAGE_ANY)
            or has_shop_permission(membership.role, ShopPermission.SHOP_UPDATE_PROFILE)
        ):
            raise AppAPIError(
                status_code=status.HTTP_403_FORBIDDEN,
                code="FORBIDDEN",
                message="You do not have permission to manage shop trust or loyalty settings.",
            )
        return membership

    def _get_or_create_loyalty_account(
        self, shop_id: UUID, customer_user_id: UUID
    ) -> LoyaltyAccount:
        account = self.db.scalar(
            select(LoyaltyAccount).where(
                LoyaltyAccount.shop_id == shop_id,
                LoyaltyAccount.customer_user_id == customer_user_id,
            )
        )
        if account is None:
            account = LoyaltyAccount(
                shop_id=shop_id,
                customer_user_id=customer_user_id,
                points_balance=0,
                trust_score=Decimal("100.00"),
                no_show_count=0,
                late_cancel_count=0,
            )
            self.db.add(account)
            self.db.flush()
        return account

    def get_policy_record(self, shop_id: UUID) -> ShopTrustPolicy | None:
        return self.db.scalar(select(ShopTrustPolicy).where(ShopTrustPolicy.shop_id == shop_id))

    def get_shop_policy(self, shop_id: UUID) -> ShopTrustPolicyResponse:
        shop = self._get_shop_or_404(shop_id)
        policy = self.get_policy_record(shop_id)
        if policy is None:
            return ShopTrustPolicyResponse(
                shop_id=shop.id,
                free_cancel_before_minutes=DEFAULT_FREE_CANCEL_MINUTES,
                reschedule_before_minutes=DEFAULT_RESCHEDULE_MINUTES,
                max_reschedules_per_booking=DEFAULT_MAX_RESCHEDULES,
                late_tolerance_minutes=DEFAULT_LATE_TOLERANCE_MINUTES,
                deposit_mode="risk_based",
                deposit_rate=DEFAULT_DEPOSIT_RATE,
                risk_no_show_threshold=DEFAULT_RISK_NOSHOW_THRESHOLD,
                risk_trust_score_threshold=DEFAULT_RISK_TRUST_THRESHOLD,
                risk_event_ttl_days=DEFAULT_RISK_TTL_DAYS,
                loyalty_enabled=True,
                loyalty_points_per_currency=DEFAULT_LOYALTY_RATE,
                loyalty_point_expiry_days=DEFAULT_LOYALTY_EXPIRY_DAYS,
                loyalty_daily_earn_cap=DEFAULT_LOYALTY_DAILY_CAP,
                updated_at=shop.updated_at,
            )
        return self._to_policy_response(policy)

    def upsert_shop_policy(
        self,
        shop_id: UUID,
        actor_user_id: UUID,
        payload: ShopTrustPolicyUpdateRequest,
        *,
        correlation_id: str | None = None,
    ) -> ShopTrustPolicyResponse:
        self._get_shop_or_404(shop_id)
        self._assert_shop_manager(shop_id, actor_user_id)
        corr_id = correlation_id or f"req-{uuid4()}"

        policy = self.get_policy_record(shop_id)
        before_state: dict[str, Any] | None = None
        if policy is None:
            policy = ShopTrustPolicy(shop_id=shop_id)
            self.db.add(policy)
        else:
            before_state = {
                "free_cancel_before_minutes": policy.free_cancel_before_minutes,
                "late_tolerance_minutes": policy.late_tolerance_minutes,
                "deposit_mode": policy.deposit_mode,
                "deposit_rate": str(policy.deposit_rate),
                "loyalty_enabled": policy.loyalty_enabled,
            }

        policy.free_cancel_before_minutes = payload.free_cancel_before_minutes
        policy.reschedule_before_minutes = payload.reschedule_before_minutes
        policy.max_reschedules_per_booking = payload.max_reschedules_per_booking
        policy.late_tolerance_minutes = payload.late_tolerance_minutes
        policy.deposit_mode = payload.deposit_mode
        policy.deposit_rate = payload.deposit_rate
        policy.risk_no_show_threshold = payload.risk_no_show_threshold
        policy.risk_trust_score_threshold = payload.risk_trust_score_threshold
        policy.risk_event_ttl_days = payload.risk_event_ttl_days
        policy.loyalty_enabled = payload.loyalty_enabled
        policy.loyalty_points_per_currency = payload.loyalty_points_per_currency
        policy.loyalty_point_expiry_days = payload.loyalty_point_expiry_days
        policy.loyalty_daily_earn_cap = payload.loyalty_daily_earn_cap
        policy.updated_by_user_id = actor_user_id
        self.db.flush()

        self.db.add(
            AuditLog(
                actor_user_id=actor_user_id,
                shop_id=shop_id,
                action="shop_trust_policy.updated",
                entity_type="shop_trust_policy",
                entity_id=str(policy.id),
                correlation_id=corr_id,
                before_state=before_state,
                after_state={
                    "free_cancel_before_minutes": policy.free_cancel_before_minutes,
                    "late_tolerance_minutes": policy.late_tolerance_minutes,
                    "deposit_mode": policy.deposit_mode,
                    "deposit_rate": str(policy.deposit_rate),
                    "loyalty_enabled": policy.loyalty_enabled,
                },
            )
        )
        self.db.commit()
        self.db.refresh(policy)
        return self._to_policy_response(policy)

    def _has_active_exemption(self, shop_id: UUID, customer_user_id: UUID, now: datetime) -> bool:
        exemptions = self.db.scalars(
            select(CustomerExemption).where(
                CustomerExemption.shop_id == shop_id,
                CustomerExemption.customer_user_id == customer_user_id,
                CustomerExemption.is_active.is_(True),
            )
        ).all()
        for ex in exemptions:
            if ex.expires_at is None or _ensure_utc(ex.expires_at) > now:
                return True
        return False

    def _active_risk_events(
        self, shop_id: UUID, customer_user_id: UUID, now: datetime
    ) -> list[TrustRiskEvent]:
        events = self.db.scalars(
            select(TrustRiskEvent)
            .where(
                TrustRiskEvent.shop_id == shop_id,
                TrustRiskEvent.customer_user_id == customer_user_id,
                TrustRiskEvent.status.in_(["active", "disputed"]),
            )
            .order_by(TrustRiskEvent.created_at.desc())
        ).all()
        active: list[TrustRiskEvent] = []
        for ev in events:
            if _ensure_utc(ev.expires_at) <= now:
                ev.status = "expired"
                ev.resolved_at = now
                continue
            active.append(ev)
        return active

    def evaluate_deposit_requirement(
        self,
        shop_id: UUID,
        customer_user_id: UUID,
        *,
        subtotal_amount: Decimal | None = None,
        now: datetime | None = None,
    ) -> DepositEvaluationResponse:
        ref_now = _ensure_utc(now or utc_now())
        shop = self._get_shop_or_404(shop_id)
        policy = self.get_shop_policy(shop_id)
        exemption_active = self._has_active_exemption(shop_id, customer_user_id, ref_now)

        deposit_required = False
        reason = "Bu randevu için kapora gerekmiyor."

        if exemption_active:
            deposit_required = False
            reason = "Daimi müşteri muafiyetiniz bulunduğu için kapora istenmiyor."
        elif policy.deposit_mode == "always":
            deposit_required = True
            reason = "İşletme politikası gereği tüm randevularda kapora uygulanmaktadır."
        elif policy.deposit_mode == "risk_based":
            active_events = self._active_risk_events(shop_id, customer_user_id, ref_now)
            noshow_events = [e for e in active_events if e.event_type == "no_show"]
            account = self.db.scalar(
                select(LoyaltyAccount).where(
                    LoyaltyAccount.shop_id == shop_id,
                    LoyaltyAccount.customer_user_id == customer_user_id,
                )
            )
            low_trust = (
                account is not None and account.trust_score < policy.risk_trust_score_threshold
            )
            if len(noshow_events) >= policy.risk_no_show_threshold or low_trust:
                deposit_required = True
                reason = (
                    "Son dönemdeki geç iptal veya gelmedi kayıtları nedeniyle "
                    "bu randevuda kapora şartı uygulanmaktadır."
                )

        deposit_amount: MoneyAmount | None = None
        if deposit_required and subtotal_amount is not None:
            amt = (subtotal_amount * policy.deposit_rate).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            deposit_amount = MoneyAmount(amount=amt, currency=shop.currency)

        return DepositEvaluationResponse(
            shop_id=shop_id,
            customer_user_id=customer_user_id,
            deposit_required=deposit_required,
            deposit_rate=policy.deposit_rate,
            deposit_amount=deposit_amount,
            reason=reason,
            exemption_active=exemption_active,
        )

    def get_customer_trust_summary(
        self,
        shop_id: UUID,
        customer_user_id: UUID,
        *,
        now: datetime | None = None,
    ) -> CustomerTrustSummaryResponse:
        ref_now = _ensure_utc(now or utc_now())
        policy = self.get_shop_policy(shop_id)
        account = self._get_or_create_loyalty_account(shop_id, customer_user_id)
        active_events = self._active_risk_events(shop_id, customer_user_id, ref_now)
        deposit_eval = self.evaluate_deposit_requirement(shop_id, customer_user_id, now=ref_now)

        if deposit_eval.deposit_required:
            status_label: str = "deposit_required"
        elif len(active_events) > 0:
            status_label = "caution"
        else:
            status_label = "good_standing"

        rules = [
            BehaviorRuleItem(
                code="free_cancel",
                title="Ücretsiz İptal Penceresi",
                description=(
                    f"Randevu saatinden en geç {policy.free_cancel_before_minutes} dakika "
                    "öncesine kadar ücretsiz iptal edebilirsiniz."
                ),
            ),
            BehaviorRuleItem(
                code="reschedule",
                title="Bir Defalık Erteleme",
                description=(
                    f"Onaylı randevunuzu başlangıçtan {policy.reschedule_before_minutes} dakika "
                    "öncesine kadar 1 kez uygun bir saate erteleyebilirsiniz."
                ),
            ),
            BehaviorRuleItem(
                code="late_tolerance",
                title="Geç Kalma Toleransı",
                description=(
                    f"Randevu saatinden itibaren {policy.late_tolerance_minutes} dakika "
                    "bekleme süreniz vardır. Bu süre dolmadan no-show işaretlenmez."
                ),
            ),
            BehaviorRuleItem(
                code="dispute_right",
                title="İtiraz ve Süre Sınırı",
                description=(
                    f"Risk kayıtları {policy.risk_event_ttl_days} gün sonra otomatik düşer. "
                    "Hatalı olduğunu düşündüğünüz kayıtlara itiraz edebilirsiniz."
                ),
            ),
        ]

        public_events = [
            TrustRiskEventPublicResponse(
                id=ev.id,
                shop_id=ev.shop_id,
                booking_id=ev.booking_id,
                event_type=ev.event_type,
                purpose=ev.purpose,
                explanation=ev.explanation,
                status=ev.status,
                expires_at=ev.expires_at,
                can_dispute=(ev.status == "active"),
                created_at=ev.created_at,
            )
            for ev in active_events
        ]

        self.db.commit()
        return CustomerTrustSummaryResponse(
            shop_id=shop_id,
            status_label=status_label,  # type: ignore[arg-type]
            deposit_required_for_next_booking=deposit_eval.deposit_required,
            deposit_reason=deposit_eval.reason,
            exemption_active=deposit_eval.exemption_active,
            no_show_count=account.no_show_count,
            late_cancel_count=account.late_cancel_count,
            behavior_rules=rules,
            active_risk_events=public_events,
        )

    def record_no_show_incident(
        self,
        booking: Booking,
        actor_user_id: UUID,
        *,
        evidence_note: str | None = None,
        now: datetime | None = None,
        correlation_id: str | None = None,
        commit: bool = False,
    ) -> TrustRiskEvent:
        ref_now = _ensure_utc(now or utc_now())
        corr_id = correlation_id or f"req-{uuid4()}"
        policy = self.get_shop_policy(booking.shop_id)

        event = TrustRiskEvent(
            shop_id=booking.shop_id,
            customer_user_id=booking.customer_user_id,
            booking_id=booking.id,
            event_type="no_show",
            purpose="deposit_assessment",
            severity_points=Decimal("20.00"),
            explanation=(
                "Randevu saatinde ve bekleme süresi içinde katılım sağlanmadığı için "
                "no-show kaydı oluşturuldu."
            ),
            evidence_snapshot={
                "booking_start_at": _ensure_utc(booking.start_at).isoformat(),
                "late_tolerance_minutes": policy.late_tolerance_minutes,
                "marked_at": ref_now.isoformat(),
                "marked_by_user_id": str(actor_user_id),
                "evidence_note": evidence_note,
            },
            status="active",
            expires_at=ref_now + timedelta(days=policy.risk_event_ttl_days),
            created_by_user_id=actor_user_id,
        )
        self.db.add(event)
        self.db.flush()

        account = self._get_or_create_loyalty_account(booking.shop_id, booking.customer_user_id)
        account.no_show_count += 1
        account.trust_score = max(Decimal("0.00"), account.trust_score - Decimal("20.00"))

        self.db.add(
            AuditLog(
                actor_user_id=actor_user_id,
                shop_id=booking.shop_id,
                action="trust.no_show_recorded",
                entity_type="trust_risk_event",
                entity_id=str(event.id),
                correlation_id=corr_id,
                before_state=None,
                after_state={
                    "booking_id": str(booking.id),
                    "event_type": "no_show",
                    "expires_at": event.expires_at.isoformat(),
                },
            )
        )
        if commit:
            self.db.commit()
        return event

    def record_late_cancellation(
        self,
        booking: Booking,
        actor_user_id: UUID,
        *,
        now: datetime | None = None,
        correlation_id: str | None = None,
        commit: bool = False,
    ) -> TrustRiskEvent:
        ref_now = _ensure_utc(now or utc_now())
        corr_id = correlation_id or f"req-{uuid4()}"
        policy = self.get_shop_policy(booking.shop_id)

        event = TrustRiskEvent(
            shop_id=booking.shop_id,
            customer_user_id=booking.customer_user_id,
            booking_id=booking.id,
            event_type="late_cancel",
            purpose="deposit_assessment",
            severity_points=Decimal("10.00"),
            explanation=(
                f"Randevuya {policy.free_cancel_before_minutes} dakikadan az kala "
                "geç iptal gerçekleştirildi."
            ),
            evidence_snapshot={
                "booking_start_at": _ensure_utc(booking.start_at).isoformat(),
                "cancelled_at": ref_now.isoformat(),
                "free_cancel_before_minutes": policy.free_cancel_before_minutes,
            },
            status="active",
            expires_at=ref_now + timedelta(days=policy.risk_event_ttl_days),
            created_by_user_id=actor_user_id,
        )
        self.db.add(event)
        self.db.flush()

        account = self._get_or_create_loyalty_account(booking.shop_id, booking.customer_user_id)
        account.late_cancel_count += 1
        account.trust_score = max(Decimal("0.00"), account.trust_score - Decimal("10.00"))

        self.db.add(
            AuditLog(
                actor_user_id=actor_user_id,
                shop_id=booking.shop_id,
                action="trust.late_cancel_recorded",
                entity_type="trust_risk_event",
                entity_id=str(event.id),
                correlation_id=corr_id,
                before_state=None,
                after_state={"booking_id": str(booking.id), "event_type": "late_cancel"},
            )
        )
        if commit:
            self.db.commit()
        return event

    def create_dispute_for_risk_event(
        self,
        risk_event_id: UUID,
        customer_user_id: UUID,
        payload: TrustDisputeCreateRequest,
        *,
        now: datetime | None = None,
        correlation_id: str | None = None,
    ) -> TrustDisputeResponse:
        ref_now = _ensure_utc(now or utc_now())
        corr_id = correlation_id or f"req-{uuid4()}"

        event = self.db.get(TrustRiskEvent, risk_event_id)
        if event is None:
            raise AppAPIError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="RISK_EVENT_NOT_FOUND",
                message="Risk event not found.",
            )
        if event.customer_user_id != customer_user_id:
            raise AppAPIError(
                status_code=status.HTTP_403_FORBIDDEN,
                code="FORBIDDEN",
                message="You can only dispute your own risk events.",
            )
        if event.status != "active" or _ensure_utc(event.expires_at) <= ref_now:
            raise AppAPIError(
                status_code=status.HTTP_409_CONFLICT,
                code="RISK_EVENT_NOT_DISPUTABLE",
                message="Only active risk events can be disputed.",
            )

        existing_open = self.db.scalar(
            select(TrustDispute).where(
                TrustDispute.risk_event_id == event.id,
                TrustDispute.status == "open",
            )
        )
        if existing_open is not None:
            raise AppAPIError(
                status_code=status.HTTP_409_CONFLICT,
                code="DISPUTE_ALREADY_OPEN",
                message="An open dispute already exists for this risk event.",
            )

        event.status = "disputed"
        dispute = TrustDispute(
            shop_id=event.shop_id,
            customer_user_id=customer_user_id,
            risk_event_id=event.id,
            booking_id=event.booking_id,
            status="open",
            reason=payload.reason,
            evidence_note=payload.evidence_note,
        )
        self.db.add(dispute)
        self.db.flush()

        self.db.add(
            AuditLog(
                actor_user_id=customer_user_id,
                shop_id=event.shop_id,
                action="trust.dispute_created",
                entity_type="trust_dispute",
                entity_id=str(dispute.id),
                correlation_id=corr_id,
                before_state={"risk_event_status": "active"},
                after_state={"risk_event_status": "disputed", "dispute_status": "open"},
            )
        )
        self.db.commit()
        self.db.refresh(dispute)
        return self._to_dispute_response(dispute)

    def create_dispute_for_booking(
        self,
        booking_id: UUID,
        customer_user_id: UUID,
        payload: TrustDisputeCreateRequest,
        *,
        now: datetime | None = None,
        correlation_id: str | None = None,
    ) -> TrustDisputeResponse:
        event = self.db.scalar(
            select(TrustRiskEvent)
            .where(
                TrustRiskEvent.booking_id == booking_id,
                TrustRiskEvent.customer_user_id == customer_user_id,
                TrustRiskEvent.status == "active",
            )
            .order_by(TrustRiskEvent.created_at.desc())
        )
        if event is None:
            raise AppAPIError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="RISK_EVENT_NOT_FOUND",
                message="No active risk event found for this booking.",
            )
        return self.create_dispute_for_risk_event(
            event.id, customer_user_id, payload, now=now, correlation_id=correlation_id
        )

    def resolve_dispute(
        self,
        dispute_id: UUID,
        actor_user_id: UUID,
        payload: TrustDisputeResolveRequest,
        *,
        now: datetime | None = None,
        correlation_id: str | None = None,
    ) -> TrustDisputeResponse:
        ref_now = _ensure_utc(now or utc_now())
        corr_id = correlation_id or f"req-{uuid4()}"

        dispute = self.db.get(TrustDispute, dispute_id)
        if dispute is None:
            raise AppAPIError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="DISPUTE_NOT_FOUND",
                message="Trust dispute not found.",
            )
        self._assert_shop_manager(dispute.shop_id, actor_user_id)
        if dispute.status != "open":
            raise AppAPIError(
                status_code=status.HTTP_409_CONFLICT,
                code="DISPUTE_ALREADY_RESOLVED",
                message="Dispute has already been resolved.",
            )

        event = self.db.get(TrustRiskEvent, dispute.risk_event_id)
        dispute.status = payload.decision
        dispute.resolution_note = payload.resolution_note
        dispute.resolved_by_user_id = actor_user_id
        dispute.resolved_at = ref_now

        if event is not None:
            if payload.decision == "upheld":
                event.status = "reversed"
                event.resolved_at = ref_now
                account = self._get_or_create_loyalty_account(
                    dispute.shop_id, dispute.customer_user_id
                )
                account.trust_score = min(
                    Decimal("100.00"), account.trust_score + event.severity_points
                )
                if event.event_type == "no_show" and account.no_show_count > 0:
                    account.no_show_count -= 1
                elif event.event_type == "late_cancel" and account.late_cancel_count > 0:
                    account.late_cancel_count -= 1
            else:
                event.status = "expired" if _ensure_utc(event.expires_at) <= ref_now else "active"

        self.db.add(
            AuditLog(
                actor_user_id=actor_user_id,
                shop_id=dispute.shop_id,
                action=f"trust.dispute_{payload.decision}",
                entity_type="trust_dispute",
                entity_id=str(dispute.id),
                correlation_id=corr_id,
                before_state={"status": "open"},
                after_state={
                    "status": dispute.status,
                    "risk_event_status": event.status if event else None,
                    "booking_id": str(dispute.booking_id) if dispute.booking_id else None,
                },
            )
        )
        if payload.decision == "upheld" and dispute.booking_id is not None:
            self.db.add(
                OutboxEvent(
                    shop_id=dispute.shop_id,
                    aggregate_type="trust_dispute",
                    aggregate_id=str(dispute.id),
                    event_type="trust.dispute_upheld",
                    payload={
                        "dispute_id": str(dispute.id),
                        "booking_id": str(dispute.booking_id),
                        "customer_user_id": str(dispute.customer_user_id),
                    },
                    status="pending",
                    correlation_id=corr_id,
                    available_at=ref_now,
                )
            )
        self.db.commit()
        self.db.refresh(dispute)
        return self._to_dispute_response(dispute)

    def list_customer_disputes(self, customer_user_id: UUID) -> TrustDisputeListResponse:
        rows = self.db.scalars(
            select(TrustDispute)
            .where(TrustDispute.customer_user_id == customer_user_id)
            .order_by(TrustDispute.created_at.desc())
        ).all()
        return TrustDisputeListResponse(
            items=[self._to_dispute_response(r) for r in rows],
            total=len(rows),
        )

    def list_shop_disputes(self, shop_id: UUID, actor_user_id: UUID) -> TrustDisputeListResponse:
        self._get_shop_or_404(shop_id)
        self._assert_shop_manager(shop_id, actor_user_id)
        rows = self.db.scalars(
            select(TrustDispute)
            .where(TrustDispute.shop_id == shop_id)
            .order_by(TrustDispute.created_at.desc())
        ).all()
        return TrustDisputeListResponse(
            items=[self._to_dispute_response(r) for r in rows],
            total=len(rows),
        )

    def grant_exemption(
        self,
        shop_id: UUID,
        actor_user_id: UUID,
        payload: CustomerExemptionCreateRequest,
        *,
        correlation_id: str | None = None,
    ) -> CustomerExemptionResponse:
        self._get_shop_or_404(shop_id)
        self._assert_shop_manager(shop_id, actor_user_id)
        corr_id = correlation_id or f"req-{uuid4()}"

        exemption = CustomerExemption(
            shop_id=shop_id,
            customer_user_id=payload.customer_user_id,
            exemption_type=payload.exemption_type,
            reason=payload.reason,
            is_active=True,
            expires_at=_ensure_utc(payload.expires_at) if payload.expires_at else None,
            granted_by_user_id=actor_user_id,
        )
        self.db.add(exemption)
        self.db.flush()

        self.db.add(
            AuditLog(
                actor_user_id=actor_user_id,
                shop_id=shop_id,
                action="trust.exemption_granted",
                entity_type="customer_exemption",
                entity_id=str(exemption.id),
                correlation_id=corr_id,
                before_state=None,
                after_state={
                    "customer_user_id": str(payload.customer_user_id),
                    "exemption_type": payload.exemption_type,
                    "is_active": True,
                },
            )
        )
        self.db.commit()
        self.db.refresh(exemption)
        return self._to_exemption_response(exemption)

    def revoke_exemption(
        self,
        shop_id: UUID,
        exemption_id: UUID,
        actor_user_id: UUID,
        *,
        now: datetime | None = None,
        correlation_id: str | None = None,
    ) -> CustomerExemptionResponse:
        ref_now = _ensure_utc(now or utc_now())
        corr_id = correlation_id or f"req-{uuid4()}"
        self._assert_shop_manager(shop_id, actor_user_id)

        exemption = self.db.get(CustomerExemption, exemption_id)
        if exemption is None or exemption.shop_id != shop_id:
            raise AppAPIError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="EXEMPTION_NOT_FOUND",
                message="Customer exemption not found.",
            )
        exemption.is_active = False
        exemption.revoked_by_user_id = actor_user_id
        exemption.revoked_at = ref_now

        self.db.add(
            AuditLog(
                actor_user_id=actor_user_id,
                shop_id=shop_id,
                action="trust.exemption_revoked",
                entity_type="customer_exemption",
                entity_id=str(exemption.id),
                correlation_id=corr_id,
                before_state={"is_active": True},
                after_state={"is_active": False},
            )
        )
        self.db.commit()
        self.db.refresh(exemption)
        return self._to_exemption_response(exemption)

    def list_exemptions(self, shop_id: UUID, actor_user_id: UUID) -> CustomerExemptionListResponse:
        self._get_shop_or_404(shop_id)
        self._assert_shop_manager(shop_id, actor_user_id)
        rows = self.db.scalars(
            select(CustomerExemption)
            .where(CustomerExemption.shop_id == shop_id)
            .order_by(CustomerExemption.created_at.desc())
        ).all()
        return CustomerExemptionListResponse(
            items=[self._to_exemption_response(r) for r in rows],
            total=len(rows),
        )

    def earn_points_for_completed_booking(
        self,
        booking: Booking,
        actor_user_id: UUID | None = None,
        *,
        now: datetime | None = None,
        correlation_id: str | None = None,
        commit: bool = False,
    ) -> LoyaltyTransaction | None:
        ref_now = _ensure_utc(now or utc_now())
        corr_id = correlation_id or f"req-{uuid4()}"
        policy = self.get_shop_policy(booking.shop_id)
        if not policy.loyalty_enabled or policy.loyalty_points_per_currency <= Decimal("0"):
            return None

        existing_earn = self.db.scalar(
            select(LoyaltyTransaction).where(
                LoyaltyTransaction.booking_id == booking.id,
                LoyaltyTransaction.tx_type == "earn",
            )
        )
        if existing_earn is not None:
            return None

        account = self._get_or_create_loyalty_account(booking.shop_id, booking.customer_user_id)
        raw_points = int(
            (booking.subtotal_amount * policy.loyalty_points_per_currency).to_integral_value(
                rounding=ROUND_HALF_UP
            )
        )
        if raw_points <= 0:
            return None

        # Abuse guard: daily earn cap per shop loyalty account
        day_start = ref_now.replace(hour=0, minute=0, second=0, microsecond=0)
        earned_today = (
            self.db.scalar(
                select(func.coalesce(func.sum(LoyaltyTransaction.points_delta), 0)).where(
                    LoyaltyTransaction.loyalty_account_id == account.id,
                    LoyaltyTransaction.tx_type == "earn",
                    LoyaltyTransaction.created_at >= day_start,
                )
            )
            or 0
        )
        remaining_cap = max(0, policy.loyalty_daily_earn_cap - int(earned_today))
        points_to_grant = min(raw_points, remaining_cap)
        if points_to_grant <= 0:
            return None

        tx = LoyaltyTransaction(
            shop_id=booking.shop_id,
            loyalty_account_id=account.id,
            booking_id=booking.id,
            tx_type="earn",
            points_delta=points_to_grant,
            note=f"Tamamlanan randevu puanı ({booking.subtotal_amount} {booking.currency})",
            idempotency_key=f"earn:{booking.id}",
            expires_at=ref_now + timedelta(days=policy.loyalty_point_expiry_days),
        )
        self.db.add(tx)
        self.db.flush()
        account.points_balance += points_to_grant

        self.db.add(
            AuditLog(
                actor_user_id=actor_user_id,
                shop_id=booking.shop_id,
                action="loyalty.points_earned",
                entity_type="loyalty_transaction",
                entity_id=str(tx.id),
                correlation_id=corr_id,
                before_state={"points_balance": account.points_balance - points_to_grant},
                after_state={
                    "points_balance": account.points_balance,
                    "points_delta": points_to_grant,
                    "booking_id": str(booking.id),
                },
            )
        )
        if commit:
            self.db.commit()
        return tx

    def reverse_booking_loyalty(
        self,
        booking: Booking,
        actor_user_id: UUID | None = None,
        *,
        reason: str = "Randevu iptal/iade edildi",
        now: datetime | None = None,
        correlation_id: str | None = None,
        commit: bool = False,
    ) -> list[LoyaltyTransaction]:
        ref_now = _ensure_utc(now or utc_now())
        corr_id = correlation_id or f"req-{uuid4()}"
        created_txs: list[LoyaltyTransaction] = []
        account = self._get_or_create_loyalty_account(booking.shop_id, booking.customer_user_id)

        # 1. Reverse any applied reward redemption for this booking
        redemption = self.db.scalar(
            select(LoyaltyRedemption).where(
                LoyaltyRedemption.booking_id == booking.id,
                LoyaltyRedemption.status == "applied",
            )
        )
        if redemption is not None:
            redemption.status = "reversed"
            redemption.reversed_at = ref_now
            restore_tx = LoyaltyTransaction(
                shop_id=booking.shop_id,
                loyalty_account_id=account.id,
                booking_id=booking.id,
                reversed_transaction_id=redemption.loyalty_transaction_id,
                tx_type="reverse",
                points_delta=redemption.points_spent,
                note=f"Ödül iadesi: {reason}",
                idempotency_key=f"reverse-redeem:{redemption.id}",
            )
            self.db.add(restore_tx)
            self.db.flush()
            account.points_balance += redemption.points_spent
            created_txs.append(restore_tx)

        # 2. Claw back any earned points for this booking if not yet reversed
        earn_tx = self.db.scalar(
            select(LoyaltyTransaction).where(
                LoyaltyTransaction.booking_id == booking.id,
                LoyaltyTransaction.tx_type == "earn",
            )
        )
        if earn_tx is not None:
            already_reversed = self.db.scalar(
                select(LoyaltyTransaction).where(
                    LoyaltyTransaction.reversed_transaction_id == earn_tx.id,
                    LoyaltyTransaction.tx_type == "reverse",
                )
            )
            if already_reversed is None:
                clawback = min(account.points_balance, earn_tx.points_delta)
                if clawback > 0:
                    clawback_tx = LoyaltyTransaction(
                        shop_id=booking.shop_id,
                        loyalty_account_id=account.id,
                        booking_id=booking.id,
                        reversed_transaction_id=earn_tx.id,
                        tx_type="reverse",
                        points_delta=-clawback,
                        note=f"Puan geri alımı: {reason}",
                        idempotency_key=f"reverse-earn:{earn_tx.id}",
                    )
                    self.db.add(clawback_tx)
                    self.db.flush()
                    account.points_balance -= clawback
                    created_txs.append(clawback_tx)

        if created_txs:
            self.db.add(
                AuditLog(
                    actor_user_id=actor_user_id,
                    shop_id=booking.shop_id,
                    action="loyalty.booking_reversed",
                    entity_type="booking",
                    entity_id=str(booking.id),
                    correlation_id=corr_id,
                    before_state=None,
                    after_state={
                        "reversed_tx_count": len(created_txs),
                        "points_balance": account.points_balance,
                    },
                )
            )
        if commit:
            self.db.commit()
        return created_txs

    def expire_loyalty_points(
        self,
        *,
        shop_id: UUID | None = None,
        now: datetime | None = None,
        correlation_id: str | None = None,
    ) -> int:
        ref_now = _ensure_utc(now or utc_now())
        corr_id = correlation_id or f"worker-{uuid4()}"
        stmt = select(LoyaltyTransaction).where(
            LoyaltyTransaction.tx_type == "earn",
            LoyaltyTransaction.expires_at.is_not(None),
            LoyaltyTransaction.expires_at <= ref_now,
            LoyaltyTransaction.expired_processed_at.is_(None),
        )
        if shop_id is not None:
            stmt = stmt.where(LoyaltyTransaction.shop_id == shop_id)

        expired_count = 0
        for earn_tx in self.db.scalars(stmt).all():
            earn_tx.expired_processed_at = ref_now
            account = self.db.get(LoyaltyAccount, earn_tx.loyalty_account_id)
            if account is None or account.points_balance <= 0:
                continue
            delta = min(earn_tx.points_delta, account.points_balance)
            if delta <= 0:
                continue
            exp_tx = LoyaltyTransaction(
                shop_id=earn_tx.shop_id,
                loyalty_account_id=account.id,
                booking_id=earn_tx.booking_id,
                reversed_transaction_id=earn_tx.id,
                tx_type="expire",
                points_delta=-delta,
                note="Son kullanma tarihi dolan puanların silinmesi",
                idempotency_key=f"expire:{earn_tx.id}",
            )
            self.db.add(exp_tx)
            account.points_balance -= delta
            expired_count += 1
            self.db.add(
                AuditLog(
                    actor_user_id=None,
                    shop_id=earn_tx.shop_id,
                    action="loyalty.points_expired",
                    entity_type="loyalty_transaction",
                    entity_id=str(earn_tx.id),
                    correlation_id=corr_id,
                    before_state={"points_balance": account.points_balance + delta},
                    after_state={"points_balance": account.points_balance, "expired": delta},
                )
            )
        self.db.commit()
        return expired_count

    def create_reward(
        self,
        shop_id: UUID,
        actor_user_id: UUID,
        payload: LoyaltyRewardCreateRequest,
        *,
        correlation_id: str | None = None,
    ) -> LoyaltyRewardResponse:
        self._get_shop_or_404(shop_id)
        self._assert_shop_manager(shop_id, actor_user_id)
        corr_id = correlation_id or f"req-{uuid4()}"

        if payload.reward_type == "free_addon_service":
            if payload.service_id is None:
                raise AppAPIError(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    code="SERVICE_REQUIRED",
                    message="service_id is required for free_addon_service rewards.",
                )
            svc = self.db.get(Service, payload.service_id)
            if svc is None or svc.shop_id != shop_id:
                raise AppAPIError(
                    status_code=status.HTTP_404_NOT_FOUND,
                    code="SERVICE_NOT_FOUND",
                    message="Service not found in this shop.",
                )
        elif payload.reward_type == "discount_amount" and (
            payload.discount_amount is None or payload.discount_amount <= 0
        ):
            raise AppAPIError(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                code="DISCOUNT_AMOUNT_REQUIRED",
                message="discount_amount must be positive for discount_amount rewards.",
            )
        elif payload.reward_type == "discount_percent" and payload.discount_percent is None:
            raise AppAPIError(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                code="DISCOUNT_PERCENT_REQUIRED",
                message="discount_percent is required for discount_percent rewards.",
            )

        reward = LoyaltyReward(
            shop_id=shop_id,
            name=payload.name,
            description=payload.description,
            reward_type=payload.reward_type,
            points_cost=payload.points_cost,
            service_id=payload.service_id,
            discount_amount=payload.discount_amount,
            discount_percent=payload.discount_percent,
            is_active=True,
        )
        self.db.add(reward)
        self.db.flush()

        self.db.add(
            AuditLog(
                actor_user_id=actor_user_id,
                shop_id=shop_id,
                action="loyalty.reward_created",
                entity_type="loyalty_reward",
                entity_id=str(reward.id),
                correlation_id=corr_id,
                before_state=None,
                after_state={"name": reward.name, "points_cost": reward.points_cost},
            )
        )
        self.db.commit()
        self.db.refresh(reward)
        return self._to_reward_response(reward)

    def list_rewards(self, shop_id: UUID) -> list[LoyaltyRewardResponse]:
        self._get_shop_or_404(shop_id)
        rows = self.db.scalars(
            select(LoyaltyReward)
            .where(LoyaltyReward.shop_id == shop_id, LoyaltyReward.is_active.is_(True))
            .order_by(LoyaltyReward.points_cost.asc())
        ).all()
        return [self._to_reward_response(r) for r in rows]

    def redeem_reward_for_booking(
        self,
        customer_user_id: UUID,
        payload: LoyaltyRedeemRequest,
        *,
        correlation_id: str | None = None,
    ) -> LoyaltyRedemptionResponse:
        corr_id = correlation_id or f"req-{uuid4()}"
        booking = self.db.scalar(
            select(Booking).where(Booking.id == payload.booking_id).with_for_update()
        )
        if booking is None:
            raise AppAPIError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="BOOKING_NOT_FOUND",
                message="Booking not found.",
            )
        if booking.customer_user_id != customer_user_id:
            raise AppAPIError(
                status_code=status.HTTP_403_FORBIDDEN,
                code="FORBIDDEN",
                message="You can only redeem rewards onto your own bookings.",
            )
        if booking.status not in {"pending", "confirmed"}:
            raise AppAPIError(
                status_code=status.HTTP_409_CONFLICT,
                code="BOOKING_NOT_ELIGIBLE",
                message="Rewards can only be attached to pending or confirmed bookings.",
            )

        reward = self.db.get(LoyaltyReward, payload.reward_id)
        if reward is None or reward.shop_id != booking.shop_id or not reward.is_active:
            raise AppAPIError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="REWARD_NOT_FOUND",
                message="Active loyalty reward not found for this shop.",
            )

        policy = self.get_shop_policy(booking.shop_id)
        if not policy.loyalty_enabled:
            raise AppAPIError(
                status_code=status.HTTP_409_CONFLICT,
                code="LOYALTY_DISABLED",
                message="Loyalty program is currently disabled for this shop.",
            )

        existing = self.db.scalar(
            select(LoyaltyRedemption).where(LoyaltyRedemption.booking_id == booking.id)
        )
        if existing is not None:
            raise AppAPIError(
                status_code=status.HTTP_409_CONFLICT,
                code="REWARD_ALREADY_REDEEMED",
                message="A loyalty reward has already been redeemed for this booking.",
            )

        account = self._get_or_create_loyalty_account(booking.shop_id, customer_user_id)
        locked_account = self.db.scalar(
            select(LoyaltyAccount)
            .where(LoyaltyAccount.id == account.id)
            .with_for_update()
        )
        if locked_account is not None:
            account = locked_account
        if account.points_balance < reward.points_cost:
            raise AppAPIError(
                status_code=status.HTTP_409_CONFLICT,
                code="INSUFFICIENT_LOYALTY_POINTS",
                message="Insufficient loyalty points balance.",
            )

        discount_applied = Decimal("0.00")
        if reward.reward_type == "discount_amount" and reward.discount_amount is not None:
            discount_applied = min(booking.subtotal_amount, reward.discount_amount)
        elif reward.reward_type == "discount_percent" and reward.discount_percent is not None:
            discount_applied = (
                booking.subtotal_amount * Decimal(reward.discount_percent) / Decimal(100)
            ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        elif reward.reward_type == "free_addon_service" and reward.service_id is not None:
            svc = self.db.get(Service, reward.service_id)
            if svc is not None:
                discount_applied = svc.price_amount

        tx = LoyaltyTransaction(
            shop_id=booking.shop_id,
            loyalty_account_id=account.id,
            booking_id=booking.id,
            tx_type="redeem",
            points_delta=-reward.points_cost,
            note=f"Ödül kullanımı: {reward.name}",
            idempotency_key=f"redeem:{booking.id}",
        )
        self.db.add(tx)
        self.db.flush()

        account.points_balance -= reward.points_cost
        redemption = LoyaltyRedemption(
            shop_id=booking.shop_id,
            loyalty_account_id=account.id,
            reward_id=reward.id,
            booking_id=booking.id,
            loyalty_transaction_id=tx.id,
            points_spent=reward.points_cost,
            discount_applied_amount=discount_applied,
            status="applied",
        )
        self.db.add(redemption)
        self.db.add(
            AuditLog(
                actor_user_id=customer_user_id,
                shop_id=booking.shop_id,
                action="loyalty.reward_redeemed",
                entity_type="loyalty_redemption",
                entity_id=str(redemption.id),
                correlation_id=corr_id,
                before_state={"points_balance": account.points_balance + reward.points_cost},
                after_state={
                    "points_balance": account.points_balance,
                    "booking_id": str(booking.id),
                    "reward_id": str(reward.id),
                },
            )
        )
        try:
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            raise AppAPIError(
                status_code=status.HTTP_409_CONFLICT,
                code="REWARD_ALREADY_REDEEMED",
                message="A loyalty reward has already been redeemed for this booking.",
            ) from exc

        self.db.refresh(redemption)
        return self._to_redemption_response(redemption)

    def get_customer_loyalty_summary(
        self, shop_id: UUID, customer_user_id: UUID
    ) -> LoyaltySummaryResponse:
        self._get_shop_or_404(shop_id)
        account = self._get_or_create_loyalty_account(shop_id, customer_user_id)
        txs = self.db.scalars(
            select(LoyaltyTransaction)
            .where(LoyaltyTransaction.loyalty_account_id == account.id)
            .order_by(LoyaltyTransaction.created_at.desc())
            .limit(100)
        ).all()
        rewards = self.list_rewards(shop_id)
        self.db.commit()
        return LoyaltySummaryResponse(
            account=self._to_account_response(account),
            transactions=[self._to_tx_response(t) for t in txs],
            available_rewards=rewards,
        )

    def list_customer_loyalty_accounts(self, customer_user_id: UUID) -> LoyaltyAccountListResponse:
        rows = self.db.scalars(
            select(LoyaltyAccount)
            .where(LoyaltyAccount.customer_user_id == customer_user_id)
            .order_by(LoyaltyAccount.updated_at.desc())
        ).all()
        return LoyaltyAccountListResponse(
            items=[self._to_account_response(r) for r in rows],
            total=len(rows),
        )

    @staticmethod
    def _to_policy_response(policy: ShopTrustPolicy) -> ShopTrustPolicyResponse:
        return ShopTrustPolicyResponse(
            shop_id=policy.shop_id,
            free_cancel_before_minutes=policy.free_cancel_before_minutes,
            reschedule_before_minutes=policy.reschedule_before_minutes,
            max_reschedules_per_booking=policy.max_reschedules_per_booking,
            late_tolerance_minutes=policy.late_tolerance_minutes,
            deposit_mode=policy.deposit_mode,  # type: ignore[arg-type]
            deposit_rate=policy.deposit_rate,
            risk_no_show_threshold=policy.risk_no_show_threshold,
            risk_trust_score_threshold=policy.risk_trust_score_threshold,
            risk_event_ttl_days=policy.risk_event_ttl_days,
            loyalty_enabled=policy.loyalty_enabled,
            loyalty_points_per_currency=policy.loyalty_points_per_currency,
            loyalty_point_expiry_days=policy.loyalty_point_expiry_days,
            loyalty_daily_earn_cap=policy.loyalty_daily_earn_cap,
            updated_at=policy.updated_at,
        )

    @staticmethod
    def _to_dispute_response(dispute: TrustDispute) -> TrustDisputeResponse:
        return TrustDisputeResponse(
            id=dispute.id,
            shop_id=dispute.shop_id,
            customer_user_id=dispute.customer_user_id,
            risk_event_id=dispute.risk_event_id,
            booking_id=dispute.booking_id,
            status=dispute.status,
            reason=dispute.reason,
            evidence_note=dispute.evidence_note,
            resolution_note=dispute.resolution_note,
            resolved_by_user_id=dispute.resolved_by_user_id,
            resolved_at=dispute.resolved_at,
            created_at=dispute.created_at,
            updated_at=dispute.updated_at,
        )

    @staticmethod
    def _to_exemption_response(exemption: CustomerExemption) -> CustomerExemptionResponse:
        return CustomerExemptionResponse(
            id=exemption.id,
            shop_id=exemption.shop_id,
            customer_user_id=exemption.customer_user_id,
            exemption_type=exemption.exemption_type,
            reason=exemption.reason,
            is_active=exemption.is_active,
            expires_at=exemption.expires_at,
            granted_by_user_id=exemption.granted_by_user_id,
            revoked_by_user_id=exemption.revoked_by_user_id,
            revoked_at=exemption.revoked_at,
            created_at=exemption.created_at,
        )

    @staticmethod
    def _to_account_response(account: LoyaltyAccount) -> LoyaltyAccountResponse:
        return LoyaltyAccountResponse(
            id=account.id,
            shop_id=account.shop_id,
            customer_user_id=account.customer_user_id,
            points_balance=account.points_balance,
            no_show_count=account.no_show_count,
            late_cancel_count=account.late_cancel_count,
            updated_at=account.updated_at,
        )

    @staticmethod
    def _to_tx_response(tx: LoyaltyTransaction) -> LoyaltyTransactionResponse:
        return LoyaltyTransactionResponse(
            id=tx.id,
            shop_id=tx.shop_id,
            loyalty_account_id=tx.loyalty_account_id,
            booking_id=tx.booking_id,
            reversed_transaction_id=tx.reversed_transaction_id,
            tx_type=tx.tx_type,
            points_delta=tx.points_delta,
            note=tx.note,
            expires_at=tx.expires_at,
            created_at=tx.created_at,
        )

    @staticmethod
    def _to_reward_response(reward: LoyaltyReward) -> LoyaltyRewardResponse:
        return LoyaltyRewardResponse(
            id=reward.id,
            shop_id=reward.shop_id,
            name=reward.name,
            description=reward.description,
            reward_type=reward.reward_type,
            points_cost=reward.points_cost,
            service_id=reward.service_id,
            discount_amount=reward.discount_amount,
            discount_percent=reward.discount_percent,
            is_active=reward.is_active,
            created_at=reward.created_at,
        )

    @staticmethod
    def _to_redemption_response(redemption: LoyaltyRedemption) -> LoyaltyRedemptionResponse:
        return LoyaltyRedemptionResponse(
            id=redemption.id,
            shop_id=redemption.shop_id,
            loyalty_account_id=redemption.loyalty_account_id,
            reward_id=redemption.reward_id,
            booking_id=redemption.booking_id,
            loyalty_transaction_id=redemption.loyalty_transaction_id,
            points_spent=redemption.points_spent,
            discount_applied_amount=redemption.discount_applied_amount,
            status=redemption.status,
            reversed_at=redemption.reversed_at,
            created_at=redemption.created_at,
        )
