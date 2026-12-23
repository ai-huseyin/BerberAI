"""Application service for Phase 10 payments, state machines, ledger, and reconciliation."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import UUID

from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.api_standards import AppAPIError
from app.core.config import Settings
from app.modules.bookings.models import Booking
from app.modules.identity.models import User
from app.modules.payments.models import (
    CashPayment,
    Chargeback,
    LedgerEntry,
    Payment,
    PaymentWebhookEvent,
    Payout,
    Refund,
    ShopPspOnboarding,
)
from app.modules.payments.policy import (
    calculate_financial_split,
    evaluate_booking_payment_policy,
    quantize_money,
)
from app.modules.payments.psp import (
    CheckoutInitRequest,
    PaymentProviderAdapter,
    PspWebhookEvent,
)
from app.modules.payments.state_machines import (
    CASH_PAYMENT_SM,
    CHARGEBACK_SM,
    DIGITAL_PAYMENT_SM,
    PAYOUT_SM,
)
from app.modules.shops.models import Shop, ShopMembership, StaffProfile


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


class PaymentService:
    """Authoritative payment, ledger, payout, and reconciliation service."""

    def __init__(
        self,
        *,
        db: Session,
        settings: Settings,
        psp: PaymentProviderAdapter,
    ) -> None:
        self.db = db
        self.settings = settings
        self.psp = psp

    def _get_booking_or_404(self, booking_id: UUID) -> Booking:
        booking = self.db.get(Booking, booking_id)
        if booking is None:
            raise AppAPIError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="booking_not_found",
                message="Booking not found.",
            )
        return booking

    def _get_shop_or_404(self, shop_id: UUID) -> Shop:
        shop = self.db.get(Shop, shop_id)
        if shop is None or shop.deleted_at is not None:
            raise AppAPIError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="shop_not_found",
                message="Shop not found.",
            )
        return shop

    def _require_shop_role(
        self,
        *,
        user_id: UUID,
        shop_id: UUID,
        allowed_roles: set[str],
    ) -> ShopMembership:
        membership = self.db.scalar(
            select(ShopMembership).where(
                ShopMembership.shop_id == shop_id,
                ShopMembership.user_id == user_id,
                ShopMembership.status == "active",
            )
        )
        if membership is None or membership.role not in allowed_roles:
            raise AppAPIError(
                status_code=status.HTTP_403_FORBIDDEN,
                code="forbidden_shop_role",
                message="Insufficient shop permissions for this financial operation.",
            )
        return membership

    def _append_ledger_pair(
        self,
        *,
        shop_id: UUID,
        amount: Decimal,
        currency: str,
        debit_type: str,
        debit_account: str,
        credit_type: str,
        credit_account: str,
        description: str,
        payment_id: UUID | None = None,
        cash_payment_id: UUID | None = None,
        refund_id: UUID | None = None,
        chargeback_id: UUID | None = None,
        payout_id: UUID | None = None,
        booking_id: UUID | None = None,
        staff_profile_id: UUID | None = None,
    ) -> None:
        if amount <= Decimal("0.00"):
            return
        self.db.add(
            LedgerEntry(
                shop_id=shop_id,
                payment_id=payment_id,
                cash_payment_id=cash_payment_id,
                refund_id=refund_id,
                chargeback_id=chargeback_id,
                payout_id=payout_id,
                booking_id=booking_id,
                staff_profile_id=staff_profile_id,
                entry_type=debit_type,
                direction="debit",
                amount=amount,
                currency=currency,
                account_code=debit_account,
                description=description,
            )
        )
        self.db.add(
            LedgerEntry(
                shop_id=shop_id,
                payment_id=payment_id,
                cash_payment_id=cash_payment_id,
                refund_id=refund_id,
                chargeback_id=chargeback_id,
                payout_id=payout_id,
                booking_id=booking_id,
                staff_profile_id=staff_profile_id,
                entry_type=credit_type,
                direction="credit",
                amount=amount,
                currency=currency,
                account_code=credit_account,
                description=description,
            )
        )

    def _record_digital_capture_ledger(self, payment: Payment) -> None:
        existing = self.db.scalar(
            select(LedgerEntry.id).where(
                LedgerEntry.payment_id == payment.id,
                LedgerEntry.entry_type == "charge_capture",
            )
        )
        if existing is not None:
            return

        # Debit PSP clearing for full gross amount
        self.db.add(
            LedgerEntry(
                shop_id=payment.shop_id,
                payment_id=payment.id,
                booking_id=payment.booking_id,
                staff_profile_id=payment.staff_profile_id,
                entry_type="charge_capture",
                direction="debit",
                amount=payment.gross_amount,
                currency=payment.currency,
                account_code="psp:clearing",
                description=f"Digital payment capture ({payment.payment_kind})",
            )
        )
        if payment.platform_commission_amount > Decimal("0.00"):
            self.db.add(
                LedgerEntry(
                    shop_id=payment.shop_id,
                    payment_id=payment.id,
                    booking_id=payment.booking_id,
                    staff_profile_id=payment.staff_profile_id,
                    entry_type="platform_fee",
                    direction="credit",
                    amount=payment.platform_commission_amount,
                    currency=payment.currency,
                    account_code="platform:commission",
                    description="Platform commission on digital payment",
                )
            )
        if payment.psp_fee_amount > Decimal("0.00"):
            self.db.add(
                LedgerEntry(
                    shop_id=payment.shop_id,
                    payment_id=payment.id,
                    booking_id=payment.booking_id,
                    staff_profile_id=payment.staff_profile_id,
                    entry_type="psp_fee",
                    direction="credit",
                    amount=payment.psp_fee_amount,
                    currency=payment.currency,
                    account_code="psp:fees",
                    description="PSP processing fee",
                )
            )
        if payment.tax_amount > Decimal("0.00"):
            self.db.add(
                LedgerEntry(
                    shop_id=payment.shop_id,
                    payment_id=payment.id,
                    booking_id=payment.booking_id,
                    staff_profile_id=payment.staff_profile_id,
                    entry_type="tax_withholding",
                    direction="credit",
                    amount=payment.tax_amount,
                    currency=payment.currency,
                    account_code="tax:payable",
                    description="Tax withholding",
                )
            )

        if payment.business_model_snapshot == "chair_rental":
            if payment.shop_net_amount > Decimal("0.00"):
                self.db.add(
                    LedgerEntry(
                        shop_id=payment.shop_id,
                        payment_id=payment.id,
                        booking_id=payment.booking_id,
                        staff_profile_id=payment.staff_profile_id,
                        entry_type="chair_rent_split",
                        direction="credit",
                        amount=payment.shop_net_amount,
                        currency=payment.currency,
                        account_code=f"shop:{payment.shop_id}:chair_rent",
                        description="Shop chair rent share from digital payment",
                    )
                )
            if payment.staff_earning_amount > Decimal("0.00"):
                self.db.add(
                    LedgerEntry(
                        shop_id=payment.shop_id,
                        payment_id=payment.id,
                        booking_id=payment.booking_id,
                        staff_profile_id=payment.staff_profile_id,
                        entry_type="staff_commission",
                        direction="credit",
                        amount=payment.staff_earning_amount,
                        currency=payment.currency,
                        account_code=f"staff:{payment.staff_profile_id}:earning",
                        description="Chair tenant net earning from digital payment",
                    )
                )
        else:
            if payment.shop_net_amount > Decimal("0.00"):
                self.db.add(
                    LedgerEntry(
                        shop_id=payment.shop_id,
                        payment_id=payment.id,
                        booking_id=payment.booking_id,
                        staff_profile_id=payment.staff_profile_id,
                        entry_type="shop_earning",
                        direction="credit",
                        amount=payment.shop_net_amount,
                        currency=payment.currency,
                        account_code=f"shop:{payment.shop_id}:revenue",
                        description="Single-cashier shop net earning",
                    )
                )

    def _record_cash_collection_ledger(self, cash: CashPayment) -> None:
        existing = self.db.scalar(
            select(LedgerEntry.id).where(
                LedgerEntry.cash_payment_id == cash.id,
                LedgerEntry.entry_type == "cash_collection",
            )
        )
        if existing is not None:
            return

        self.db.add(
            LedgerEntry(
                shop_id=cash.shop_id,
                cash_payment_id=cash.id,
                booking_id=cash.booking_id,
                staff_profile_id=cash.staff_profile_id,
                entry_type="cash_collection",
                direction="debit",
                amount=cash.gross_amount,
                currency=cash.currency,
                account_code=f"shop:{cash.shop_id}:cashbox",
                description="In-person cash payment collected",
            )
        )
        if cash.platform_commission_amount > Decimal("0.00"):
            self.db.add(
                LedgerEntry(
                    shop_id=cash.shop_id,
                    cash_payment_id=cash.id,
                    booking_id=cash.booking_id,
                    staff_profile_id=cash.staff_profile_id,
                    entry_type="platform_fee",
                    direction="credit",
                    amount=cash.platform_commission_amount,
                    currency=cash.currency,
                    account_code="platform:commission",
                    description="Platform commission on cash payment",
                )
            )
        if cash.business_model_snapshot == "chair_rental":
            if cash.shop_net_amount > Decimal("0.00"):
                self.db.add(
                    LedgerEntry(
                        shop_id=cash.shop_id,
                        cash_payment_id=cash.id,
                        booking_id=cash.booking_id,
                        staff_profile_id=cash.staff_profile_id,
                        entry_type="chair_rent_split",
                        direction="credit",
                        amount=cash.shop_net_amount,
                        currency=cash.currency,
                        account_code=f"shop:{cash.shop_id}:chair_rent",
                        description="Shop chair rent share from cash payment",
                    )
                )
            if cash.staff_earning_amount > Decimal("0.00"):
                self.db.add(
                    LedgerEntry(
                        shop_id=cash.shop_id,
                        cash_payment_id=cash.id,
                        booking_id=cash.booking_id,
                        staff_profile_id=cash.staff_profile_id,
                        entry_type="staff_commission",
                        direction="credit",
                        amount=cash.staff_earning_amount,
                        currency=cash.currency,
                        account_code=f"staff:{cash.staff_profile_id}:earning",
                        description="Chair tenant net earning from cash payment",
                    )
                )
        else:
            if cash.shop_net_amount > Decimal("0.00"):
                self.db.add(
                    LedgerEntry(
                        shop_id=cash.shop_id,
                        cash_payment_id=cash.id,
                        booking_id=cash.booking_id,
                        staff_profile_id=cash.staff_profile_id,
                        entry_type="shop_earning",
                        direction="credit",
                        amount=cash.shop_net_amount,
                        currency=cash.currency,
                        account_code=f"shop:{cash.shop_id}:revenue",
                        description="Single-cashier cash earning",
                    )
                )

    def initiate_digital_payment(
        self,
        *,
        actor: User,
        booking_id: UUID,
        payment_kind: str,
        idempotency_key: str,
        scenario: str | None = None,
    ) -> Payment:
        existing = self.db.scalar(select(Payment).where(Payment.idempotency_key == idempotency_key))
        if existing is not None:
            if existing.customer_user_id != actor.id:
                raise AppAPIError(
                    status_code=status.HTTP_403_FORBIDDEN,
                    code="forbidden_payment_access",
                    message="Idempotency key belongs to another user.",
                )
            return existing

        booking = self._get_booking_or_404(booking_id)
        if booking.customer_user_id != actor.id:
            raise AppAPIError(
                status_code=status.HTTP_403_FORBIDDEN,
                code="forbidden_booking_payment",
                message="Only the booking customer can initiate payment.",
            )
        if booking.status not in ("pending", "confirmed"):
            raise AppAPIError(
                status_code=status.HTTP_409_CONFLICT,
                code="booking_not_payable",
                message=f"Booking in status '{booking.status}' cannot be paid.",
            )

        shop = self._get_shop_or_404(booking.shop_id)
        staff = self.db.get(StaffProfile, booking.staff_profile_id)
        staff_rate = staff.commission_rate if staff is not None else None

        raw_gross = (
            booking.subtotal_amount * self.settings.payment_deposit_rate
            if payment_kind == "deposit"
            else booking.subtotal_amount
        )
        gross_amount = quantize_money(raw_gross)
        if gross_amount <= Decimal("0.00"):
            raise AppAPIError(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                code="zero_payment_amount",
                message="Computed payment amount must be positive.",
            )

        split = calculate_financial_split(
            gross_amount=gross_amount,
            business_model=shop.business_model,
            platform_commission_rate=self.settings.payment_platform_commission_rate,
            psp_fee_rate=self.settings.payment_psp_fee_rate,
            staff_commission_rate=staff_rate,
            is_cash=False,
        )

        now = datetime.now(UTC)
        payment = Payment(
            shop_id=shop.id,
            booking_id=booking.id,
            customer_user_id=actor.id,
            staff_profile_id=booking.staff_profile_id,
            psp_provider=self.psp.provider_name,
            idempotency_key=idempotency_key,
            payment_kind=payment_kind,
            business_model_snapshot=shop.business_model,
            status="initiated",
            gross_amount=split.gross_amount,
            platform_commission_amount=split.platform_commission_amount,
            psp_fee_amount=split.psp_fee_amount,
            tax_amount=split.tax_amount,
            commission_rate_snapshot=split.commission_rate_snapshot,
            shop_net_amount=split.shop_net_amount,
            staff_earning_amount=split.staff_earning_amount,
            currency=booking.currency,
            expires_at=now + timedelta(minutes=self.settings.payment_checkout_ttl_minutes),
            policy_snapshot=booking.cancellation_policy_snapshot,
        )
        self.db.add(payment)
        self.db.flush()

        checkout = self.psp.initiate_checkout(
            CheckoutInitRequest(
                payment_id=payment.id,
                booking_id=booking.id,
                shop_id=shop.id,
                amount=payment.gross_amount,
                currency=payment.currency,
                idempotency_key=idempotency_key,
                scenario=scenario,
            )
        )
        DIGITAL_PAYMENT_SM.ensure_transition(payment.status, checkout.initial_status)
        payment.psp_payment_id = checkout.psp_payment_id
        payment.checkout_url = checkout.checkout_url
        payment.checkout_token = checkout.checkout_token
        payment.status = checkout.initial_status

        self.db.commit()
        self.db.refresh(payment)
        return payment

    def verify_digital_payment(self, *, actor: User, payment_id: UUID) -> Payment:
        payment = self.db.scalar(
            select(Payment).where(Payment.id == payment_id).with_for_update()
        )
        if payment is None:
            raise AppAPIError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="payment_not_found",
                message="Payment not found.",
            )
        if payment.customer_user_id != actor.id:
            self._require_shop_role(
                user_id=actor.id,
                shop_id=payment.shop_id,
                allowed_roles={"owner", "manager"},
            )
        if payment.status == "captured":
            return payment
        if not payment.psp_payment_id:
            raise AppAPIError(
                status_code=status.HTTP_409_CONFLICT,
                code="missing_psp_payment_id",
                message="Payment has no PSP reference to verify.",
            )

        verification = self.psp.verify_payment(payment.psp_payment_id)
        if verification.status == payment.status:
            payment.failed_reason = verification.failure_reason
            self.db.commit()
            self.db.refresh(payment)
            return payment

        DIGITAL_PAYMENT_SM.ensure_transition(payment.status, verification.status)
        now = datetime.now(UTC)
        payment.status = verification.status
        payment.failed_reason = verification.failure_reason
        if verification.status == "authorized":
            payment.authorized_at = now
        elif verification.status == "captured":
            payment.authorized_at = payment.authorized_at or now
            payment.captured_at = now
            self._record_digital_capture_ledger(payment)

        self.db.commit()
        self.db.refresh(payment)
        return payment

    def handle_webhook(
        self,
        *,
        psp_provider: str,
        raw_body: bytes,
        signature: str,
        timestamp: str,
    ) -> PaymentWebhookEvent:
        if psp_provider != self.psp.provider_name:
            raise AppAPIError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="unknown_psp_provider",
                message="Unsupported PSP provider.",
            )
        event: PspWebhookEvent = self.psp.verify_webhook(
            raw_body=raw_body,
            signature=signature,
            timestamp=timestamp,
            tolerance_seconds=self.settings.payment_webhook_tolerance_seconds,
        )

        existing = self.db.scalar(
            select(PaymentWebhookEvent).where(
                PaymentWebhookEvent.psp_provider == psp_provider,
                PaymentWebhookEvent.event_id == event.event_id,
            )
        )
        if existing is not None:
            return PaymentWebhookEvent(
                id=existing.id,
                psp_provider=existing.psp_provider,
                event_id=existing.event_id,
                event_type=existing.event_type,
                signature_verified=True,
                event_timestamp=existing.event_timestamp,
                payload_hash=existing.payload_hash,
                processing_status="ignored_duplicate",
                payment_id=existing.payment_id,
                created_at=existing.created_at,
            )

        payment: Payment | None = None
        if event.psp_payment_id:
            payment = self.db.scalar(
                select(Payment).where(Payment.psp_payment_id == event.psp_payment_id)
            )

        now = datetime.now(UTC)
        if event.event_type == "payment.captured" and payment is not None:
            if payment.status != "captured":
                DIGITAL_PAYMENT_SM.ensure_transition(payment.status, "captured")
                payment.status = "captured"
                payment.authorized_at = payment.authorized_at or now
                payment.captured_at = now
                self._record_digital_capture_ledger(payment)
        elif event.event_type == "payment.failed" and payment is not None:
            if payment.status != "failed":
                DIGITAL_PAYMENT_SM.ensure_transition(payment.status, "failed")
                payment.status = "failed"
                payment.failed_reason = event.reason or "psp_webhook_failed"
        elif event.event_type == "payment.expired" and payment is not None:
            if payment.status != "cancelled":
                DIGITAL_PAYMENT_SM.ensure_transition(payment.status, "cancelled")
                payment.status = "cancelled"
                payment.failed_reason = event.reason or "checkout_expired"
        elif event.event_type == "chargeback.opened" and payment is not None:
            dispute_id = event.psp_dispute_id or f"disp_{event.event_id}"
            cb_amount = quantize_money(event.amount or payment.gross_amount)
            cb = Chargeback(
                shop_id=payment.shop_id,
                payment_id=payment.id,
                psp_dispute_id=dispute_id,
                status="opened",
                amount=cb_amount,
                currency=payment.currency,
                reason=event.reason,
                opened_at=now,
            )
            self.db.add(cb)
            self.db.flush()
            self._append_ledger_pair(
                shop_id=payment.shop_id,
                amount=cb.amount,
                currency=cb.currency,
                debit_type="chargeback_debit",
                debit_account=f"shop:{payment.shop_id}:chargeback_hold",
                credit_type="chargeback_debit",
                credit_account="psp:disputes",
                description=f"Chargeback opened ({dispute_id})",
                payment_id=payment.id,
                chargeback_id=cb.id,
                booking_id=payment.booking_id,
                staff_profile_id=payment.staff_profile_id,
            )
        elif event.event_type in ("chargeback.won", "chargeback.lost") and event.psp_dispute_id:
            existing_cb = self.db.scalar(
                select(Chargeback).where(Chargeback.psp_dispute_id == event.psp_dispute_id)
            )
            if existing_cb is not None:
                target_cb_status = "won" if event.event_type == "chargeback.won" else "lost"
                CHARGEBACK_SM.ensure_transition(existing_cb.status, target_cb_status)
                existing_cb.status = target_cb_status
                existing_cb.resolved_at = now
                if target_cb_status == "won":
                    self._append_ledger_pair(
                        shop_id=existing_cb.shop_id,
                        amount=existing_cb.amount,
                        currency=existing_cb.currency,
                        debit_type="chargeback_reversal",
                        debit_account="psp:disputes",
                        credit_type="chargeback_reversal",
                        credit_account=f"shop:{existing_cb.shop_id}:chargeback_hold",
                        description=f"Chargeback won reversal ({existing_cb.psp_dispute_id})",
                        payment_id=existing_cb.payment_id,
                        chargeback_id=existing_cb.id,
                    )

        log = PaymentWebhookEvent(
            psp_provider=psp_provider,
            event_id=event.event_id,
            event_type=event.event_type,
            signature_verified=True,
            event_timestamp=event.event_timestamp,
            payload_hash=event.payload_hash,
            processing_status="processed",
            payment_id=payment.id if payment is not None else None,
        )
        self.db.add(log)
        self.db.commit()
        self.db.refresh(log)
        return log

    def record_cash_payment(
        self,
        *,
        actor: User,
        booking_id: UUID,
        idempotency_key: str,
    ) -> CashPayment:
        existing = self.db.scalar(
            select(CashPayment).where(CashPayment.idempotency_key == idempotency_key)
        )
        if existing is not None:
            return existing

        booking = self._get_booking_or_404(booking_id)
        self._require_shop_role(
            user_id=actor.id,
            shop_id=booking.shop_id,
            allowed_roles={"owner", "manager", "staff"},
        )
        shop = self._get_shop_or_404(booking.shop_id)
        staff = self.db.get(StaffProfile, booking.staff_profile_id)
        staff_rate = staff.commission_rate if staff is not None else None

        split = calculate_financial_split(
            gross_amount=booking.subtotal_amount,
            business_model=shop.business_model,
            platform_commission_rate=self.settings.payment_platform_commission_rate,
            psp_fee_rate=Decimal("0.00"),
            staff_commission_rate=staff_rate,
            is_cash=True,
        )
        cash = CashPayment(
            shop_id=shop.id,
            booking_id=booking.id,
            customer_user_id=booking.customer_user_id,
            staff_profile_id=booking.staff_profile_id,
            idempotency_key=idempotency_key,
            business_model_snapshot=shop.business_model,
            status="expected",
            gross_amount=split.gross_amount,
            platform_commission_amount=split.platform_commission_amount,
            shop_net_amount=split.shop_net_amount,
            staff_earning_amount=split.staff_earning_amount,
            currency=booking.currency,
            policy_snapshot=booking.cancellation_policy_snapshot,
        )
        self.db.add(cash)
        self.db.commit()
        self.db.refresh(cash)
        return cash

    def collect_cash_payment(self, *, actor: User, cash_payment_id: UUID) -> CashPayment:
        cash = self.db.get(CashPayment, cash_payment_id)
        if cash is None:
            raise AppAPIError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="cash_payment_not_found",
                message="Cash payment not found.",
            )
        self._require_shop_role(
            user_id=actor.id,
            shop_id=cash.shop_id,
            allowed_roles={"owner", "manager", "staff"},
        )
        if cash.status == "collected":
            return cash
        CASH_PAYMENT_SM.ensure_transition(cash.status, "collected")
        cash.status = "collected"
        cash.collected_by_user_id = actor.id
        cash.collected_at = datetime.now(UTC)
        self._record_cash_collection_ledger(cash)
        self.db.commit()
        self.db.refresh(cash)
        return cash

    def void_cash_payment(
        self, *, actor: User, cash_payment_id: UUID, reason: str | None
    ) -> CashPayment:
        cash = self.db.get(CashPayment, cash_payment_id)
        if cash is None:
            raise AppAPIError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="cash_payment_not_found",
                message="Cash payment not found.",
            )
        self._require_shop_role(
            user_id=actor.id,
            shop_id=cash.shop_id,
            allowed_roles={"owner", "manager"},
        )
        CASH_PAYMENT_SM.ensure_transition(cash.status, "voided")
        cash.status = "voided"
        cash.void_reason = reason
        self.db.commit()
        self.db.refresh(cash)
        return cash

    def create_refund(
        self,
        *,
        actor: User,
        payment_id: UUID,
        amount: Decimal | None,
        reason: str | None,
        idempotency_key: str,
        policy_decision: str | None = None,
    ) -> Refund:
        existing = self.db.scalar(select(Refund).where(Refund.idempotency_key == idempotency_key))
        if existing is not None:
            return existing

        payment = self.db.scalar(
            select(Payment).where(Payment.id == payment_id).with_for_update()
        )
        if payment is None:
            raise AppAPIError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="payment_not_found",
                message="Payment not found.",
            )
        self._require_shop_role(
            user_id=actor.id,
            shop_id=payment.shop_id,
            allowed_roles={"owner", "manager"},
        )
        if payment.status not in ("captured", "partially_refunded"):
            raise AppAPIError(
                status_code=status.HTTP_409_CONFLICT,
                code="payment_not_refundable",
                message=f"Payment in status '{payment.status}' cannot be refunded.",
            )

        already_refunded = sum(
            (
                r.amount
                for r in self.db.scalars(
                    select(Refund).where(
                        Refund.payment_id == payment.id,
                        Refund.status == "succeeded",
                    )
                )
            ),
            Decimal("0.00"),
        )
        remaining = quantize_money(payment.gross_amount - already_refunded)
        refund_amount = quantize_money(amount) if amount is not None else remaining
        if refund_amount <= Decimal("0.00") or refund_amount > remaining:
            raise AppAPIError(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                code="invalid_refund_amount",
                message=f"Refund amount must be between 0.01 and {remaining}.",
            )

        refund_type = (
            "full"
            if refund_amount == remaining and already_refunded == Decimal("0.00")
            else "partial"
        )
        if refund_amount == remaining and already_refunded > Decimal("0.00"):
            refund_type = "partial"

        psp_res = self.psp.refund_payment(
            psp_payment_id=payment.psp_payment_id or "",
            amount=refund_amount,
            currency=payment.currency,
            idempotency_key=idempotency_key,
            reason=reason,
        )
        refund = Refund(
            shop_id=payment.shop_id,
            payment_id=payment.id,
            idempotency_key=idempotency_key,
            amount=refund_amount,
            currency=payment.currency,
            status=psp_res.status,
            refund_type=refund_type,
            policy_decision=policy_decision or "manual_override",
            reason=reason,
            psp_refund_id=psp_res.psp_refund_id,
            initiated_by=actor.id,
        )
        self.db.add(refund)
        self.db.flush()

        if psp_res.status == "succeeded":
            new_total_refunded = already_refunded + refund_amount
            target_payment_status = (
                "refunded" if new_total_refunded >= payment.gross_amount else "partially_refunded"
            )
            DIGITAL_PAYMENT_SM.ensure_transition(payment.status, target_payment_status)
            payment.status = target_payment_status
            self._append_ledger_pair(
                shop_id=payment.shop_id,
                amount=refund.amount,
                currency=refund.currency,
                debit_type="refund_debit",
                debit_account=f"shop:{payment.shop_id}:refunds",
                credit_type="refund_debit",
                credit_account="psp:refunds",
                description=f"Payment {refund_type} refund",
                payment_id=payment.id,
                refund_id=refund.id,
                booking_id=payment.booking_id,
                staff_profile_id=payment.staff_profile_id,
            )

        self.db.commit()
        self.db.refresh(refund)
        return refund

    def apply_booking_payment_policy(
        self,
        *,
        actor: User,
        booking_id: UUID,
        idempotency_key: str,
    ) -> dict[str, object]:
        booking = self._get_booking_or_404(booking_id)
        if booking.customer_user_id != actor.id:
            self._require_shop_role(
                user_id=actor.id,
                shop_id=booking.shop_id,
                allowed_roles={"owner", "manager"},
            )

        now = datetime.now(UTC)
        decision = evaluate_booking_payment_policy(booking, now=now)
        snapshot = decision.to_snapshot()

        payment = self.db.scalar(
            select(Payment)
            .where(
                Payment.booking_id == booking.id,
                Payment.status.in_(("captured", "partially_refunded")),
            )
            .order_by(Payment.created_at.desc())
        )
        if payment is None:
            return {
                "booking_id": booking.id,
                "decision": decision.decision,
                "refund_eligible": decision.refund_eligible,
                "refund_amount": Decimal("0.00"),
                "forfeited_amount": Decimal("0.00"),
                "refund_id": None,
                "policy_snapshot": snapshot,
            }

        payment.policy_snapshot = snapshot
        if decision.refund_eligible:
            # Ensure shop role or system-authorized refund execution on policy match
            existing_refund = self.db.scalar(
                select(Refund).where(Refund.idempotency_key == idempotency_key)
            )
            if existing_refund is not None:
                return {
                    "booking_id": booking.id,
                    "decision": decision.decision,
                    "refund_eligible": True,
                    "refund_amount": existing_refund.amount,
                    "forfeited_amount": Decimal("0.00"),
                    "refund_id": existing_refund.id,
                    "policy_snapshot": snapshot,
                }
            psp_res = self.psp.refund_payment(
                psp_payment_id=payment.psp_payment_id or "",
                amount=payment.gross_amount,
                currency=payment.currency,
                idempotency_key=idempotency_key,
                reason=decision.reason,
            )
            refund = Refund(
                shop_id=payment.shop_id,
                payment_id=payment.id,
                idempotency_key=idempotency_key,
                amount=payment.gross_amount,
                currency=payment.currency,
                status=psp_res.status,
                refund_type="full",
                policy_decision=decision.decision,
                reason=decision.reason,
                psp_refund_id=psp_res.psp_refund_id,
                initiated_by=actor.id,
            )
            self.db.add(refund)
            self.db.flush()
            if psp_res.status == "succeeded":
                DIGITAL_PAYMENT_SM.ensure_transition(payment.status, "refunded")
                payment.status = "refunded"
                self._append_ledger_pair(
                    shop_id=payment.shop_id,
                    amount=refund.amount,
                    currency=refund.currency,
                    debit_type="refund_debit",
                    debit_account=f"shop:{payment.shop_id}:refunds",
                    credit_type="refund_debit",
                    credit_account="psp:refunds",
                    description=f"Policy refund ({decision.decision})",
                    payment_id=payment.id,
                    refund_id=refund.id,
                    booking_id=booking.id,
                    staff_profile_id=payment.staff_profile_id,
                )
            self.db.commit()
            return {
                "booking_id": booking.id,
                "decision": decision.decision,
                "refund_eligible": True,
                "refund_amount": refund.amount,
                "forfeited_amount": Decimal("0.00"),
                "refund_id": refund.id,
                "policy_snapshot": snapshot,
            }

        forfeited_amount = Decimal("0.00")
        if decision.forfeit_ratio > Decimal("0.00"):
            forfeited_amount = quantize_money(payment.gross_amount * decision.forfeit_ratio)
            existing_forfeit = self.db.scalar(
                select(LedgerEntry.id).where(
                    LedgerEntry.payment_id == payment.id,
                    LedgerEntry.entry_type == "deposit_forfeit",
                )
            )
            if existing_forfeit is None and forfeited_amount > Decimal("0.00"):
                self._append_ledger_pair(
                    shop_id=payment.shop_id,
                    amount=forfeited_amount,
                    currency=payment.currency,
                    debit_type="deposit_forfeit",
                    debit_account=f"customer:{booking.customer_user_id}:deposit_forfeit",
                    credit_type="deposit_forfeit",
                    credit_account=f"shop:{payment.shop_id}:forfeited_deposits",
                    description=f"Deposit forfeited ({decision.decision})",
                    payment_id=payment.id,
                    booking_id=booking.id,
                    staff_profile_id=payment.staff_profile_id,
                )
        self.db.commit()
        return {
            "booking_id": booking.id,
            "decision": decision.decision,
            "refund_eligible": False,
            "refund_amount": Decimal("0.00"),
            "forfeited_amount": forfeited_amount,
            "refund_id": None,
            "policy_snapshot": snapshot,
        }

    def upsert_psp_onboarding(
        self,
        *,
        actor: User,
        shop_id: UUID,
        staff_profile_id: UUID | None,
        psp_provider: str,
        psp_submerchant_id: str | None,
        kyc_status: str,
        masked_iban_last4: str | None,
        consent_purpose: str | None,
        retention_until: datetime | None,
        mfa_verified_at: datetime | None = None,
    ) -> ShopPspOnboarding:
        from uuid import uuid4

        from app.modules.admin.models import AuditLog

        self._get_shop_or_404(shop_id)
        self._require_shop_role(
            user_id=actor.id, shop_id=shop_id, allowed_roles={"owner", "manager"}
        )

        if staff_profile_id is None:
            stmt = (
                select(ShopPspOnboarding)
                .where(
                    ShopPspOnboarding.shop_id == shop_id,
                    ShopPspOnboarding.staff_profile_id.is_(None),
                )
                .with_for_update()
            )
        else:
            stmt = (
                select(ShopPspOnboarding)
                .where(
                    ShopPspOnboarding.shop_id == shop_id,
                    ShopPspOnboarding.staff_profile_id == staff_profile_id,
                )
                .with_for_update()
            )
        onboarding = self.db.scalar(stmt)
        is_iban_change = (
            onboarding is not None
            and onboarding.masked_iban_last4 is not None
            and masked_iban_last4 != onboarding.masked_iban_last4
        )
        if is_iban_change:
            now = datetime.now(UTC)
            verified_at = (
                mfa_verified_at.replace(tzinfo=UTC)
                if mfa_verified_at and mfa_verified_at.tzinfo is None
                else mfa_verified_at
            )
            if verified_at is None or (now - verified_at) > timedelta(
                seconds=self.settings.step_up_ttl_seconds
            ):
                raise AppAPIError(
                    status_code=status.HTTP_403_FORBIDDEN,
                    code="STEP_UP_REQUIRED",
                    message=(
                        "IBAN/payout account modification requires recent "
                        "MFA or OTP step-up verification."
                    ),
                )

        if onboarding is None:
            onboarding = ShopPspOnboarding(
                shop_id=shop_id,
                staff_profile_id=staff_profile_id,
                psp_provider=psp_provider,
                psp_submerchant_id=psp_submerchant_id,
                kyc_status=kyc_status,
                masked_iban_last4=masked_iban_last4,
                consent_purpose=consent_purpose,
                retention_until=retention_until,
            )
            self.db.add(onboarding)
            self.db.flush()
        else:
            onboarding.psp_provider = psp_provider
            onboarding.psp_submerchant_id = psp_submerchant_id
            onboarding.kyc_status = kyc_status
            onboarding.masked_iban_last4 = masked_iban_last4
            onboarding.consent_purpose = consent_purpose
            onboarding.retention_until = retention_until

        self.db.add(
            AuditLog(
                actor_user_id=actor.id,
                shop_id=shop_id,
                action="psp_iban_updated" if is_iban_change else "psp_onboarding_upserted",
                entity_type="shop_psp_onboarding",
                entity_id=str(onboarding.id),
                correlation_id=str(uuid4()),
                reason=f"iban_last4={masked_iban_last4 or 'none'}",
            )
        )

        self.db.commit()
        self.db.refresh(onboarding)
        return onboarding

    def create_payout(
        self,
        *,
        actor: User,
        shop_id: UUID,
        staff_profile_id: UUID | None,
        period_start: datetime,
        period_end: datetime,
        idempotency_key: str,
    ) -> Payout:
        existing = self.db.scalar(select(Payout).where(Payout.idempotency_key == idempotency_key))
        if existing is not None:
            return existing

        shop = self._get_shop_or_404(shop_id)
        self._require_shop_role(
            user_id=actor.id, shop_id=shop_id, allowed_roles={"owner", "manager"}
        )

        p_start = _as_utc(period_start)
        p_end = _as_utc(period_end)
        if p_end <= p_start:
            raise AppAPIError(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                code="invalid_payout_period",
                message="period_end must be after period_start.",
            )

        if shop.business_model == "chair_rental":
            if staff_profile_id is None:
                raise AppAPIError(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    code="chair_payout_requires_staff",
                    message="Chair rental payout requires staff_profile_id.",
                )
            payout_type = "chair_payout"
            onboarding = self.db.scalar(
                select(ShopPspOnboarding).where(
                    ShopPspOnboarding.shop_id == shop_id,
                    ShopPspOnboarding.staff_profile_id == staff_profile_id,
                )
            )
            entry_filter_type = "staff_commission"
        else:
            payout_type = "shop_settlement"
            onboarding = self.db.scalar(
                select(ShopPspOnboarding).where(
                    ShopPspOnboarding.shop_id == shop_id,
                    ShopPspOnboarding.staff_profile_id.is_(None),
                )
            )
            entry_filter_type = "shop_earning"

        # Compute payable from digital ledger earnings in period
        stmt = select(LedgerEntry).where(
            LedgerEntry.shop_id == shop_id,
            LedgerEntry.entry_type == entry_filter_type,
            LedgerEntry.payment_id.is_not(None),
            LedgerEntry.created_at >= p_start,
            LedgerEntry.created_at <= p_end,
        )
        if staff_profile_id is not None and shop.business_model == "chair_rental":
            stmt = stmt.where(LedgerEntry.staff_profile_id == staff_profile_id)
        entries = list(self.db.scalars(stmt))
        gross_payable = quantize_money(sum((e.amount for e in entries), Decimal("0.00")))

        if (
            onboarding is None
            or onboarding.kyc_status != "verified"
            or not onboarding.psp_submerchant_id
        ):
            payout = Payout(
                shop_id=shop_id,
                staff_profile_id=staff_profile_id,
                business_model=shop.business_model,
                payout_type=payout_type,
                idempotency_key=idempotency_key,
                psp_provider=self.psp.provider_name,
                psp_submerchant_id=onboarding.psp_submerchant_id if onboarding else None,
                status="blocked_onboarding",
                gross_amount=gross_payable,
                fee_amount=Decimal("0.00"),
                net_amount=gross_payable,
                currency=shop.currency,
                period_start=p_start,
                period_end=p_end,
                failure_reason="PSP sub-merchant onboarding/KYC is not verified.",
            )
            self.db.add(payout)
            self.db.commit()
            self.db.refresh(payout)
            return payout

        if gross_payable <= Decimal("0.00"):
            raise AppAPIError(
                status_code=status.HTTP_409_CONFLICT,
                code="zero_payable_balance",
                message="No payable digital earnings found for the selected period.",
            )

        psp_payout = self.psp.create_payout(
            submerchant_id=onboarding.psp_submerchant_id,
            amount=gross_payable,
            currency=shop.currency,
            idempotency_key=idempotency_key,
        )
        payout = Payout(
            shop_id=shop_id,
            staff_profile_id=staff_profile_id,
            business_model=shop.business_model,
            payout_type=payout_type,
            idempotency_key=idempotency_key,
            psp_provider=self.psp.provider_name,
            psp_submerchant_id=onboarding.psp_submerchant_id,
            psp_payout_id=psp_payout.psp_payout_id,
            status="pending",
            gross_amount=gross_payable,
            fee_amount=Decimal("0.00"),
            net_amount=gross_payable,
            currency=shop.currency,
            period_start=p_start,
            period_end=p_end,
        )
        self.db.add(payout)
        self.db.flush()

        PAYOUT_SM.ensure_transition(payout.status, psp_payout.status)
        payout.status = psp_payout.status
        payout.failure_reason = psp_payout.failure_reason
        if psp_payout.status == "paid":
            payout.paid_at = datetime.now(UTC)
            target_account = (
                f"staff:{staff_profile_id}:payout"
                if shop.business_model == "chair_rental"
                else f"shop:{shop_id}:payout"
            )
            self._append_ledger_pair(
                shop_id=shop_id,
                amount=payout.net_amount,
                currency=payout.currency,
                debit_type="payout",
                debit_account=target_account,
                credit_type="payout",
                credit_account="psp:clearing",
                description=f"Payout settled ({payout_type})",
                payout_id=payout.id,
                staff_profile_id=staff_profile_id,
            )

        self.db.commit()
        self.db.refresh(payout)
        return payout

    def get_ledger_summary(
        self,
        *,
        actor: User,
        shop_id: UUID,
        staff_profile_id: UUID | None = None,
    ) -> dict[str, object]:
        shop = self._get_shop_or_404(shop_id)
        membership = self._require_shop_role(
            user_id=actor.id,
            shop_id=shop_id,
            allowed_roles={"owner", "manager", "staff"},
        )
        scoped_staff_id = staff_profile_id
        if membership.role == "staff":
            if shop.business_model == "single_cashier":
                raise AppAPIError(
                    status_code=status.HTTP_403_FORBIDDEN,
                    code="forbidden_single_cashier_ledger",
                    message="Staff cannot access total shop ledger in single_cashier model.",
                )
            staff = self.db.scalar(
                select(StaffProfile).where(
                    StaffProfile.shop_id == shop_id,
                    StaffProfile.user_id == actor.id,
                )
            )
            if staff is None:
                raise AppAPIError(
                    status_code=status.HTTP_403_FORBIDDEN,
                    code="staff_profile_missing",
                    message="No staff profile found for actor.",
                )
            scoped_staff_id = staff.id

        stmt = select(LedgerEntry).where(LedgerEntry.shop_id == shop_id)
        if scoped_staff_id is not None:
            stmt = stmt.where(LedgerEntry.staff_profile_id == scoped_staff_id)
        entries = list(self.db.scalars(stmt.order_by(LedgerEntry.created_at.asc())))

        def _sum(entry_type: str, direction: str | None = None) -> Decimal:
            return quantize_money(
                sum(
                    (
                        e.amount
                        for e in entries
                        if e.entry_type == entry_type
                        and (direction is None or e.direction == direction)
                    ),
                    Decimal("0.00"),
                )
            )

        return {
            "shop_id": shop_id,
            "business_model": shop.business_model,
            "staff_profile_id": scoped_staff_id,
            "currency": shop.currency,
            "digital_captured_gross": _sum("charge_capture", "debit"),
            "cash_collected_gross": _sum("cash_collection", "debit"),
            "platform_fees_total": _sum("platform_fee", "credit"),
            "psp_fees_total": _sum("psp_fee", "credit"),
            "tax_withheld_total": _sum("tax_withholding", "credit"),
            "refunds_total": _sum("refund_debit", "debit"),
            "chargebacks_net_total": quantize_money(
                _sum("chargeback_debit", "debit") - _sum("chargeback_reversal", "credit")
            ),
            "shop_net_earnings": quantize_money(
                _sum("shop_earning", "credit") + _sum("chair_rent_split", "credit")
            ),
            "staff_earnings_total": _sum("staff_commission", "credit"),
            "payouts_paid_total": _sum("payout", "debit"),
            "entries": entries,
        }

    def get_reconciliation_report(
        self,
        *,
        actor: User,
        shop_id: UUID,
        period_start: datetime,
        period_end: datetime,
    ) -> dict[str, object]:
        shop = self._get_shop_or_404(shop_id)
        self._require_shop_role(
            user_id=actor.id, shop_id=shop_id, allowed_roles={"owner", "manager"}
        )
        p_start = _as_utc(period_start)
        p_end = _as_utc(period_end)

        payments = list(
            self.db.scalars(
                select(Payment).where(
                    Payment.shop_id == shop_id,
                    Payment.created_at >= p_start,
                    Payment.created_at <= p_end,
                    Payment.status.in_(("captured", "partially_refunded", "refunded")),
                )
            )
        )
        cash_payments = list(
            self.db.scalars(
                select(CashPayment).where(
                    CashPayment.shop_id == shop_id,
                    CashPayment.created_at >= p_start,
                    CashPayment.created_at <= p_end,
                    CashPayment.status.in_(("collected", "partially_refunded", "refunded")),
                )
            )
        )
        refunds = list(
            self.db.scalars(
                select(Refund).where(
                    Refund.shop_id == shop_id,
                    Refund.created_at >= p_start,
                    Refund.created_at <= p_end,
                    Refund.status == "succeeded",
                )
            )
        )
        chargebacks = list(
            self.db.scalars(
                select(Chargeback).where(
                    Chargeback.shop_id == shop_id,
                    Chargeback.created_at >= p_start,
                    Chargeback.created_at <= p_end,
                )
            )
        )
        payouts = list(
            self.db.scalars(
                select(Payout).where(
                    Payout.shop_id == shop_id,
                    Payout.created_at >= p_start,
                    Payout.created_at <= p_end,
                    Payout.status == "paid",
                )
            )
        )
        ledger_entries = list(
            self.db.scalars(
                select(LedgerEntry).where(
                    LedgerEntry.shop_id == shop_id,
                    LedgerEntry.created_at >= p_start,
                    LedgerEntry.created_at <= p_end,
                )
            )
        )

        digital_captured_total = quantize_money(
            sum((p.gross_amount for p in payments), Decimal("0.00"))
        )
        cash_collected_total = quantize_money(
            sum((c.gross_amount for c in cash_payments), Decimal("0.00"))
        )
        refunds_succeeded_total = quantize_money(sum((r.amount for r in refunds), Decimal("0.00")))
        chargebacks_open_total = quantize_money(
            sum(
                (cb.amount for cb in chargebacks if cb.status in ("opened", "under_review")),
                Decimal("0.00"),
            )
        )
        chargebacks_lost_total = quantize_money(
            sum((cb.amount for cb in chargebacks if cb.status == "lost"), Decimal("0.00"))
        )
        payouts_paid_total = quantize_money(sum((po.net_amount for po in payouts), Decimal("0.00")))

        ledger_debits_total = quantize_money(
            sum((e.amount for e in ledger_entries if e.direction == "debit"), Decimal("0.00"))
        )
        ledger_credits_total = quantize_money(
            sum((e.amount for e in ledger_entries if e.direction == "credit"), Decimal("0.00"))
        )
        ledger_balanced = ledger_debits_total == ledger_credits_total

        ledger_captured = quantize_money(
            sum(
                (e.amount for e in ledger_entries if e.entry_type == "charge_capture"),
                Decimal("0.00"),
            )
        )
        ledger_cash = quantize_money(
            sum(
                (e.amount for e in ledger_entries if e.entry_type == "cash_collection"),
                Decimal("0.00"),
            )
        )
        discrepancy = quantize_money(
            abs((digital_captured_total + cash_collected_total) - (ledger_captured + ledger_cash))
        )

        return {
            "shop_id": shop_id,
            "business_model": shop.business_model,
            "period_start": p_start,
            "period_end": p_end,
            "currency": shop.currency,
            "digital_payments_count": len(payments),
            "digital_captured_total": digital_captured_total,
            "cash_payments_count": len(cash_payments),
            "cash_collected_total": cash_collected_total,
            "refunds_succeeded_total": refunds_succeeded_total,
            "chargebacks_open_total": chargebacks_open_total,
            "chargebacks_lost_total": chargebacks_lost_total,
            "payouts_paid_total": payouts_paid_total,
            "ledger_debits_total": ledger_debits_total,
            "ledger_credits_total": ledger_credits_total,
            "ledger_balanced": ledger_balanced,
            "discrepancy_amount": discrepancy,
            "is_reconciled": ledger_balanced and discrepancy == Decimal("0.00"),
        }
