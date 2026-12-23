"""Integration and unit tests for Phase 10 payments, state machines, ledger, and reconciliation."""

from __future__ import annotations

import json
from collections.abc import Generator
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import cast
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import StaticPool, Table, create_engine, event, select, text
from sqlalchemy.orm import Session, sessionmaker

import app.db.models  # noqa: F401
from app.core.api_standards import AppAPIError
from app.core.config import AppEnv, Settings, get_settings
from app.db.base import Base
from app.db.session import get_db_session
from app.main import create_app
from app.modules.admin.models import AuditLog
from app.modules.bookings.models import Booking
from app.modules.identity.dependencies import (
    get_oidc_verifier,
    get_rate_limiter,
    get_sms_monitor,
    get_sms_sender,
)
from app.modules.identity.oidc import StubOidcTokenVerifier
from app.modules.identity.rate_limit import SlidingWindowRateLimiter, SmsAbuseMonitor
from app.modules.identity.sms import InMemorySmsSender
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
from app.modules.payments.psp import compute_webhook_signature, ensure_live_mode_allowed
from app.modules.shops.models import Shop, ShopMembership, StaffProfile
from tests.identity_test_helpers import IDENTITY_TEST_TABLES


def _login_user(
    client: TestClient,
    sms_sender: InMemorySmsSender,
    *,
    phone: str,
) -> tuple[UUID, dict[str, str]]:
    req = client.post(
        "/api/v1/auth/otp/request",
        json={"phone": phone, "device_id": "test-device"},
    )
    assert req.status_code == 200
    code = sms_sender.sent_messages[-1].code
    ver = client.post(
        "/api/v1/auth/otp/verify",
        json={
            "challenge_id": req.json()["challenge_id"],
            "code": code,
            "device_id": "test-device",
        },
    )
    assert ver.status_code == 200
    data = ver.json()
    return UUID(data["user_id"]), {"Authorization": f"Bearer {data['access_token']}"}


@pytest.fixture()
def payments_env() -> Generator[
    tuple[TestClient, sessionmaker[Session], InMemorySmsSender, Settings]
]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def _enable_sqlite_fk(dbapi_connection: object, _connection_record: object) -> None:
        dbapi_connection.create_function("ST_GeogFromText", 1, lambda val: val)  # type: ignore[attr-defined]
        dbapi_connection.create_function("AsEWKB", 1, lambda val: val)  # type: ignore[attr-defined]
        dbapi_connection.create_function("AsBinary", 1, lambda val: val)  # type: ignore[attr-defined]
        cursor = dbapi_connection.cursor()  # type: ignore[attr-defined]
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    with engine.begin() as conn:
        Base.metadata.create_all(bind=conn, tables=cast(list[Table], list(IDENTITY_TEST_TABLES)))
        conn.execute(
            text(
                "CREATE TABLE IF NOT EXISTS shops ("
                "id CHAR(36) PRIMARY KEY, "
                "owner_user_id CHAR(36) NOT NULL REFERENCES users(id), "
                "name VARCHAR(160) NOT NULL, "
                "slug VARCHAR(180) NOT NULL UNIQUE, "
                "description TEXT, "
                "business_model VARCHAR(24) NOT NULL DEFAULT 'single_cashier', "
                "approval_status VARCHAR(24) NOT NULL DEFAULT 'draft', "
                "booking_approval_mode VARCHAR(16) NOT NULL DEFAULT 'auto', "
                "timezone VARCHAR(64) NOT NULL DEFAULT 'Europe/Istanbul', "
                "currency VARCHAR(3) NOT NULL DEFAULT 'TRY', "
                "address_line VARCHAR(320) NOT NULL DEFAULT '', "
                "city VARCHAR(80) NOT NULL DEFAULT 'Istanbul', "
                "district VARCHAR(80) NOT NULL DEFAULT 'Kadikoy', "
                "contact_phone VARCHAR(32), "
                "contact_email VARCHAR(254), "
                "latitude NUMERIC(9, 6), "
                "longitude NUMERIC(9, 6), "
                "location_source VARCHAR(24) NOT NULL DEFAULT 'manual_address', "
                "location TEXT, "
                "default_buffer_minutes SMALLINT NOT NULL DEFAULT 5, "
                "is_active BOOLEAN NOT NULL DEFAULT 1, "
                "deleted_at DATETIME, "
                "created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP, "
                "updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP"
                ")"
            )
        )
        Base.metadata.create_all(
            bind=conn,
            tables=cast(
                list[Table],
                [
                    ShopMembership.__table__,
                    StaffProfile.__table__,
                    Booking.__table__,
                    Payment.__table__,
                    CashPayment.__table__,
                    Refund.__table__,
                    Chargeback.__table__,
                    ShopPspOnboarding.__table__,
                    Payout.__table__,
                    PaymentWebhookEvent.__table__,
                    LedgerEntry.__table__,
                    AuditLog.__table__,
                ],
            ),
        )

    testing_session_local = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    sms_sender = InMemorySmsSender()
    rate_limiter = SlidingWindowRateLimiter()
    sms_monitor = SmsAbuseMonitor(threshold_per_hour=100)
    settings = Settings(
        app_env=AppEnv.TEST,
        jwt_secret_key="test-jwt-secret-key-for-phase-10-only",
        otp_hmac_secret="test-otp-hmac-secret-for-phase-10-only",
        media_signing_secret="test-media-signing-secret-for-phase-10",
        payment_webhook_secret="test-payment-webhook-secret-phase-10",
        payments_live_enabled=False,
    )

    app = create_app()

    def override_db() -> Generator[Session, None, None]:
        db = testing_session_local()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db_session] = override_db
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_sms_sender] = lambda: sms_sender
    app.dependency_overrides[get_rate_limiter] = lambda: rate_limiter
    app.dependency_overrides[get_sms_monitor] = lambda: sms_monitor
    app.dependency_overrides[get_oidc_verifier] = StubOidcTokenVerifier

    with TestClient(app) as client:
        yield client, testing_session_local, sms_sender, settings


def _seed_shop_and_booking(
    db: Session,
    *,
    owner_id: UUID,
    staff_user_id: UUID,
    customer_id: UUID,
    business_model: str = "single_cashier",
    subtotal: Decimal = Decimal("500.00"),
    booking_status: str = "confirmed",
    start_at: datetime | None = None,
    cancelled_at: datetime | None = None,
    is_late_cancellation: bool = False,
    staff_commission_rate: Decimal | None = Decimal("0.20"),
) -> tuple[Shop, StaffProfile, Booking]:
    shop = Shop(
        owner_user_id=owner_id,
        name=f"Barber {business_model}",
        slug=f"barber-{business_model}-{uuid4().hex[:8]}",
        business_model=business_model,
        approval_status="approved",
        booking_approval_mode="auto",
        timezone="Europe/Istanbul",
        currency="TRY",
        address_line="Test St 1",
        city="Istanbul",
        district="Kadikoy",
    )
    db.add(shop)
    db.flush()

    owner_mem = ShopMembership(shop_id=shop.id, user_id=owner_id, role="owner", status="active")
    staff_mem = ShopMembership(
        shop_id=shop.id, user_id=staff_user_id, role="staff", status="active"
    )
    db.add_all([owner_mem, staff_mem])
    db.flush()

    staff = StaffProfile(
        shop_id=shop.id,
        membership_id=staff_mem.id,
        user_id=staff_user_id,
        display_name="Master Barber",
        commission_rate=staff_commission_rate,
    )
    db.add(staff)
    db.flush()

    now = datetime.now(UTC)
    b_start = start_at or (now + timedelta(days=1))
    booking = Booking(
        shop_id=shop.id,
        customer_user_id=customer_id,
        staff_profile_id=staff.id,
        status=booking_status,
        booking_source="app",
        start_at=b_start,
        end_at=b_start + timedelta(minutes=30),
        blocked_end_at=b_start + timedelta(minutes=35),
        total_service_minutes=30,
        buffer_minutes=5,
        subtotal_amount=subtotal,
        currency="TRY",
        shop_timezone="Europe/Istanbul",
        cancelled_at=cancelled_at,
        is_late_cancellation=is_late_cancellation,
    )
    db.add(booking)
    db.commit()
    db.refresh(shop)
    db.refresh(staff)
    db.refresh(booking)
    return shop, staff, booking


def test_digital_payment_rejects_card_data_and_is_idempotent(
    payments_env: tuple[TestClient, sessionmaker[Session], InMemorySmsSender, Settings],
) -> None:
    client, session_factory, sms_sender, _ = payments_env
    owner_id, _ = _login_user(client, sms_sender, phone="+905551000001")
    staff_id, _ = _login_user(client, sms_sender, phone="+905551000002")
    cust_id, cust_headers = _login_user(client, sms_sender, phone="+905551000003")

    with session_factory() as db:
        _, _, booking = _seed_shop_and_booking(
            db, owner_id=owner_id, staff_user_id=staff_id, customer_id=cust_id
        )

    # Reject raw PAN/CVV
    bad_resp = client.post(
        "/api/v1/payments/digital/initiate",
        headers={**cust_headers, "Idempotency-Key": "pay-pan-reject"},
        json={
            "booking_id": str(booking.id),
            "payment_kind": "deposit",
            "card_number": "4111111111111111",
            "cvv": "123",
        },
    )
    assert bad_resp.status_code == 422

    # Valid initiation (server computes 20% deposit of 500.00 = 100.00)
    resp1 = client.post(
        "/api/v1/payments/digital/initiate",
        headers={**cust_headers, "Idempotency-Key": "pay-init-1"},
        json={"booking_id": str(booking.id), "payment_kind": "deposit"},
    )
    assert resp1.status_code == 201
    p1 = resp1.json()
    assert Decimal(p1["gross_amount"]) == Decimal("100.00")
    assert p1["status"] == "requires_action"
    assert p1["checkout_url"].startswith("https://sandbox-checkout.barber.local/pay/")

    # Idempotent replay
    resp2 = client.post(
        "/api/v1/payments/digital/initiate",
        headers={**cust_headers, "Idempotency-Key": "pay-init-1"},
        json={"booking_id": str(booking.id), "payment_kind": "deposit"},
    )
    assert resp2.status_code == 201
    assert resp2.json()["id"] == p1["id"]

    # Server-to-server verification captures payment and writes balanced ledger
    ver = client.post(f"/api/v1/payments/digital/{p1['id']}/verify", headers=cust_headers)
    assert ver.status_code == 200
    assert ver.json()["status"] == "captured"


def test_sandbox_failure_timeout_and_webhook_replay_and_idempotency(
    payments_env: tuple[TestClient, sessionmaker[Session], InMemorySmsSender, Settings],
) -> None:
    client, session_factory, sms_sender, settings = payments_env
    owner_id, owner_headers = _login_user(client, sms_sender, phone="+905551000011")
    staff_id, _ = _login_user(client, sms_sender, phone="+905551000012")
    cust_id, cust_headers = _login_user(client, sms_sender, phone="+905551000013")

    with session_factory() as db:
        shop, _, booking = _seed_shop_and_booking(
            db, owner_id=owner_id, staff_user_id=staff_id, customer_id=cust_id
        )

    # Failure scenario
    fail_init = client.post(
        "/api/v1/payments/digital/initiate",
        headers={**cust_headers, "Idempotency-Key": "pay-fail-1"},
        json={"booking_id": str(booking.id), "payment_kind": "deposit", "scenario": "fail"},
    )
    assert fail_init.status_code == 201
    fail_ver = client.post(
        f"/api/v1/payments/digital/{fail_init.json()['id']}/verify", headers=cust_headers
    )
    assert fail_ver.status_code == 200
    assert fail_ver.json()["status"] == "failed"
    assert fail_ver.json()["failed_reason"] == "sandbox_card_declined"

    # Timeout scenario
    to_init = client.post(
        "/api/v1/payments/digital/initiate",
        headers={**cust_headers, "Idempotency-Key": "pay-timeout-1"},
        json={"booking_id": str(booking.id), "payment_kind": "deposit", "scenario": "timeout"},
    )
    assert to_init.status_code == 201
    to_ver = client.post(
        f"/api/v1/payments/digital/{to_init.json()['id']}/verify", headers=cust_headers
    )
    assert to_ver.status_code == 200
    assert to_ver.json()["status"] == "requires_action"
    assert to_ver.json()["failed_reason"] == "sandbox_gateway_timeout"

    # Webhook signature & replay checks
    wh_init = client.post(
        "/api/v1/payments/digital/initiate",
        headers={**cust_headers, "Idempotency-Key": "pay-wh-1"},
        json={"booking_id": str(booking.id), "payment_kind": "full"},
    )
    assert wh_init.status_code == 201
    psp_pid = wh_init.json()["psp_payment_id"]
    pay_id = wh_init.json()["id"]

    body = json.dumps(
        {
            "event_id": "evt_capture_001",
            "event_type": "payment.captured",
            "psp_payment_id": psp_pid,
        }
    ).encode("utf-8")
    now_ts = str(int(datetime.now(UTC).timestamp()))
    sig = compute_webhook_signature(settings.payment_webhook_secret, now_ts, body)

    # Bad signature
    bad_sig_resp = client.post(
        "/api/v1/payments/webhooks/sandbox_psp",
        content=body,
        headers={"X-PSP-Signature": "deadbeef", "X-PSP-Timestamp": now_ts},
    )
    assert bad_sig_resp.status_code == 401

    # Expired timestamp (replay attack)
    old_ts = str(int((datetime.now(UTC) - timedelta(minutes=20)).timestamp()))
    old_sig = compute_webhook_signature(settings.payment_webhook_secret, old_ts, body)
    replay_resp = client.post(
        "/api/v1/payments/webhooks/sandbox_psp",
        content=body,
        headers={"X-PSP-Signature": old_sig, "X-PSP-Timestamp": old_ts},
    )
    assert replay_resp.status_code == 401

    # Valid webhook
    ok_resp = client.post(
        "/api/v1/payments/webhooks/sandbox_psp",
        content=body,
        headers={"X-PSP-Signature": sig, "X-PSP-Timestamp": now_ts},
    )
    assert ok_resp.status_code == 200
    assert ok_resp.json()["processing_status"] == "processed"

    # Duplicate webhook must be ignored without duplicating ledger entries
    dup_resp = client.post(
        "/api/v1/payments/webhooks/sandbox_psp",
        content=body,
        headers={"X-PSP-Signature": sig, "X-PSP-Timestamp": now_ts},
    )
    assert dup_resp.status_code == 200
    assert dup_resp.json()["processing_status"] == "ignored_duplicate"

    with session_factory() as db:
        entries = list(
            db.scalars(
                select(LedgerEntry).where(
                    LedgerEntry.payment_id == UUID(pay_id),
                    LedgerEntry.entry_type == "charge_capture",
                )
            )
        )
        assert len(entries) == 1

    # Partial refund + second partial refund + chargeback lifecycle
    r1 = client.post(
        f"/api/v1/payments/{pay_id}/refunds",
        headers={**owner_headers, "Idempotency-Key": "ref-1"},
        json={"amount": "100.00", "reason": "partial adjustment"},
    )
    assert r1.status_code == 201
    assert r1.json()["refund_type"] == "partial"

    over_r = client.post(
        f"/api/v1/payments/{pay_id}/refunds",
        headers={**owner_headers, "Idempotency-Key": "ref-over"},
        json={"amount": "450.00"},
    )
    assert over_r.status_code == 422

    # Chargeback opened + won
    cb_open_body = json.dumps(
        {
            "event_id": "evt_cb_open_1",
            "event_type": "chargeback.opened",
            "psp_payment_id": psp_pid,
            "psp_dispute_id": "disp_001",
            "amount": "200.00",
            "reason": "unrecognized_charge",
        }
    ).encode("utf-8")
    cb_open_sig = compute_webhook_signature(settings.payment_webhook_secret, now_ts, cb_open_body)
    assert (
        client.post(
            "/api/v1/payments/webhooks/sandbox_psp",
            content=cb_open_body,
            headers={"X-PSP-Signature": cb_open_sig, "X-PSP-Timestamp": now_ts},
        ).status_code
        == 200
    )

    cb_won_body = json.dumps(
        {
            "event_id": "evt_cb_won_1",
            "event_type": "chargeback.won",
            "psp_dispute_id": "disp_001",
        }
    ).encode("utf-8")
    cb_won_sig = compute_webhook_signature(settings.payment_webhook_secret, now_ts, cb_won_body)
    assert (
        client.post(
            "/api/v1/payments/webhooks/sandbox_psp",
            content=cb_won_body,
            headers={"X-PSP-Signature": cb_won_sig, "X-PSP-Timestamp": now_ts},
        ).status_code
        == 200
    )

    # Reconciliation check
    p_start = (datetime.now(UTC) - timedelta(hours=1)).isoformat()
    p_end = (datetime.now(UTC) + timedelta(hours=1)).isoformat()
    rec = client.get(
        f"/api/v1/shops/{shop.id}/reconciliation",
        headers=owner_headers,
        params={"period_start": p_start, "period_end": p_end},
    )
    assert rec.status_code == 200
    rec_data = rec.json()
    assert rec_data["ledger_balanced"] is True
    assert Decimal(rec_data["discrepancy_amount"]) == Decimal("0.00")
    assert rec_data["is_reconciled"] is True
    assert Decimal(rec_data["refunds_succeeded_total"]) == Decimal("100.00")


def test_cash_vs_digital_and_business_models_and_payouts(
    payments_env: tuple[TestClient, sessionmaker[Session], InMemorySmsSender, Settings],
) -> None:
    client, session_factory, sms_sender, _ = payments_env
    owner_id, owner_headers = _login_user(client, sms_sender, phone="+905551000021")
    staff_id, staff_headers = _login_user(client, sms_sender, phone="+905551000022")
    cust_id, cust_headers = _login_user(client, sms_sender, phone="+905551000023")

    with session_factory() as db:
        shop, staff, booking = _seed_shop_and_booking(
            db,
            owner_id=owner_id,
            staff_user_id=staff_id,
            customer_id=cust_id,
            business_model="chair_rental",
            subtotal=Decimal("400.00"),
            staff_commission_rate=Decimal("0.25"),
        )

    # Digital full payment in chair_rental
    pay = client.post(
        "/api/v1/payments/digital/initiate",
        headers={**cust_headers, "Idempotency-Key": "cr-dig-1"},
        json={"booking_id": str(booking.id), "payment_kind": "full"},
    )
    assert pay.status_code == 201
    pay_id = pay.json()["id"]
    ver = client.post(f"/api/v1/payments/digital/{pay_id}/verify", headers=cust_headers)
    assert ver.status_code == 200
    assert ver.json()["status"] == "captured"

    # Cash payment separate state machine: expected -> collected
    cash = client.post(
        "/api/v1/payments/cash",
        headers={**staff_headers, "Idempotency-Key": "cr-cash-1"},
        json={"booking_id": str(booking.id)},
    )
    assert cash.status_code == 201
    assert cash.json()["status"] == "expected"
    col = client.post(
        f"/api/v1/payments/cash/{cash.json()['id']}/collect",
        headers=staff_headers,
    )
    assert col.status_code == 200
    assert col.json()["status"] == "collected"

    # Staff in chair_rental can view their own ledger summary
    staff_ledger = client.get(
        f"/api/v1/shops/{shop.id}/ledger/summary",
        headers=staff_headers,
    )
    assert staff_ledger.status_code == 200
    assert staff_ledger.json()["staff_profile_id"] == str(staff.id)
    assert Decimal(staff_ledger.json()["staff_earnings_total"]) > Decimal("0.00")

    # Payout before onboarding is blocked_onboarding
    p_start = (datetime.now(UTC) - timedelta(hours=1)).isoformat()
    p_end = (datetime.now(UTC) + timedelta(hours=1)).isoformat()
    blocked_po = client.post(
        f"/api/v1/shops/{shop.id}/payouts",
        headers={**owner_headers, "Idempotency-Key": "po-blocked-1"},
        json={
            "staff_profile_id": str(staff.id),
            "period_start": p_start,
            "period_end": p_end,
        },
    )
    assert blocked_po.status_code == 201
    assert blocked_po.json()["status"] == "blocked_onboarding"

    # Complete PSP sub-merchant onboarding (no raw IBAN stored)
    onb = client.post(
        f"/api/v1/shops/{shop.id}/psp-onboarding",
        headers=owner_headers,
        json={
            "staff_profile_id": str(staff.id),
            "psp_provider": "sandbox_psp",
            "psp_submerchant_id": "sub_chair_001",
            "kyc_status": "verified",
            "masked_iban_last4": "4321",
        },
    )
    assert onb.status_code == 200
    assert onb.json()["kyc_status"] == "verified"

    paid_po = client.post(
        f"/api/v1/shops/{shop.id}/payouts",
        headers={**owner_headers, "Idempotency-Key": "po-paid-1"},
        json={
            "staff_profile_id": str(staff.id),
            "period_start": p_start,
            "period_end": p_end,
        },
    )
    assert paid_po.status_code == 201
    assert paid_po.json()["status"] == "paid"
    assert paid_po.json()["payout_type"] == "chair_payout"


def test_phase00_cancellation_and_noshow_deposit_policy(
    payments_env: tuple[TestClient, sessionmaker[Session], InMemorySmsSender, Settings],
) -> None:
    client, session_factory, sms_sender, _ = payments_env
    owner_id, owner_headers = _login_user(client, sms_sender, phone="+905551000031")
    staff_id, _ = _login_user(client, sms_sender, phone="+905551000032")
    cust_id, cust_headers = _login_user(client, sms_sender, phone="+905551000033")

    now = datetime.now(UTC)
    # 1) Free cancellation (>= 2h before start_at)
    with session_factory() as db:
        _, _, b_free = _seed_shop_and_booking(
            db,
            owner_id=owner_id,
            staff_user_id=staff_id,
            customer_id=cust_id,
            booking_status="confirmed",
            start_at=now + timedelta(hours=5),
        )
    p_free = client.post(
        "/api/v1/payments/digital/initiate",
        headers={**cust_headers, "Idempotency-Key": "pol-free-1"},
        json={"booking_id": str(b_free.id), "payment_kind": "deposit"},
    )
    assert p_free.status_code == 201
    client.post(f"/api/v1/payments/digital/{p_free.json()['id']}/verify", headers=cust_headers)

    with session_factory() as db:
        b = db.get(Booking, b_free.id)
        assert b is not None
        b.status = "cancelled_by_customer"
        b.cancelled_at = now
        db.commit()

    pol_free = client.post(
        f"/api/v1/bookings/{b_free.id}/payment-policy/apply",
        headers={**cust_headers, "Idempotency-Key": "pol-apply-free"},
    )
    assert pol_free.status_code == 200
    assert pol_free.json()["decision"] == "free_cancel"
    assert pol_free.json()["refund_eligible"] is True
    assert Decimal(pol_free.json()["refund_amount"]) == Decimal("100.00")

    # 2) No-show -> deposit forfeited
    with session_factory() as db:
        _, _, b_ns = _seed_shop_and_booking(
            db,
            owner_id=owner_id,
            staff_user_id=staff_id,
            customer_id=cust_id,
            booking_status="confirmed",
            start_at=now + timedelta(hours=3),
        )
    p_ns = client.post(
        "/api/v1/payments/digital/initiate",
        headers={**cust_headers, "Idempotency-Key": "pol-ns-1"},
        json={"booking_id": str(b_ns.id), "payment_kind": "deposit"},
    )
    assert p_ns.status_code == 201
    client.post(f"/api/v1/payments/digital/{p_ns.json()['id']}/verify", headers=cust_headers)

    with session_factory() as db:
        b2 = db.get(Booking, b_ns.id)
        assert b2 is not None
        b2.status = "no_show"
        db.commit()

    pol_ns = client.post(
        f"/api/v1/bookings/{b_ns.id}/payment-policy/apply",
        headers={**owner_headers, "Idempotency-Key": "pol-apply-ns"},
    )
    assert pol_ns.status_code == 200
    assert pol_ns.json()["decision"] == "no_show_forfeit"
    assert pol_ns.json()["refund_eligible"] is False
    assert Decimal(pol_ns.json()["forfeited_amount"]) == Decimal("100.00")


def test_live_payment_mode_requires_explicit_production_approval() -> None:
    dev_settings = Settings(app_env=AppEnv.DEVELOPMENT, payments_live_enabled=False)
    with pytest.raises(AppAPIError) as exc:
        ensure_live_mode_allowed(dev_settings)
    assert exc.value.code == "live_payments_disabled"

    with pytest.raises(ValueError):
        Settings(app_env=AppEnv.STAGING, debug=False, payments_live_enabled=True)
