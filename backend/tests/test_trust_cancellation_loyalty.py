"""Comprehensive tests for Phase 11 cancellation/no-show policy, trust, disputes, and loyalty."""

from __future__ import annotations

import os
from collections.abc import Generator
from datetime import UTC, datetime, time, timedelta
from decimal import Decimal
from typing import Any, cast
from uuid import UUID

from fastapi.testclient import TestClient
from sqlalchemy import StaticPool, Table, create_engine, event, select, text
from sqlalchemy.orm import Session, sessionmaker

import app.db.models  # noqa: F401
from app.core.config import AppEnv, Settings, get_settings
from app.db.session import get_db_session
from app.main import create_app
from app.modules.admin.models import AuditLog
from app.modules.bookings.models import (
    Booking,
    BookingIdempotencyKey,
    BookingItem,
    OutboxEvent,
)
from app.modules.bookings.service import BookingService
from app.modules.identity.dependencies import (
    get_oidc_verifier,
    get_rate_limiter,
    get_sms_monitor,
    get_sms_sender,
)
from app.modules.identity.oidc import StubOidcTokenVerifier
from app.modules.identity.rate_limit import SlidingWindowRateLimiter, SmsAbuseMonitor
from app.modules.identity.sms import InMemorySmsSender
from app.modules.scheduling.models import Break, ScheduleException, TimeOff, WorkingHour
from app.modules.services.models import Service, StaffService
from app.modules.shops.models import Shop, ShopMembership, StaffProfile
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
from app.modules.trust_loyalty.service import TrustLoyaltyService
from tests.identity_test_helpers import IDENTITY_TEST_TABLES

PHASE11_TEST_TABLES: list[Any] = [
    *IDENTITY_TEST_TABLES,
    ShopMembership.__table__,
    StaffProfile.__table__,
    Service.__table__,
    StaffService.__table__,
    WorkingHour.__table__,
    Break.__table__,
    TimeOff.__table__,
    ScheduleException.__table__,
    Booking.__table__,
    BookingItem.__table__,
    BookingIdempotencyKey.__table__,
    OutboxEvent.__table__,
    AuditLog.__table__,
    ShopTrustPolicy.__table__,
    TrustRiskEvent.__table__,
    TrustDispute.__table__,
    CustomerExemption.__table__,
    LoyaltyAccount.__table__,
    LoyaltyTransaction.__table__,
    LoyaltyReward.__table__,
    LoyaltyRedemption.__table__,
]


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _register_phone_user(
    client: TestClient,
    sms_sender: InMemorySmsSender,
    phone: str,
) -> tuple[UUID, str]:
    req = client.post(
        "/api/v1/auth/otp/request",
        json={"phone": phone, "device_id": "phase11-device"},
    )
    assert req.status_code == 200
    code = sms_sender.sent_messages[-1].code
    verify = client.post(
        "/api/v1/auth/otp/verify",
        json={
            "challenge_id": req.json()["challenge_id"],
            "code": code,
            "device_id": "phase11-device",
        },
    )
    assert verify.status_code == 200
    body = verify.json()
    return UUID(str(body["user_id"])), str(body["access_token"])


class _Phase11Harness:
    def __init__(self) -> None:
        self.engine = create_engine(
            "sqlite+pysqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )

        @event.listens_for(self.engine, "connect")
        def _enable_fk(dbapi_connection: Any, _: Any) -> None:
            dbapi_connection.create_function("ST_GeogFromText", 1, lambda val: val)
            dbapi_connection.create_function("AsEWKB", 1, lambda val: val)
            dbapi_connection.create_function("AsBinary", 1, lambda val: val)
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        with self.engine.begin() as conn:
            for tbl in IDENTITY_TEST_TABLES:
                cast(Table, tbl).create(bind=conn, checkfirst=True)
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
                    "updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP)"
                )
            )
            for table in PHASE11_TEST_TABLES:
                if table not in IDENTITY_TEST_TABLES:
                    cast(Table, table).create(bind=conn, checkfirst=True)

        self.session_factory = sessionmaker(
            bind=self.engine,
            autoflush=False,
            autocommit=False,
            expire_on_commit=False,
        )
        self.sms_sender = InMemorySmsSender()
        self.rate_limiter = SlidingWindowRateLimiter()
        self.sms_monitor = SmsAbuseMonitor()
        self.oidc = StubOidcTokenVerifier()
        self.settings = Settings(
            app_env=AppEnv.TEST,
            database_url="sqlite+pysqlite:///:memory:",
            jwt_secret_key=os.environ.get(
                "TEST_JWT_SECRET", "phase11-test-jwt-secret-key-min-32-chars"
            ),
            otp_hmac_secret=os.environ.get(
                "TEST_OTP_SECRET", "phase11-test-otp-secret-key-min-32-chars"
            ),
        )
        app = create_app()

        def _override_db() -> Generator[Session, None, None]:
            with self.session_factory() as session:
                yield session

        app.dependency_overrides[get_db_session] = _override_db
        app.dependency_overrides[get_settings] = lambda: self.settings
        app.dependency_overrides[get_sms_sender] = lambda: self.sms_sender
        app.dependency_overrides[get_rate_limiter] = lambda: self.rate_limiter
        app.dependency_overrides[get_sms_monitor] = lambda: self.sms_monitor
        app.dependency_overrides[get_oidc_verifier] = lambda: self.oidc
        self.client = TestClient(app)


def _seed_shop_staff_service(harness: _Phase11Harness) -> dict[str, Any]:
    owner_id, owner_token = _register_phone_user(
        harness.client, harness.sms_sender, "+905551110001"
    )
    customer_id, customer_token = _register_phone_user(
        harness.client, harness.sms_sender, "+905551110002"
    )
    with harness.session_factory() as db:
        shop = Shop(
            owner_user_id=owner_id,
            name="Phase11 Barber Studio",
            slug="phase11-barber-studio",
            business_model="single_cashier",
            approval_status="approved",
            booking_approval_mode="auto",
            timezone="Europe/Istanbul",
            currency="TRY",
            address_line="Test Cad. No:11",
            city="Istanbul",
            district="Kadikoy",
            default_buffer_minutes=5,
        )
        db.add(shop)
        db.flush()

        membership = ShopMembership(
            shop_id=shop.id,
            user_id=owner_id,
            role="owner",
            status="active",
        )
        db.add(membership)
        db.flush()
        staff = StaffProfile(
            shop_id=shop.id,
            membership_id=membership.id,
            user_id=owner_id,
            display_name="Usta Ahmet",
            is_bookable=True,
        )
        db.add(staff)
        db.flush()

        service = Service(
            shop_id=shop.id,
            name="Sac Kesimi",
            duration_minutes=30,
            buffer_minutes=5,
            price_amount=Decimal("200.00"),
            currency="TRY",
            is_active=True,
        )
        db.add(service)
        db.flush()
        db.add(
            StaffService(
                shop_id=shop.id,
                staff_profile_id=staff.id,
                service_id=service.id,
                is_active=True,
            )
        )
        for day_of_week in range(7):
            db.add(
                WorkingHour(
                    shop_id=shop.id,
                    staff_profile_id=staff.id,
                    day_of_week=day_of_week,
                    start_time=time(9, 0),
                    end_time=time(21, 0),
                    is_closed=False,
                )
            )
        db.commit()
        return {
            "shop_id": shop.id,
            "staff_id": staff.id,
            "service_id": service.id,
            "owner_id": owner_id,
            "owner_token": owner_token,
            "customer_id": customer_id,
            "customer_token": customer_token,
        }


def test_shop_trust_policy_configuration_and_rbac() -> None:
    harness = _Phase11Harness()
    seed = _seed_shop_staff_service(harness)
    shop_id = cast(UUID, seed["shop_id"])
    owner_token = cast(str, seed["owner_token"])
    customer_token = cast(str, seed["customer_token"])

    # Default policy readable publicly
    default_res = harness.client.get(f"/api/v1/shops/{shop_id}/policies/trust")
    assert default_res.status_code == 200
    assert default_res.json()["free_cancel_before_minutes"] == 120
    assert default_res.json()["late_tolerance_minutes"] == 10
    assert default_res.json()["deposit_mode"] == "risk_based"

    # Customer cannot update shop policy
    forbidden_res = harness.client.put(
        f"/api/v1/shops/{shop_id}/policies/trust",
        json={"free_cancel_before_minutes": 180, "late_tolerance_minutes": 15},
        headers=_auth_header(customer_token),
    )
    assert forbidden_res.status_code == 403

    # Owner updates policy
    update_res = harness.client.put(
        f"/api/v1/shops/{shop_id}/policies/trust",
        json={
            "free_cancel_before_minutes": 180,
            "reschedule_before_minutes": 90,
            "late_tolerance_minutes": 15,
            "deposit_mode": "risk_based",
            "deposit_rate": "0.2500",
            "risk_no_show_threshold": 1,
            "loyalty_enabled": True,
            "loyalty_points_per_currency": "0.20",
        },
        headers=_auth_header(owner_token),
    )
    assert update_res.status_code == 200
    assert update_res.json()["free_cancel_before_minutes"] == 180
    assert update_res.json()["late_tolerance_minutes"] == 15
    assert update_res.json()["risk_no_show_threshold"] == 1


def test_no_show_tolerance_dispute_exemption_and_deposit_evaluation() -> None:
    harness = _Phase11Harness()
    seed = _seed_shop_staff_service(harness)
    shop_id = cast(UUID, seed["shop_id"])
    staff_id = cast(UUID, seed["staff_id"])
    service_id = cast(UUID, seed["service_id"])
    owner_id = cast(UUID, seed["owner_id"])
    owner_token = cast(str, seed["owner_token"])
    customer_id = cast(UUID, seed["customer_id"])
    customer_token = cast(str, seed["customer_token"])

    # Set threshold to 1 no-show to trigger deposit requirement
    assert (
        harness.client.put(
            f"/api/v1/shops/{shop_id}/policies/trust",
            json={"risk_no_show_threshold": 1, "late_tolerance_minutes": 10},
            headers=_auth_header(owner_token),
        ).status_code
        == 200
    )

    # Create a booking in the future
    start_at = datetime.now(UTC) + timedelta(days=1)
    start_at = start_at.replace(hour=10, minute=0, second=0, microsecond=0)
    booking_res = harness.client.post(
        "/api/v1/bookings",
        json={
            "shop_id": str(shop_id),
            "staff_profile_id": str(staff_id),
            "service_ids": [str(service_id)],
            "start_at": start_at.isoformat(),
        },
        headers={**_auth_header(customer_token), "Idempotency-Key": "p11-ns-1"},
    )
    assert booking_res.status_code == 201
    booking_id = UUID(booking_res.json()["id"])
    assert booking_res.json()["cancellation_policy_snapshot"]["deposit_required"] is False

    # Cannot mark no_show before start_at + 10 min tolerance
    early_ns = harness.client.post(
        f"/api/v1/bookings/{booking_id}/no-show",
        headers=_auth_header(owner_token),
    )
    assert early_ns.status_code == 409
    assert early_ns.json()["error"]["code"] == "NO_SHOW_TOO_EARLY"

    # Mark no_show after tolerance window using BookingService(now=...)
    with harness.session_factory() as db:
        svc = BookingService(db)
        ns_resp = svc.transition_booking(
            booking_id,
            owner_id,
            "no_show",
            reason="Musteri 15 dk gecmesine ragmen gelmedi",
            now=start_at + timedelta(minutes=15),
        )
        assert ns_resp.status == "no_show"

    # Customer trust summary shows deposit_required and active risk event (no internal weights)
    trust_res = harness.client.get(
        f"/api/v1/shops/{shop_id}/trust/me",
        headers=_auth_header(customer_token),
    )
    assert trust_res.status_code == 200
    trust_body = trust_res.json()
    assert trust_body["deposit_required_for_next_booking"] is True
    assert trust_body["no_show_count"] == 1
    assert len(trust_body["active_risk_events"]) == 1
    assert "severity_points" not in trust_body["active_risk_events"][0]
    assert len(trust_body["behavior_rules"]) >= 3

    # Grant loyal customer exemption -> deposit waived
    ex_res = harness.client.post(
        f"/api/v1/shops/{shop_id}/trust/exemptions",
        json={
            "customer_user_id": str(customer_id),
            "exemption_type": "loyal_customer",
            "reason": "2 yillik duzenli musteri",
        },
        headers=_auth_header(owner_token),
    )
    assert ex_res.status_code == 201
    exemption_id = ex_res.json()["id"]

    eval_exempt = harness.client.get(
        f"/api/v1/shops/{shop_id}/trust/deposit-evaluation?subtotal_amount=200.00",
        headers=_auth_header(customer_token),
    )
    assert eval_exempt.status_code == 200
    assert eval_exempt.json()["deposit_required"] is False
    assert eval_exempt.json()["exemption_active"] is True

    # Revoke exemption -> deposit required again
    rev_res = harness.client.delete(
        f"/api/v1/shops/{shop_id}/trust/exemptions/{exemption_id}",
        headers=_auth_header(owner_token),
    )
    assert rev_res.status_code == 200
    assert rev_res.json()["is_active"] is False

    # Customer disputes the no-show incident
    dispute_res = harness.client.post(
        f"/api/v1/trust/bookings/{booking_id}/no-show-dispute",
        json={
            "reason": "Trafik kazasi nedeniyle geciktim ve berberi aradim.",
            "evidence_note": "Arama kaydi mevcut",
        },
        headers=_auth_header(customer_token),
    )
    assert dispute_res.status_code == 201
    dispute_id = dispute_res.json()["id"]
    assert dispute_res.json()["status"] == "open"

    # Shop upholds dispute -> risk event reversed & deposit requirement cleared
    resolve_res = harness.client.post(
        f"/api/v1/trust/disputes/{dispute_id}/resolve",
        json={"decision": "upheld", "resolution_note": "Musteri bilgilendirmesi dogrulandi."},
        headers=_auth_header(owner_token),
    )
    assert resolve_res.status_code == 200
    assert resolve_res.json()["status"] == "upheld"

    trust_after = harness.client.get(
        f"/api/v1/shops/{shop_id}/trust/me",
        headers=_auth_header(customer_token),
    ).json()
    assert trust_after["deposit_required_for_next_booking"] is False
    assert trust_after["no_show_count"] == 0
    assert len(trust_after["active_risk_events"]) == 0


def test_one_time_reschedule_prevents_double_booking_and_second_reschedule() -> None:
    harness = _Phase11Harness()
    seed = _seed_shop_staff_service(harness)
    shop_id = cast(UUID, seed["shop_id"])
    staff_id = cast(UUID, seed["staff_id"])
    service_id = cast(UUID, seed["service_id"])
    customer_token = cast(str, seed["customer_token"])

    day = (datetime.now(UTC) + timedelta(days=2)).replace(
        hour=10, minute=0, second=0, microsecond=0
    )
    b1 = harness.client.post(
        "/api/v1/bookings",
        json={
            "shop_id": str(shop_id),
            "staff_profile_id": str(staff_id),
            "service_ids": [str(service_id)],
            "start_at": day.isoformat(),
        },
        headers={**_auth_header(customer_token), "Idempotency-Key": "resched-1"},
    ).json()
    # Second booking at 12:00Z occupying that slot
    slot_occupied = day.replace(hour=12)
    b2 = harness.client.post(
        "/api/v1/bookings",
        json={
            "shop_id": str(shop_id),
            "staff_profile_id": str(staff_id),
            "service_ids": [str(service_id)],
            "start_at": slot_occupied.isoformat(),
        },
        headers={**_auth_header(customer_token), "Idempotency-Key": "resched-2"},
    )
    assert b2.status_code == 201

    # Rescheduling b1 into b2's occupied slot must fail with 409 SLOT_CONFLICT
    conflict_res = harness.client.post(
        f"/api/v1/bookings/{b1['id']}/reschedule",
        json={"new_start_at": slot_occupied.isoformat(), "reason": "Acil is"},
        headers=_auth_header(customer_token),
    )
    assert conflict_res.status_code == 409
    assert conflict_res.json()["error"]["code"] == "SLOT_CONFLICT"

    # Rescheduling b1 into free 14:00Z slot succeeds
    free_slot = day.replace(hour=14)
    ok_res = harness.client.post(
        f"/api/v1/bookings/{b1['id']}/reschedule",
        json={"new_start_at": free_slot.isoformat(), "reason": "Acil is"},
        headers=_auth_header(customer_token),
    )
    assert ok_res.status_code == 200
    assert ok_res.json()["reschedule_count"] == 1

    # Second reschedule attempt must fail with 409 RESCHEDULE_LIMIT_REACHED
    second_res = harness.client.post(
        f"/api/v1/bookings/{b1['id']}/reschedule",
        json={"new_start_at": day.replace(hour=16).isoformat()},
        headers=_auth_header(customer_token),
    )
    assert second_res.status_code == 409
    assert second_res.json()["error"]["code"] == "RESCHEDULE_LIMIT_REACHED"


def test_loyalty_earn_atomic_redeem_reversal_and_expiration() -> None:
    harness = _Phase11Harness()
    seed = _seed_shop_staff_service(harness)
    shop_id = cast(UUID, seed["shop_id"])
    staff_id = cast(UUID, seed["staff_id"])
    service_id = cast(UUID, seed["service_id"])
    owner_id = cast(UUID, seed["owner_id"])
    owner_token = cast(str, seed["owner_token"])
    customer_token = cast(str, seed["customer_token"])

    # Create a reward costing 15 points
    reward_res = harness.client.post(
        f"/api/v1/shops/{shop_id}/loyalty/rewards",
        json={
            "name": "25 TL Indirim",
            "reward_type": "discount_amount",
            "points_cost": 15,
            "discount_amount": "25.00",
        },
        headers=_auth_header(owner_token),
    )
    assert reward_res.status_code == 201
    reward_id = reward_res.json()["id"]

    # Complete a 200 TRY booking -> earns 20 points (0.10 * 200)
    b1_start = (datetime.now(UTC) + timedelta(days=1)).replace(
        hour=9, minute=0, second=0, microsecond=0
    )
    b1 = harness.client.post(
        "/api/v1/bookings",
        json={
            "shop_id": str(shop_id),
            "staff_profile_id": str(staff_id),
            "service_ids": [str(service_id)],
            "start_at": b1_start.isoformat(),
        },
        headers={**_auth_header(customer_token), "Idempotency-Key": "loy-1"},
    ).json()
    with harness.session_factory() as db:
        BookingService(db).transition_booking(
            UUID(b1["id"]), owner_id, "completed", now=b1_start + timedelta(minutes=35)
        )

    summary_1 = harness.client.get(
        f"/api/v1/shops/{shop_id}/loyalty/me",
        headers=_auth_header(customer_token),
    ).json()
    assert summary_1["account"]["points_balance"] == 20
    assert len(summary_1["transactions"]) == 1
    assert summary_1["transactions"][0]["tx_type"] == "earn"

    # Create b2 and atomically redeem reward (15 pts)
    b2_start = b1_start + timedelta(days=1)
    b2 = harness.client.post(
        "/api/v1/bookings",
        json={
            "shop_id": str(shop_id),
            "staff_profile_id": str(staff_id),
            "service_ids": [str(service_id)],
            "start_at": b2_start.isoformat(),
        },
        headers={**_auth_header(customer_token), "Idempotency-Key": "loy-2"},
    ).json()
    redeem_1 = harness.client.post(
        "/api/v1/trust/loyalty/redeem",
        json={"reward_id": reward_id, "booking_id": b2["id"]},
        headers=_auth_header(customer_token),
    )
    assert redeem_1.status_code == 201
    assert redeem_1.json()["points_spent"] == 15

    # Double redemption on same booking must fail
    redeem_dup = harness.client.post(
        "/api/v1/trust/loyalty/redeem",
        json={"reward_id": reward_id, "booking_id": b2["id"]},
        headers=_auth_header(customer_token),
    )
    assert redeem_dup.status_code == 409
    assert redeem_dup.json()["error"]["code"] == "REWARD_ALREADY_REDEEMED"

    # Cancel b2 -> redeemed 15 points restored via append-only 'reverse' transaction
    cancel_b2 = harness.client.post(
        f"/api/v1/bookings/{b2['id']}/cancel",
        headers=_auth_header(customer_token),
    )
    assert cancel_b2.status_code == 200

    summary_after_cancel = harness.client.get(
        f"/api/v1/shops/{shop_id}/loyalty/me",
        headers=_auth_header(customer_token),
    ).json()
    assert summary_after_cancel["account"]["points_balance"] == 20
    tx_types = [t["tx_type"] for t in summary_after_cancel["transactions"]]
    assert "reverse" in tx_types

    # Expire points after 400 days -> balance drops to 0 via append-only 'expire' transaction
    with harness.session_factory() as db:
        expired_count = TrustLoyaltyService(db).expire_loyalty_points(
            shop_id=shop_id,
            now=datetime.now(UTC) + timedelta(days=400),
        )
        assert expired_count == 1
        all_txs = db.scalars(select(LoyaltyTransaction)).all()
        assert any(t.tx_type == "expire" and t.points_delta == -20 for t in all_txs)

    summary_final = harness.client.get(
        f"/api/v1/shops/{shop_id}/loyalty/me",
        headers=_auth_header(customer_token),
    ).json()
    assert summary_final["account"]["points_balance"] == 0
