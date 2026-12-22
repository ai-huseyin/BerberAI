"""Comprehensive tests for Phase 12 super admin, RBAC, finance, analytics, and exports."""

from __future__ import annotations

import os
from collections.abc import Generator
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any, cast
from urllib.parse import parse_qs, urlparse
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import StaticPool, Table, create_engine, event, text
from sqlalchemy.orm import Session, sessionmaker

import app.db.models  # noqa: F401
from app.core.config import AppEnv, Settings, get_settings
from app.db.session import get_db_session
from app.main import create_app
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
from app.modules.bookings.models import Booking, BookingItem
from app.modules.identity.dependencies import (
    get_oidc_verifier,
    get_rate_limiter,
    get_sms_monitor,
    get_sms_sender,
)
from app.modules.identity.models import MfaEnrollment, PlatformRole, User, UserSession
from app.modules.identity.oidc import StubOidcTokenVerifier
from app.modules.identity.rate_limit import SlidingWindowRateLimiter, SmsAbuseMonitor
from app.modules.identity.security import create_access_token
from app.modules.identity.sms import InMemorySmsSender
from app.modules.payments.models import (
    CashPayment,
    Chargeback,
    LedgerEntry,
    Payment,
    Payout,
    Refund,
)
from app.modules.reviews.models import Review
from app.modules.scheduling.models import WorkingHour
from app.modules.services.models import Service, StaffService
from app.modules.shops.models import Shop, ShopMembership, ShopReport, StaffProfile
from app.modules.trust_loyalty.models import (
    LoyaltyAccount,
    LoyaltyRedemption,
    LoyaltyReward,
    LoyaltyTransaction,
    TrustRiskEvent,
)
from tests.identity_test_helpers import IDENTITY_TEST_TABLES

PHASE12_TEST_TABLES: list[Any] = [
    *IDENTITY_TEST_TABLES,
    ShopMembership.__table__,
    StaffProfile.__table__,
    ShopReport.__table__,
    Service.__table__,
    StaffService.__table__,
    WorkingHour.__table__,
    Booking.__table__,
    BookingItem.__table__,
    Payment.__table__,
    CashPayment.__table__,
    Refund.__table__,
    Chargeback.__table__,
    Payout.__table__,
    LedgerEntry.__table__,
    Review.__table__,
    TrustRiskEvent.__table__,
    LoyaltyAccount.__table__,
    LoyaltyTransaction.__table__,
    LoyaltyReward.__table__,
    LoyaltyRedemption.__table__,
    AuditLog.__table__,
    PlatformPlanVersion.__table__,
    ReconciliationRun.__table__,
    ReconciliationDiscrepancy.__table__,
    SupportTicket.__table__,
    AbuseCase.__table__,
    ShopDailyMetric.__table__,
    ExportJob.__table__,
]


def _setup_test_app() -> tuple[TestClient, sessionmaker[Session], Settings]:
    os.environ["APP_ENV"] = "test"
    settings = Settings(
        app_env=AppEnv.TEST,
        jwt_secret_key="test-jwt-secret-key-phase12-long-enough",
        otp_hmac_secret="test-otp-hmac-secret-phase12-long-enough",
        media_signing_secret="test-media-signing-secret-phase12-long",
        admin_session_max_age_seconds=3600,
        step_up_ttl_seconds=600,
        export_rate_limit_per_15m=3,
    )
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )

    @event.listens_for(engine, "connect")
    def _enable_fk(dbapi_connection: Any, _connection_record: Any) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()
        dbapi_connection.create_function("ST_GeogFromText", 1, lambda x: x)
        dbapi_connection.create_function("AsBinary", 1, lambda x: x)

    with engine.begin() as conn:
        conn.execute(
            text(
                "CREATE TABLE IF NOT EXISTS shops ("
                "id CHAR(36) PRIMARY KEY, "
                "owner_user_id CHAR(36) NOT NULL REFERENCES users(id), "
                "name VARCHAR(160) NOT NULL, "
                "slug VARCHAR(180) NOT NULL UNIQUE, "
                "description TEXT, "
                "business_model VARCHAR(24) NOT NULL DEFAULT 'single_cashier', "
                "approval_status VARCHAR(24) NOT NULL DEFAULT 'approved', "
                "booking_approval_mode VARCHAR(16) NOT NULL DEFAULT 'auto', "
                "timezone VARCHAR(64) NOT NULL DEFAULT 'Europe/Istanbul', "
                "currency VARCHAR(3) NOT NULL DEFAULT 'TRY', "
                "address_line VARCHAR(320) NOT NULL DEFAULT 'Test', "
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

    tables_to_create = list(dict.fromkeys(cast(list[Table], PHASE12_TEST_TABLES)))
    for tbl in tables_to_create:
        tbl.create(bind=engine, checkfirst=True)

    session_factory = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
    rate_limiter = SlidingWindowRateLimiter()
    sms_sender = InMemorySmsSender()
    sms_monitor = SmsAbuseMonitor(threshold_per_hour=100)
    oidc_verifier = StubOidcTokenVerifier()

    app = create_app()

    def _override_db() -> Generator[Session, None, None]:
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db_session] = _override_db
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_rate_limiter] = lambda: rate_limiter
    app.dependency_overrides[get_sms_sender] = lambda: sms_sender
    app.dependency_overrides[get_sms_monitor] = lambda: sms_monitor
    app.dependency_overrides[get_oidc_verifier] = lambda: oidc_verifier

    return TestClient(app), session_factory, settings


def _create_user_with_token(
    db: Session,
    settings: Settings,
    *,
    display_name: str,
    platform_role: str | None = None,
    with_mfa: bool = False,
    step_up_recent: bool = False,
    session_age_seconds: int = 0,
) -> tuple[User, str, UserSession]:
    now = datetime.now(UTC)
    user = User(display_name=display_name, status="active")
    db.add(user)
    db.flush()

    if platform_role:
        db.add(PlatformRole(user_id=user.id, role=platform_role))
    if with_mfa:
        db.add(
            MfaEnrollment(
                user_id=user.id,
                totp_secret="JBSWY3DPEHPK3PXP",
                is_active=True,
                verified_at=now,
                recovery_codes_hashes="[]",
            )
        )

    session_created = now - timedelta(seconds=session_age_seconds)
    session = UserSession(
        user_id=user.id,
        device_id=f"dev-{user.id}",
        device_name="Admin Test Browser",
        token_family_id=uuid4(),
        refresh_token_hash=f"hash-{user.id}",
        expires_at=now + timedelta(days=7),
        mfa_verified_at=now if step_up_recent else None,
        created_at=session_created,
    )
    db.add(session)
    db.flush()

    token = create_access_token(
        user_id=user.id,
        session_id=session.id,
        secret=settings.jwt_secret_key,
        ttl_minutes=15,
    )
    db.commit()
    return user, token, session


def _headers(token: str, cid: str = "corr-phase12-test") -> dict[str, str]:
    return {"Authorization": f"Bearer {token}", "X-Correlation-ID": cid}


def test_admin_mfa_short_session_step_up_and_least_privilege_rbac() -> None:
    client, session_factory, settings = _setup_test_app()
    with session_factory() as db:
        _, customer_tok, _ = _create_user_with_token(db, settings, display_name="Customer")
        _, no_mfa_admin_tok, _ = _create_user_with_token(
            db, settings, display_name="NoMfaOwner", platform_role="platform_owner", with_mfa=False
        )
        _, expired_sess_tok, _ = _create_user_with_token(
            db,
            settings,
            display_name="OldSessionOwner",
            platform_role="platform_owner",
            with_mfa=True,
            step_up_recent=True,
            session_age_seconds=7200,
        )
        _, support_tok, _ = _create_user_with_token(
            db,
            settings,
            display_name="SupportAgent",
            platform_role="support",
            with_mfa=True,
            step_up_recent=True,
        )
        _, finance_no_stepup_tok, _ = _create_user_with_token(
            db,
            settings,
            display_name="FinanceNoStepUp",
            platform_role="finance",
            with_mfa=True,
            step_up_recent=False,
        )
        _, finance_tok, _ = _create_user_with_token(
            db,
            settings,
            display_name="FinanceAdmin",
            platform_role="finance",
            with_mfa=True,
            step_up_recent=True,
        )

    # Non-admin rejected
    assert client.get("/api/v1/admin/session", headers=_headers(customer_tok)).status_code == 403

    # Admin without MFA rejected
    res_no_mfa = client.get("/api/v1/admin/session", headers=_headers(no_mfa_admin_tok))
    assert res_no_mfa.status_code == 403
    assert res_no_mfa.json()["error"]["code"] == "MFA_REQUIRED"

    # Expired short session rejected
    res_old = client.get("/api/v1/admin/session", headers=_headers(expired_sess_tok))
    assert res_old.status_code == 401
    assert res_old.json()["error"]["code"] == "ADMIN_SESSION_EXPIRED"

    # Support cannot read finance plans
    res_sup = client.get("/api/v1/admin/finance/plans", headers=_headers(support_tok))
    assert res_sup.status_code == 403
    assert res_sup.json()["error"]["code"] == "ADMIN_PERMISSION_DENIED"

    # Finance without step-up cannot create plan version
    res_step = client.post(
        "/api/v1/admin/finance/plans",
        headers=_headers(finance_no_stepup_tok),
        json={
            "plan_code": "standard",
            "commission_rate": "0.0500",
            "monthly_subscription_fee": "499.00",
            "currency": "TRY",
            "reason": "Initial standard plan",
        },
    )
    assert res_step.status_code == 403
    assert res_step.json()["error"]["code"] == "STEP_UP_REQUIRED"

    # Finance with step-up succeeds, but cannot resolve support tickets
    res_ok = client.get("/api/v1/admin/session", headers=_headers(finance_tok))
    assert res_ok.status_code == 200
    assert "finance:plans:write" in res_ok.json()["permissions"]

    res_fin_sup = client.get("/api/v1/admin/support/tickets", headers=_headers(finance_tok))
    assert res_fin_sup.status_code == 403


def test_versioned_plans_and_audit_logs_do_not_mutate_history() -> None:
    client, session_factory, settings = _setup_test_app()
    with session_factory() as db:
        _, finance_tok, _ = _create_user_with_token(
            db,
            settings,
            display_name="FinanceAdmin",
            platform_role="finance",
            with_mfa=True,
            step_up_recent=True,
        )

    r1 = client.post(
        "/api/v1/admin/finance/plans",
        headers=_headers(finance_tok, "corr-plan-v1"),
        json={
            "plan_code": "pro",
            "commission_rate": "0.0500",
            "monthly_subscription_fee": "799.00",
            "currency": "TRY",
            "reason": "Launch pro plan v1",
        },
    )
    assert r1.status_code == 201
    assert r1.json()["version"] == 1
    assert r1.json()["is_active"] is True

    r2 = client.post(
        "/api/v1/admin/finance/plans",
        headers=_headers(finance_tok, "corr-plan-v2"),
        json={
            "plan_code": "pro",
            "commission_rate": "0.0650",
            "monthly_subscription_fee": "899.00",
            "currency": "TRY",
            "reason": "Q1 commission adjustment",
        },
    )
    assert r2.status_code == 201
    assert r2.json()["version"] == 2
    assert r2.json()["is_active"] is True

    plans = client.get("/api/v1/admin/finance/plans?plan_code=pro", headers=_headers(finance_tok))
    assert plans.status_code == 200
    items = plans.json()
    assert len(items) == 2
    assert items[0]["version"] == 2 and items[0]["is_active"] is True
    assert items[1]["version"] == 1 and items[1]["is_active"] is False

    audits = client.get(
        "/api/v1/admin/audit-logs?entity_type=platform_plan_version",
        headers=_headers(finance_tok),
    )
    assert audits.status_code == 200
    assert len(audits.json()) == 2
    assert audits.json()[0]["reason"] == "Q1 commission adjustment"
    assert audits.json()[0]["correlation_id"] == "corr-plan-v2"


def test_psp_reconciliation_and_internal_ledger_discrepancies_separated() -> None:
    client, session_factory, settings = _setup_test_app()
    now = datetime.now(UTC)
    with session_factory() as db:
        owner, finance_tok, _ = _create_user_with_token(
            db,
            settings,
            display_name="FinanceOwner",
            platform_role="finance",
            with_mfa=True,
            step_up_recent=True,
        )
        cust, _, _ = _create_user_with_token(db, settings, display_name="Cust")
        shop = Shop(
            owner_user_id=owner.id,
            name="Test Shop",
            slug="test-shop-recon",
            business_model="single_cashier",
            city="Istanbul",
            district="Kadikoy",
            address_line="Test 1",
            timezone="Europe/Istanbul",
            approval_status="approved",
        )
        db.add(shop)
        db.flush()
        membership = ShopMembership(
            shop_id=shop.id, user_id=owner.id, role="owner", status="active"
        )
        db.add(membership)
        db.flush()
        staff = StaffProfile(
            shop_id=shop.id,
            membership_id=membership.id,
            user_id=owner.id,
            display_name="Ali",
            is_bookable=True,
        )
        db.add(staff)
        db.flush()
        booking = Booking(
            shop_id=shop.id,
            customer_user_id=cust.id,
            staff_profile_id=staff.id,
            status="completed",
            start_at=now - timedelta(hours=2),
            end_at=now - timedelta(hours=1),
            blocked_end_at=now - timedelta(hours=1),
            total_service_minutes=60,
            buffer_minutes=0,
            subtotal_amount=Decimal("200.00"),
            shop_timezone="Europe/Istanbul",
        )
        db.add(booking)
        db.flush()
        payment = Payment(
            shop_id=shop.id,
            booking_id=booking.id,
            customer_user_id=cust.id,
            staff_profile_id=staff.id,
            psp_provider="iyzico",
            psp_payment_id="psp_pay_1",
            idempotency_key="idem-recon-1",
            payment_kind="deposit",
            business_model_snapshot="single_cashier",
            status="captured",
            gross_amount=Decimal("100.00"),
            platform_commission_amount=Decimal("5.00"),
            psp_fee_amount=Decimal("2.00"),
            tax_amount=Decimal("0.00"),
            commission_rate_snapshot=Decimal("0.0500"),
            shop_net_amount=Decimal("93.00"),
            staff_earning_amount=Decimal("0.00"),
            captured_at=now - timedelta(hours=1),
        )
        db.add(payment)
        db.flush()
        # Intentionally mismatch ledger charge_capture (90.00 vs 100.00)
        db.add(
            LedgerEntry(
                shop_id=shop.id,
                payment_id=payment.id,
                booking_id=booking.id,
                entry_type="charge_capture",
                direction="debit",
                amount=Decimal("90.00"),
                account_code="psp_clearing",
                description="Mismatched capture",
            )
        )
        db.commit()

    res = client.post(
        "/api/v1/admin/finance/reconciliation/runs",
        headers=_headers(finance_tok, "corr-recon-1"),
        json={
            "psp_provider": "iyzico",
            "period_start": (now - timedelta(days=1)).isoformat(),
            "period_end": (now + timedelta(days=1)).isoformat(),
            "psp_items": [
                {
                    "psp_payment_id": "psp_pay_1",
                    "gross_amount": "105.00",
                    "currency": "TRY",
                    "status": "captured",
                }
            ],
        },
    )
    assert res.status_code == 201
    data = res.json()
    assert data["psp_discrepancy_count"] == 1
    assert data["ledger_discrepancy_count"] == 1
    assert data["psp_discrepancies"][0]["discrepancy_type"] == "amount_mismatch"
    assert data["ledger_discrepancies"][0]["discrepancy_type"] == "payment_ledger_mismatch"

    # Resolve both discrepancies
    for disc in data["psp_discrepancies"] + data["ledger_discrepancies"]:
        r_res = client.post(
            f"/api/v1/admin/finance/reconciliation/runs/{data['id']}/discrepancies/{disc['id']}/resolve",
            headers=_headers(finance_tok, "corr-recon-resolve"),
            json={"decision": "resolved", "reason": "Verified manually with PSP"},
        )
        assert r_res.status_code == 200
        assert r_res.json()["status"] == "resolved"

    run_get = client.get(
        f"/api/v1/admin/finance/reconciliation/runs/{data['id']}",
        headers=_headers(finance_tok),
    )
    assert run_get.status_code == 200
    assert run_get.json()["status"] == "resolved"


def test_shop_analytics_tenant_isolation_and_dashboard_accuracy() -> None:
    client, session_factory, settings = _setup_test_app()
    now = datetime.now(UTC)
    with session_factory() as db:
        owner_a, tok_a, _ = _create_user_with_token(db, settings, display_name="OwnerA")
        owner_b, tok_b, _ = _create_user_with_token(db, settings, display_name="OwnerB")
        staff_user, tok_staff, _ = _create_user_with_token(db, settings, display_name="StaffA")
        cust, _, _ = _create_user_with_token(db, settings, display_name="Ahmet Yilmaz")

        shop_a = Shop(
            owner_user_id=owner_a.id,
            name="Shop A",
            slug="shop-a-analytics",
            business_model="single_cashier",
            city="Istanbul",
            district="Besiktas",
            address_line="Addr A",
            timezone="Europe/Istanbul",
            approval_status="approved",
        )
        shop_b = Shop(
            owner_user_id=owner_b.id,
            name="Shop B",
            slug="shop-b-analytics",
            business_model="single_cashier",
            city="Istanbul",
            district="Sisli",
            address_line="Addr B",
            timezone="Europe/Istanbul",
            approval_status="approved",
        )
        db.add_all([shop_a, shop_b])
        db.flush()

        db.add(ShopMembership(shop_id=shop_a.id, user_id=owner_a.id, role="owner", status="active"))
        db.add(ShopMembership(shop_id=shop_b.id, user_id=owner_b.id, role="owner", status="active"))
        staff_mem = ShopMembership(
            shop_id=shop_a.id, user_id=staff_user.id, role="staff", status="active"
        )
        db.add(staff_mem)
        db.flush()

        sp = StaffProfile(
            shop_id=shop_a.id,
            membership_id=staff_mem.id,
            user_id=staff_user.id,
            display_name="Master Barber",
            is_bookable=True,
        )
        db.add(sp)
        db.flush()

        svc = Service(
            shop_id=shop_a.id,
            name="Fade Cut",
            duration_minutes=30,
            buffer_minutes=5,
            price_amount=Decimal("300.00"),
        )
        db.add(svc)
        db.flush()

        b1 = Booking(
            shop_id=shop_a.id,
            customer_user_id=cust.id,
            staff_profile_id=sp.id,
            status="completed",
            start_at=now - timedelta(hours=3),
            end_at=now - timedelta(hours=2, minutes=30),
            blocked_end_at=now - timedelta(hours=2, minutes=25),
            total_service_minutes=30,
            buffer_minutes=5,
            subtotal_amount=Decimal("300.00"),
            shop_timezone="Europe/Istanbul",
            hair_model_snapshot={"name": "Low Taper Fade"},
        )
        b2 = Booking(
            shop_id=shop_a.id,
            customer_user_id=cust.id,
            staff_profile_id=sp.id,
            status="no_show",
            start_at=now - timedelta(hours=5),
            end_at=now - timedelta(hours=4, minutes=30),
            blocked_end_at=now - timedelta(hours=4, minutes=25),
            total_service_minutes=30,
            buffer_minutes=5,
            subtotal_amount=Decimal("300.00"),
            shop_timezone="Europe/Istanbul",
        )
        db.add_all([b1, b2])
        db.flush()
        db.add(
            BookingItem(
                shop_id=shop_a.id,
                booking_id=b1.id,
                service_id=svc.id,
                service_name_snapshot="Fade Cut",
                duration_minutes_snapshot=30,
                unit_price_snapshot=Decimal("300.00"),
            )
        )
        p1 = Payment(
            shop_id=shop_a.id,
            booking_id=b1.id,
            customer_user_id=cust.id,
            staff_profile_id=sp.id,
            psp_provider="iyzico",
            idempotency_key="idem-dash-1",
            payment_kind="full",
            business_model_snapshot="single_cashier",
            status="captured",
            gross_amount=Decimal("300.00"),
            platform_commission_amount=Decimal("15.00"),
            psp_fee_amount=Decimal("6.00"),
            tax_amount=Decimal("0.00"),
            commission_rate_snapshot=Decimal("0.0500"),
            shop_net_amount=Decimal("279.00"),
            captured_at=now - timedelta(hours=2),
        )
        db.add(p1)
        db.flush()
        db.add(
            LedgerEntry(
                shop_id=shop_a.id,
                payment_id=p1.id,
                booking_id=b1.id,
                entry_type="charge_capture",
                direction="debit",
                amount=Decimal("300.00"),
                account_code="psp_clearing",
                description="Full capture",
            )
        )
        db.add(
            Review(
                shop_id=shop_a.id,
                booking_id=b1.id,
                customer_user_id=cust.id,
                staff_profile_id=sp.id,
                rating=5,
                comment_text="Great cut",
                author_pseudonym="A*** Y***",
                status="published",
            )
        )
        db.add(
            LoyaltyAccount(
                shop_id=shop_a.id,
                customer_user_id=cust.id,
                points_balance=150,
            )
        )
        db.commit()
        shop_a_id = shop_a.id

    # Cross-tenant denied
    assert (
        client.get(
            f"/api/v1/shops/{shop_a_id}/analytics/dashboard", headers=_headers(tok_b)
        ).status_code
        == 403
    )
    # Staff cannot see owner-only staff performance / loyalty
    assert (
        client.get(
            f"/api/v1/shops/{shop_a_id}/analytics/staff-performance", headers=_headers(tok_staff)
        ).status_code
        == 403
    )

    dash = client.get(f"/api/v1/shops/{shop_a_id}/analytics/dashboard", headers=_headers(tok_a))
    assert dash.status_code == 200
    d_json = dash.json()
    assert d_json["completed_bookings"] == 1
    assert d_json["no_show_bookings"] == 1
    assert Decimal(d_json["gross_revenue"]) == Decimal("300.00")
    assert Decimal(d_json["ledger_verified_revenue"]) == Decimal("300.00")
    assert d_json["popular_services"][0]["service_name"] == "Fade Cut"
    assert d_json["popular_hair_models"][0]["model_name"] == "Low Taper Fade"

    staff_perf = client.get(
        f"/api/v1/shops/{shop_a_id}/analytics/staff-performance", headers=_headers(tok_a)
    )
    assert staff_perf.status_code == 200
    assert staff_perf.json()["staff"][0]["completed_bookings"] == 1
    assert Decimal(staff_perf.json()["staff"][0]["average_rating"]) == Decimal("5.00")

    loyalty = client.get(f"/api/v1/shops/{shop_a_id}/analytics/loyalty", headers=_headers(tok_a))
    assert loyalty.status_code == 200
    assert loyalty.json()["active_accounts"] == 1
    assert loyalty.json()["top_customers"][0]["masked_display_name"] == "A*** Y***"


def test_exports_support_and_abuse_queue() -> None:
    client, session_factory, settings = _setup_test_app()
    with session_factory() as db:
        _, support_tok, _ = _create_user_with_token(
            db,
            settings,
            display_name="SupportAgent",
            platform_role="support",
            with_mfa=True,
            step_up_recent=True,
        )
        _, mod_tok, _ = _create_user_with_token(
            db,
            settings,
            display_name="ModAgent",
            platform_role="moderation",
            with_mfa=True,
            step_up_recent=True,
        )
        cust, cust_tok, _ = _create_user_with_token(db, settings, display_name="Customer")
        shop = Shop(
            owner_user_id=cust.id,
            name="Abuse Shop",
            slug="abuse-shop",
            business_model="single_cashier",
            city="Ankara",
            district="Cankaya",
            address_line="Test",
            timezone="Europe/Istanbul",
            approval_status="approved",
        )
        db.add(shop)
        db.flush()
        db.add(
            ShopReport(
                shop_id=shop.id,
                reporter_user_id=cust.id,
                reason="fake_shop",
                details="Suspicious address",
                status="open",
            )
        )
        db.commit()

    # Support ticket workflow
    t_res = client.post(
        "/api/v1/support/tickets",
        headers=_headers(cust_tok),
        json={
            "category": "account_appeal",
            "subject": "Appeal trust score",
            "description": "My train was delayed",
        },
    )
    assert t_res.status_code == 201
    ticket_id = t_res.json()["id"]

    r_res = client.post(
        f"/api/v1/admin/support/tickets/{ticket_id}/resolve",
        headers=_headers(support_tok, "corr-support-1"),
        json={"status": "resolved", "reason": "Verified delay evidence"},
    )
    assert r_res.status_code == 200
    assert r_res.json()["status"] == "resolved"

    # Abuse queue scan and decision
    q_res = client.get("/api/v1/admin/abuse-queue", headers=_headers(mod_tok))
    assert q_res.status_code == 200
    assert len(q_res.json()) == 1
    case_id = q_res.json()[0]["id"]

    d_res = client.post(
        f"/api/v1/admin/abuse-queue/{case_id}/decide",
        headers=_headers(mod_tok, "corr-abuse-1"),
        json={
            "decision": "action_taken",
            "suspend_subject": True,
            "reason": "Confirmed fake location",
        },
    )
    assert d_res.status_code == 200
    assert d_res.json()["status"] == "action_taken"

    # Secure masked CSV export + rate limit + signature check
    exp1 = client.post(
        "/api/v1/admin/exports",
        headers=_headers(support_tok, "corr-exp-1"),
        json={"export_type": "audit_logs", "reason": "Compliance review"},
    )
    assert exp1.status_code == 201
    dl_url = exp1.json()["download_url"]
    parsed = urlparse(dl_url)
    qs = parse_qs(parsed.query)

    # Tampered signature rejected
    bad_url = f"{parsed.path}?expires={qs['expires'][0]}&token=tampered"
    assert client.get(bad_url, headers=_headers(support_tok)).status_code == 403

    # Wrong user rejected
    assert client.get(dl_url, headers=_headers(mod_tok)).status_code == 403

    # Valid download succeeds
    dl_res = client.get(dl_url, headers=_headers(support_tok))
    assert dl_res.status_code == 200
    assert "text/csv" in dl_res.headers["content-type"]

    # Rate limit enforced (limit=3 per 15m)
    assert (
        client.post(
            "/api/v1/admin/exports",
            headers=_headers(support_tok),
            json={"export_type": "audit_logs", "reason": "Second"},
        ).status_code
        == 201
    )
    assert (
        client.post(
            "/api/v1/admin/exports",
            headers=_headers(support_tok),
            json={"export_type": "audit_logs", "reason": "Third"},
        ).status_code
        == 201
    )
    assert (
        client.post(
            "/api/v1/admin/exports",
            headers=_headers(support_tok),
            json={"export_type": "audit_logs", "reason": "Fourth"},
        ).status_code
        == 429
    )
