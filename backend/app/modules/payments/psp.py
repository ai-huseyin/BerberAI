"""Provider-agnostic PSP adapter interface, sandbox implementation, and live mode guard."""

from __future__ import annotations

import hashlib
import hmac
import json
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any, Protocol
from uuid import UUID, uuid4

from fastapi import status

from app.core.api_standards import AppAPIError
from app.core.config import AppEnv, Settings


@dataclass(frozen=True)
class CheckoutInitRequest:
    """Hosted checkout / tokenization initiation request (never contains PAN/CVV)."""

    payment_id: UUID
    booking_id: UUID
    shop_id: UUID
    amount: Decimal
    currency: str
    idempotency_key: str
    scenario: str | None = None


@dataclass(frozen=True)
class CheckoutInitResult:
    """PSP response containing hosted checkout URL and tokenization session."""

    psp_provider: str
    psp_payment_id: str
    checkout_url: str
    checkout_token: str
    initial_status: str  # 'requires_action' | 'initiated' | 'failed'


@dataclass(frozen=True)
class PspPaymentVerification:
    """Server-to-server payment status verification from PSP."""

    psp_payment_id: str
    status: str  # 'captured' | 'authorized' | 'requires_action' | 'failed' | 'cancelled'
    failure_reason: str | None = None


@dataclass(frozen=True)
class PspRefundResult:
    """PSP refund execution result."""

    psp_refund_id: str
    status: str  # 'succeeded' | 'pending' | 'failed'


@dataclass(frozen=True)
class PspPayoutResult:
    """PSP sub-merchant or shop payout result."""

    psp_payout_id: str
    status: str  # 'paid' | 'processing' | 'failed'
    failure_reason: str | None = None


@dataclass(frozen=True)
class PspWebhookEvent:
    """Verified and parsed PSP webhook event."""

    event_id: str
    event_type: str
    event_timestamp: datetime
    psp_payment_id: str | None
    psp_refund_id: str | None
    psp_dispute_id: str | None
    psp_payout_id: str | None
    amount: Decimal | None
    reason: str | None
    payload_hash: str


class PaymentProviderAdapter(Protocol):
    """Protocol decoupling domain payment logic from concrete PSP SDKs."""

    provider_name: str

    def initiate_checkout(self, req: CheckoutInitRequest) -> CheckoutInitResult: ...

    def verify_payment(self, psp_payment_id: str) -> PspPaymentVerification: ...

    def refund_payment(
        self,
        *,
        psp_payment_id: str,
        amount: Decimal,
        currency: str,
        idempotency_key: str,
        reason: str | None,
    ) -> PspRefundResult: ...

    def create_payout(
        self,
        *,
        submerchant_id: str,
        amount: Decimal,
        currency: str,
        idempotency_key: str,
    ) -> PspPayoutResult: ...

    def verify_webhook(
        self,
        *,
        raw_body: bytes,
        signature: str,
        timestamp: str,
        tolerance_seconds: int,
        now: datetime | None = None,
    ) -> PspWebhookEvent: ...


def ensure_live_mode_allowed(settings: Settings) -> None:
    """Block live PSP operations unless explicitly approved in production."""
    if not settings.payments_live_enabled:
        raise AppAPIError(
            status_code=status.HTTP_403_FORBIDDEN,
            code="live_payments_disabled",
            message="Live payments are disabled; only sandbox transactions are permitted.",
        )
    if settings.app_env != AppEnv.PRODUCTION or not settings.payments_live_approval_token:
        raise AppAPIError(
            status_code=status.HTTP_403_FORBIDDEN,
            code="live_payments_not_approved",
            message="Live payments require production environment and explicit approval token.",
        )


def compute_webhook_signature(secret: str, timestamp: str, raw_body: bytes) -> str:
    """Compute HMAC-SHA256 signature over '<timestamp>.<body>'."""
    signed_payload = f"{timestamp}.".encode() + raw_body
    return hmac.new(secret.encode("utf-8"), signed_payload, hashlib.sha256).hexdigest()


class SandboxPaymentProviderAdapter:
    """Deterministic sandbox PSP adapter for Phase 10 integration testing."""

    provider_name = "sandbox_psp"

    def __init__(self, webhook_secret: str) -> None:
        self._webhook_secret = webhook_secret

    def initiate_checkout(self, req: CheckoutInitRequest) -> CheckoutInitResult:
        scenario = (req.scenario or "success").strip().lower()
        suffix = req.idempotency_key[:16].replace(" ", "_")
        psp_payment_id = f"sbx_{scenario}_{suffix}_{uuid4().hex[:8]}"
        token = f"tok_{uuid4().hex}"
        return CheckoutInitResult(
            psp_provider=self.provider_name,
            psp_payment_id=psp_payment_id,
            checkout_url=f"https://sandbox-checkout.barber.local/pay/{token}",
            checkout_token=token,
            initial_status="requires_action",
        )

    def verify_payment(self, psp_payment_id: str) -> PspPaymentVerification:
        if psp_payment_id.startswith("sbx_fail_"):
            return PspPaymentVerification(
                psp_payment_id=psp_payment_id,
                status="failed",
                failure_reason="sandbox_card_declined",
            )
        if psp_payment_id.startswith("sbx_timeout_"):
            return PspPaymentVerification(
                psp_payment_id=psp_payment_id,
                status="requires_action",
                failure_reason="sandbox_gateway_timeout",
            )
        return PspPaymentVerification(psp_payment_id=psp_payment_id, status="captured")

    def refund_payment(
        self,
        *,
        psp_payment_id: str,
        amount: Decimal,
        currency: str,
        idempotency_key: str,
        reason: str | None,
    ) -> PspRefundResult:
        if psp_payment_id.startswith("sbx_refund_fail_"):
            return PspRefundResult(
                psp_refund_id=f"sbx_ref_fail_{uuid4().hex[:8]}",
                status="failed",
            )
        return PspRefundResult(
            psp_refund_id=f"sbx_ref_{uuid4().hex[:12]}",
            status="succeeded",
        )

    def create_payout(
        self,
        *,
        submerchant_id: str,
        amount: Decimal,
        currency: str,
        idempotency_key: str,
    ) -> PspPayoutResult:
        if submerchant_id.startswith("fail_"):
            return PspPayoutResult(
                psp_payout_id=f"sbx_po_fail_{uuid4().hex[:8]}",
                status="failed",
                failure_reason="sandbox_payout_rejected",
            )
        return PspPayoutResult(
            psp_payout_id=f"sbx_po_{uuid4().hex[:12]}",
            status="paid",
        )

    def verify_webhook(
        self,
        *,
        raw_body: bytes,
        signature: str,
        timestamp: str,
        tolerance_seconds: int,
        now: datetime | None = None,
    ) -> PspWebhookEvent:
        try:
            ts_int = int(timestamp)
        except ValueError as exc:
            raise AppAPIError(
                status_code=status.HTTP_401_UNAUTHORIZED,
                code="invalid_webhook_timestamp",
                message="Webhook timestamp header must be a valid Unix epoch.",
            ) from exc

        current_ts = int((now or datetime.now(UTC)).timestamp())
        if abs(current_ts - ts_int) > tolerance_seconds:
            raise AppAPIError(
                status_code=status.HTTP_401_UNAUTHORIZED,
                code="webhook_replay_rejected",
                message="Webhook timestamp is outside the allowed replay window.",
            )

        expected = compute_webhook_signature(self._webhook_secret, timestamp, raw_body)
        if not hmac.compare_digest(expected, signature):
            raise AppAPIError(
                status_code=status.HTTP_401_UNAUTHORIZED,
                code="invalid_webhook_signature",
                message="Webhook signature verification failed.",
            )

        try:
            payload: dict[str, Any] = json.loads(raw_body.decode("utf-8"))
        except Exception as exc:
            raise AppAPIError(
                status_code=status.HTTP_400_BAD_REQUEST,
                code="invalid_webhook_payload",
                message="Webhook payload must be valid JSON.",
            ) from exc

        event_id = str(payload.get("event_id") or "")
        event_type = str(payload.get("event_type") or "")
        if not event_id or not event_type:
            raise AppAPIError(
                status_code=status.HTTP_400_BAD_REQUEST,
                code="invalid_webhook_payload",
                message="Webhook payload must include event_id and event_type.",
            )

        raw_amount = payload.get("amount")
        amount = Decimal(str(raw_amount)) if raw_amount is not None else None
        payload_hash = hashlib.sha256(raw_body).hexdigest()

        return PspWebhookEvent(
            event_id=event_id,
            event_type=event_type,
            event_timestamp=datetime.fromtimestamp(ts_int, tz=UTC),
            psp_payment_id=payload.get("psp_payment_id"),
            psp_refund_id=payload.get("psp_refund_id"),
            psp_dispute_id=payload.get("psp_dispute_id"),
            psp_payout_id=payload.get("psp_payout_id"),
            amount=amount,
            reason=payload.get("reason"),
            payload_hash=payload_hash,
        )
