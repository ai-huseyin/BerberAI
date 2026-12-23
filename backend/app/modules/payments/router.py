"""FastAPI router for Phase 10 payments, cash, webhooks, payouts, and reconciliation."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Request, status
from sqlalchemy.orm import Session

from app.core.api_standards import AppAPIError
from app.core.config import Settings, get_settings
from app.db.session import get_db_session
from app.modules.identity.dependencies import AuthContext, get_auth_context
from app.modules.payments.psp import SandboxPaymentProviderAdapter
from app.modules.payments.schemas import (
    CashPaymentCreateRequest,
    CashPaymentResponse,
    CashPaymentVoidRequest,
    DigitalPaymentInitiateRequest,
    LedgerSummaryResponse,
    PaymentResponse,
    PayoutCreateRequest,
    PayoutResponse,
    PolicyApplyResponse,
    PspOnboardingResponse,
    PspOnboardingUpsertRequest,
    ReconciliationReportResponse,
    RefundCreateRequest,
    RefundResponse,
    WebhookAckResponse,
)
from app.modules.payments.service import PaymentService

payments_router = APIRouter(tags=["payments"])


def get_payment_service(
    db: Annotated[Session, Depends(get_db_session)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> PaymentService:
    psp = SandboxPaymentProviderAdapter(webhook_secret=settings.payment_webhook_secret)
    return PaymentService(db=db, settings=settings, psp=psp)


def _require_idempotency_key(idempotency_key: str | None) -> str:
    if not idempotency_key or not idempotency_key.strip():
        raise AppAPIError(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="missing_idempotency_key",
            message="Idempotency-Key header is required.",
        )
    return idempotency_key.strip()


@payments_router.post(
    "/payments/digital/initiate",
    status_code=status.HTTP_201_CREATED,
    response_model=PaymentResponse,
    summary="Initiate hosted/tokenized digital payment for a booking",
)
def initiate_digital_payment(
    payload: DigitalPaymentInitiateRequest,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    service: Annotated[PaymentService, Depends(get_payment_service)],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> Any:
    key = _require_idempotency_key(idempotency_key)
    return service.initiate_digital_payment(
        actor=auth.user,
        booking_id=payload.booking_id,
        payment_kind=payload.payment_kind,
        idempotency_key=key,
        scenario=payload.scenario,
    )


@payments_router.post(
    "/payments/digital/{payment_id}/verify",
    response_model=PaymentResponse,
    summary="Server-to-server PSP verification of digital payment status",
)
def verify_digital_payment(
    payment_id: UUID,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    service: Annotated[PaymentService, Depends(get_payment_service)],
) -> Any:
    return service.verify_digital_payment(actor=auth.user, payment_id=payment_id)


@payments_router.post(
    "/payments/webhooks/{psp_provider}",
    response_model=WebhookAckResponse,
    summary="Idempotent PSP webhook handler with signature and replay verification",
)
async def handle_payment_webhook(
    psp_provider: str,
    request: Request,
    service: Annotated[PaymentService, Depends(get_payment_service)],
    x_psp_signature: Annotated[str, Header(alias="X-PSP-Signature")] = "",
    x_psp_timestamp: Annotated[str, Header(alias="X-PSP-Timestamp")] = "",
) -> Any:
    raw_body = await request.body()
    return service.handle_webhook(
        psp_provider=psp_provider,
        raw_body=raw_body,
        signature=x_psp_signature,
        timestamp=x_psp_timestamp,
    )


@payments_router.post(
    "/payments/cash",
    status_code=status.HTTP_201_CREATED,
    response_model=CashPaymentResponse,
    summary="Create an expected in-person cash payment record",
)
def create_cash_payment(
    payload: CashPaymentCreateRequest,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    service: Annotated[PaymentService, Depends(get_payment_service)],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> Any:
    key = _require_idempotency_key(idempotency_key)
    return service.record_cash_payment(
        actor=auth.user, booking_id=payload.booking_id, idempotency_key=key
    )


@payments_router.post(
    "/payments/cash/{cash_payment_id}/collect",
    response_model=CashPaymentResponse,
    summary="Mark cash payment collected and append to ledger",
)
def collect_cash_payment(
    cash_payment_id: UUID,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    service: Annotated[PaymentService, Depends(get_payment_service)],
) -> Any:
    return service.collect_cash_payment(actor=auth.user, cash_payment_id=cash_payment_id)


@payments_router.post(
    "/payments/cash/{cash_payment_id}/void",
    response_model=CashPaymentResponse,
    summary="Void an uncollected expected cash payment",
)
def void_cash_payment(
    cash_payment_id: UUID,
    payload: CashPaymentVoidRequest,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    service: Annotated[PaymentService, Depends(get_payment_service)],
) -> Any:
    return service.void_cash_payment(
        actor=auth.user, cash_payment_id=cash_payment_id, reason=payload.reason
    )


@payments_router.post(
    "/payments/{payment_id}/refunds",
    status_code=status.HTTP_201_CREATED,
    response_model=RefundResponse,
    summary="Create a full or partial refund for a captured digital payment",
)
def create_refund(
    payment_id: UUID,
    payload: RefundCreateRequest,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    service: Annotated[PaymentService, Depends(get_payment_service)],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> Any:
    key = _require_idempotency_key(idempotency_key)
    return service.create_refund(
        actor=auth.user,
        payment_id=payment_id,
        amount=payload.amount,
        reason=payload.reason,
        idempotency_key=key,
    )


@payments_router.post(
    "/bookings/{booking_id}/payment-policy/apply",
    response_model=PolicyApplyResponse,
    summary="Evaluate and apply Phase 00 cancellation/no-show deposit policy",
)
def apply_booking_payment_policy(
    booking_id: UUID,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    service: Annotated[PaymentService, Depends(get_payment_service)],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> Any:
    key = _require_idempotency_key(idempotency_key)
    return service.apply_booking_payment_policy(
        actor=auth.user, booking_id=booking_id, idempotency_key=key
    )


@payments_router.post(
    "/shops/{shop_id}/psp-onboarding",
    response_model=PspOnboardingResponse,
    summary="Upsert PSP sub-merchant KYC onboarding status for shop or chair-rental staff",
)
def upsert_psp_onboarding(
    shop_id: UUID,
    payload: PspOnboardingUpsertRequest,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    service: Annotated[PaymentService, Depends(get_payment_service)],
) -> Any:
    return service.upsert_psp_onboarding(
        actor=auth.user,
        shop_id=shop_id,
        staff_profile_id=payload.staff_profile_id,
        psp_provider=payload.psp_provider,
        psp_submerchant_id=payload.psp_submerchant_id,
        kyc_status=payload.kyc_status,
        masked_iban_last4=payload.masked_iban_last4,
        consent_purpose=payload.consent_purpose,
        retention_until=payload.retention_until,
        mfa_verified_at=auth.mfa_verified_at,
    )


@payments_router.post(
    "/shops/{shop_id}/payouts",
    status_code=status.HTTP_201_CREATED,
    response_model=PayoutResponse,
    summary="Create a business-model-aware payout or settlement",
)
def create_payout(
    shop_id: UUID,
    payload: PayoutCreateRequest,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    service: Annotated[PaymentService, Depends(get_payment_service)],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> Any:
    key = _require_idempotency_key(idempotency_key)
    return service.create_payout(
        actor=auth.user,
        shop_id=shop_id,
        staff_profile_id=payload.staff_profile_id,
        period_start=payload.period_start,
        period_end=payload.period_end,
        idempotency_key=key,
    )


@payments_router.get(
    "/shops/{shop_id}/ledger/summary",
    response_model=LedgerSummaryResponse,
    summary="View append-only ledger summary scoped by business model and role",
)
def get_ledger_summary(
    shop_id: UUID,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    service: Annotated[PaymentService, Depends(get_payment_service)],
    staff_profile_id: UUID | None = None,
) -> Any:
    return service.get_ledger_summary(
        actor=auth.user, shop_id=shop_id, staff_profile_id=staff_profile_id
    )


@payments_router.get(
    "/shops/{shop_id}/reconciliation",
    response_model=ReconciliationReportResponse,
    summary="Generate financial reconciliation report for a shop",
)
def get_reconciliation_report(
    shop_id: UUID,
    period_start: Annotated[datetime, Query()],
    period_end: Annotated[datetime, Query()],
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    service: Annotated[PaymentService, Depends(get_payment_service)],
) -> Any:
    return service.get_reconciliation_report(
        actor=auth.user,
        shop_id=shop_id,
        period_start=period_start,
        period_end=period_end,
    )
