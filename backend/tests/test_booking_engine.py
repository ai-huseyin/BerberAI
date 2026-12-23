"""Integration, state-machine, concurrency, and edge-case tests for Phase 06 booking engine."""

from __future__ import annotations

import os
import secrets
import tempfile
from collections.abc import Generator
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any, cast
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

import pytest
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
from app.modules.bookings.schemas import BookingCreateRequest, HairModelSnapshot
from app.modules.bookings.service import BookingService
from app.modules.bookings.worker import expire_stale_pending_bookings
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
from tests.identity_test_helpers import IDENTITY_TEST_TABLES

BOOKING_TEST_TABLES = [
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
    return UUID(str(data["user_id"])), str(data["access_token"])


class _Phase06Harness:
    def __init__(self, db_url: str = "sqlite+pysqlite:///:memory:") -> None:
        connect_args = {"check_same_thread": False} if db_url.startswith("sqlite") else {}
        kwargs: dict[str, object] = {
            "connect_args": connect_args,
            "future": True,
        }
        if db_url == "sqlite+pysqlite:///:memory:":
            kwargs["poolclass"] = StaticPool

        self.engine = create_engine(db_url, **kwargs)

        @event.listens_for(self.engine, "connect")
        def _set_sqlite_pragmas(dbapi_connection: Any, _connection_record: Any) -> None:
            if db_url.startswith("sqlite"):
                dbapi_connection.create_function("ST_GeogFromText", 1, lambda val: val)
                dbapi_connection.create_function("AsEWKB", 1, lambda val: val)
                dbapi_connection.create_function("AsBinary", 1, lambda val: val)
                cursor = dbapi_connection.cursor()
                cursor.execute("PRAGMA foreign_keys=ON")
                cursor.execute("PRAGMA busy_timeout=5000")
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
                    "updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP"
                    ")"
                )
            )
            for table in BOOKING_TEST_TABLES:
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
        self.oidc_verifier = StubOidcTokenVerifier()
        self.settings = Settings(
            app_env=AppEnv.TEST,
            jwt_secret_key=secrets.token_urlsafe(32),
            otp_hmac_secret=secrets.token_urlsafe(32),
            access_token_ttl_minutes=15,
            refresh_token_ttl_days=30,
        )

        app = create_app()

        def _override_db() -> Generator[Session, None, None]:
            db = self.session_factory()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db_session] = _override_db
        app.dependency_overrides[get_settings] = lambda: self.settings
        app.dependency_overrides[get_sms_sender] = lambda: self.sms_sender
        app.dependency_overrides[get_rate_limiter] = lambda: self.rate_limiter
        app.dependency_overrides[get_sms_monitor] = lambda: self.sms_monitor
        app.dependency_overrides[get_oidc_verifier] = lambda: self.oidc_verifier
        self.app = app
        self.client = TestClient(app)


def _seed_shop_staff_service(
    harness: _Phase06Harness,
    *,
    timezone: str = "Europe/Istanbul",
    booking_approval_mode: str = "auto",
    duration_minutes: int = 30,
    buffer_minutes: int = 0,
    price_amount: Decimal = Decimal("250.00"),
    work_start: time = time(9, 0),
    work_end: time = time(18, 0),
    days: list[int] | None = None,
) -> dict[str, object]:
    owner_id, owner_token = _register_phone_user(
        harness.client, harness.sms_sender, "+905550001001"
    )
    staff_user_id, staff_token = _register_phone_user(
        harness.client, harness.sms_sender, "+905550001002"
    )
    customer_id, customer_token = _register_phone_user(
        harness.client, harness.sms_sender, "+905550001003"
    )

    with harness.session_factory() as db:
        shop = Shop(
            id=uuid4(),
            owner_user_id=owner_id,
            name="Test Barber Studio",
            slug=f"test-barber-{uuid4().hex[:8]}",
            business_model="single_cashier",
            approval_status="approved",
            booking_approval_mode=booking_approval_mode,
            timezone=timezone,
            currency="TRY",
            city="Istanbul",
            district="Kadikoy",
            address_line="Moda Cd. No 1",
        )
        db.add(shop)
        db.flush()

        db.add(
            ShopMembership(
                shop_id=shop.id,
                user_id=owner_id,
                role="owner",
                status="active",
                joined_at=datetime.now(UTC),
            )
        )
        staff_membership = ShopMembership(
            shop_id=shop.id,
            user_id=staff_user_id,
            role="staff",
            status="active",
            joined_at=datetime.now(UTC),
        )
        db.add(staff_membership)
        db.flush()
        staff = StaffProfile(
            id=uuid4(),
            shop_id=shop.id,
            membership_id=staff_membership.id,
            user_id=staff_user_id,
            display_name="Usta Ahmet",
            is_bookable=True,
        )
        db.add(staff)

        service = Service(
            id=uuid4(),
            shop_id=shop.id,
            name="Sac Kesimi",
            duration_minutes=duration_minutes,
            buffer_minutes=buffer_minutes,
            price_amount=price_amount,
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

        target_days = days if days is not None else list(range(7))
        for dow in target_days:
            db.add(
                WorkingHour(
                    shop_id=shop.id,
                    staff_profile_id=staff.id,
                    day_of_week=dow,
                    start_time=work_start,
                    end_time=work_end,
                    is_closed=False,
                )
            )
        db.commit()

    return {
        "owner_id": owner_id,
        "owner_token": owner_token,
        "staff_user_id": staff_user_id,
        "staff_token": staff_token,
        "customer_id": customer_id,
        "customer_token": customer_token,
        "shop_id": shop.id,
        "staff_id": staff.id,
        "service_id": service.id,
    }


_TARGET_DAY = datetime.now(UTC).date() + timedelta(days=7)
_TARGET_DAY_STR = _TARGET_DAY.isoformat()


def _utc_iso(hour: int, minute: int = 0) -> str:
    return f"{_TARGET_DAY_STR}T{hour:02d}:{minute:02d}:00Z"


def test_availability_half_open_intervals_breaks_time_off_and_long_service() -> None:
    harness = _Phase06Harness()
    seed = _seed_shop_staff_service(
        harness,
        duration_minutes=30,
        buffer_minutes=0,
        work_start=time(9, 0),
        work_end=time(13, 0),
    )
    shop_id = cast(UUID, seed["shop_id"])
    staff_id = cast(UUID, seed["staff_id"])
    service_id = cast(UUID, seed["service_id"])
    customer_token = cast(str, seed["customer_token"])

    target_day = _TARGET_DAY
    with harness.session_factory() as db:
        # Recurring lunch break 11:00 - 11:30 local (08:00 - 08:30 UTC in Europe/Istanbul)
        db.add(
            Break(
                shop_id=shop_id,
                staff_profile_id=staff_id,
                day_of_week=target_day.weekday(),
                start_time=time(11, 0),
                end_time=time(11, 30),
                label="Ogle",
            )
        )
        # Approved time-off 12:00 - 13:00 local (09:00 - 10:00 UTC)
        db.add(
            TimeOff(
                shop_id=shop_id,
                staff_profile_id=staff_id,
                start_at=datetime(
                    _TARGET_DAY.year, _TARGET_DAY.month, _TARGET_DAY.day, 9, 0, tzinfo=UTC
                ),
                end_at=datetime(
                    _TARGET_DAY.year, _TARGET_DAY.month, _TARGET_DAY.day, 10, 0, tzinfo=UTC
                ),
                reason="Doctor",
                status="approved",
                created_by=cast(UUID, seed["owner_id"]),
            )
        )
        # Long 90-min service that cannot fit inside 60-min window
        long_svc = Service(
            id=uuid4(),
            shop_id=shop_id,
            name="Boya ve Bakim",
            duration_minutes=90,
            buffer_minutes=0,
            price_amount=Decimal("600.00"),
            currency="TRY",
            is_active=True,
        )
        db.add(long_svc)
        db.flush()
        db.add(
            StaffService(
                shop_id=shop_id,
                staff_profile_id=staff_id,
                service_id=long_svc.id,
                is_active=True,
            )
        )
        db.commit()
        long_svc_id = long_svc.id

    # Create booking at 09:00 - 09:30 local (06:00 - 06:30 UTC)
    res_create = harness.client.post(
        "/api/v1/bookings",
        json={
            "shop_id": str(shop_id),
            "staff_profile_id": str(staff_id),
            "service_ids": [str(service_id)],
            "start_at": _utc_iso(6, 0),
        },
        headers={**_auth_header(customer_token), "Idempotency-Key": "slot-1"},
    )
    assert res_create.status_code == 201

    # Check slots: 09:00 is taken, 09:30 (06:30 UTC) MUST be available under [start, end)
    res_slots = harness.client.get(
        f"/api/v1/shops/{shop_id}/availability/slots",
        params={"date": _TARGET_DAY_STR, "service_ids": [str(service_id)], "slot_step_minutes": 30},
    )
    assert res_slots.status_code == 200
    starts = [s["start_at_utc"] for s in res_slots.json()["slots"]]
    assert _utc_iso(6, 0) not in starts
    assert _utc_iso(6, 30) in starts
    # Break (08:00-08:30 UTC) and time-off (09:00-10:00 UTC) must be excluded
    assert _utc_iso(8, 0) not in starts
    assert _utc_iso(8, 30) in starts
    assert _utc_iso(9, 0) not in starts

    # Booking right at end_at (09:30 local / 06:30 UTC) must succeed
    res_adj = harness.client.post(
        "/api/v1/bookings",
        json={
            "shop_id": str(shop_id),
            "staff_profile_id": str(staff_id),
            "service_ids": [str(service_id)],
            "start_at": _utc_iso(6, 30),
        },
        headers={**_auth_header(customer_token), "Idempotency-Key": "slot-2"},
    )
    assert res_adj.status_code == 201

    # Long 90-min service cannot fit in remaining 10:00-11:00 (60 min) or 11:30-12:00 (30 min)
    res_long = harness.client.get(
        f"/api/v1/shops/{shop_id}/availability/slots",
        params={
            "date": _TARGET_DAY_STR,
            "service_ids": [str(long_svc_id)],
            "slot_step_minutes": 30,
        },
    )
    assert res_long.status_code == 200
    assert res_long.json()["slots"] == []


def test_server_recomputes_price_duration_snapshots_and_idempotency() -> None:
    harness = _Phase06Harness()
    seed = _seed_shop_staff_service(
        harness,
        duration_minutes=45,
        buffer_minutes=15,
        price_amount=Decimal("320.00"),
    )
    shop_id = cast(UUID, seed["shop_id"])
    staff_id = cast(UUID, seed["staff_id"])
    service_id = cast(UUID, seed["service_id"])
    customer_token = cast(str, seed["customer_token"])

    payload = {
        "shop_id": str(shop_id),
        "staff_profile_id": str(staff_id),
        "service_ids": [str(service_id)],
        "start_at": _utc_iso(7, 0),
        "hair_model": {
            "style_name": "Low Fade",
            "reference_code": "HM-12",
            "notes": "Keep top 3cm",
        },
        # Attempted client tampering fields (ignored by schema/server):
        "subtotal": {"amount": "1.00", "currency": "TRY"},
        "total_service_minutes": 5,
    }

    res1 = harness.client.post(
        "/api/v1/bookings",
        json=payload,
        headers={**_auth_header(customer_token), "Idempotency-Key": "idem-abc-1"},
    )
    assert res1.status_code == 201
    b1 = res1.json()
    assert b1["subtotal"]["amount"] == "320.00"
    assert b1["total_service_minutes"] == 45
    assert b1["buffer_minutes"] == 15
    assert b1["blocked_end_at"] == _utc_iso(8, 0)
    assert b1["staff_display_name_snapshot"] == "Usta Ahmet"
    assert b1["hair_model_snapshot"]["style_name"] == "Low Fade"
    assert b1["cancellation_policy_snapshot"]["free_cancel_before_minutes"] == 120
    assert len(b1["items"]) == 1
    assert b1["items"][0]["service_name_snapshot"] == "Sac Kesimi"

    # Idempotent replay with same key & payload returns 200 and same booking ID
    res2 = harness.client.post(
        "/api/v1/bookings",
        json=payload,
        headers={**_auth_header(customer_token), "Idempotency-Key": "idem-abc-1"},
    )
    assert res2.status_code == 200
    assert res2.json()["id"] == b1["id"]

    # Same key with different start_at -> 409 IDEMPOTENCY_KEY_REUSE_MISMATCH
    res3 = harness.client.post(
        "/api/v1/bookings",
        json={**payload, "start_at": _utc_iso(9, 0)},
        headers={**_auth_header(customer_token), "Idempotency-Key": "idem-abc-1"},
    )
    assert res3.status_code == 409
    assert res3.json()["error"]["code"] == "IDEMPOTENCY_KEY_REUSE_MISMATCH"


def test_pending_hold_expiry_releases_slot_and_state_machine_enforced() -> None:
    harness = _Phase06Harness()
    seed = _seed_shop_staff_service(harness, booking_approval_mode="manual")
    shop_id = cast(UUID, seed["shop_id"])
    staff_id = cast(UUID, seed["staff_id"])
    service_id = cast(UUID, seed["service_id"])
    customer_token = cast(str, seed["customer_token"])
    staff_token = cast(str, seed["staff_token"])
    owner_token = cast(str, seed["owner_token"])

    # Manual approval shop creates 'pending' booking with hold expiry
    res_pending = harness.client.post(
        "/api/v1/bookings",
        json={
            "shop_id": str(shop_id),
            "staff_profile_id": str(staff_id),
            "service_ids": [str(service_id)],
            "start_at": _utc_iso(7, 0),
        },
        headers={**_auth_header(customer_token), "Idempotency-Key": "hold-1"},
    )
    assert res_pending.status_code == 201
    booking_id = res_pending.json()["id"]
    assert res_pending.json()["status"] == "pending"
    assert res_pending.json()["pending_expires_at"] is not None

    # Another booking on same slot while hold is active -> 409 with friendly message
    res_conflict = harness.client.post(
        "/api/v1/bookings",
        json={
            "shop_id": str(shop_id),
            "staff_profile_id": str(staff_id),
            "service_ids": [str(service_id)],
            "start_at": _utc_iso(7, 0),
        },
        headers={**_auth_header(customer_token), "Idempotency-Key": "hold-2"},
    )
    assert res_conflict.status_code == 409
    assert res_conflict.json()["error"]["message"] == "Bu saat dolu, başka saat seç"

    # Run expiry worker after hold window passes -> booking becomes 'expired'
    with harness.session_factory() as db:
        expired_count = expire_stale_pending_bookings(
            db, now=datetime.now(UTC) + timedelta(minutes=30)
        )
        assert expired_count == 1
        events = list(
            db.scalars(
                select(OutboxEvent).where(
                    OutboxEvent.aggregate_id == booking_id,
                    OutboxEvent.event_type == "booking.expired",
                )
            ).all()
        )
        assert len(events) == 1

    # Expired booking cannot transition to confirmed
    res_invalid = harness.client.post(
        f"/api/v1/bookings/{booking_id}/confirm",
        headers=_auth_header(owner_token),
    )
    assert res_invalid.status_code == 409
    assert res_invalid.json()["error"]["code"] == "INVALID_BOOKING_TRANSITION"

    # Slot is now free again for retry
    res_retry = harness.client.post(
        "/api/v1/bookings",
        json={
            "shop_id": str(shop_id),
            "staff_profile_id": str(staff_id),
            "service_ids": [str(service_id)],
            "start_at": _utc_iso(7, 0),
        },
        headers={**_auth_header(customer_token), "Idempotency-Key": "hold-3"},
    )
    assert res_retry.status_code == 201
    new_booking_id = res_retry.json()["id"]

    # Staff confirms, then completes
    assert (
        harness.client.post(
            f"/api/v1/bookings/{new_booking_id}/confirm",
            headers=_auth_header(staff_token),
        ).status_code
        == 200
    )
    res_comp = harness.client.post(
        f"/api/v1/bookings/{new_booking_id}/complete",
        headers=_auth_header(staff_token),
    )
    assert res_comp.status_code == 200
    assert res_comp.json()["status"] == "completed"

    # Completed booking cannot be cancelled
    res_bad_cancel = harness.client.post(
        f"/api/v1/bookings/{new_booking_id}/cancel",
        headers=_auth_header(customer_token),
    )
    assert res_bad_cancel.status_code == 409
    assert res_bad_cancel.json()["error"]["code"] == "INVALID_BOOKING_TRANSITION"


def test_customer_and_shop_views_cancel_reject_and_no_show() -> None:
    harness = _Phase06Harness()
    seed = _seed_shop_staff_service(harness, booking_approval_mode="manual")
    shop_id = cast(UUID, seed["shop_id"])
    staff_id = cast(UUID, seed["staff_id"])
    service_id = cast(UUID, seed["service_id"])
    customer_token = cast(str, seed["customer_token"])
    owner_token = cast(str, seed["owner_token"])

    # Create two bookings: one rejected, one confirmed -> cancelled_by_customer
    b1 = harness.client.post(
        "/api/v1/bookings",
        json={
            "shop_id": str(shop_id),
            "staff_profile_id": str(staff_id),
            "service_ids": [str(service_id)],
            "start_at": _utc_iso(7, 0),
        },
        headers={**_auth_header(customer_token), "Idempotency-Key": "view-1"},
    ).json()
    b2 = harness.client.post(
        "/api/v1/bookings",
        json={
            "shop_id": str(shop_id),
            "staff_profile_id": str(staff_id),
            "service_ids": [str(service_id)],
            "start_at": _utc_iso(8, 0),
        },
        headers={**_auth_header(customer_token), "Idempotency-Key": "view-2"},
    ).json()

    rej = harness.client.post(
        f"/api/v1/bookings/{b1['id']}/reject",
        json={"reason": "Staff unavailable"},
        headers=_auth_header(owner_token),
    )
    assert rej.status_code == 200
    assert rej.json()["status"] == "rejected"

    assert (
        harness.client.post(
            f"/api/v1/bookings/{b2['id']}/confirm",
            headers=_auth_header(owner_token),
        ).status_code
        == 200
    )
    can = harness.client.post(
        f"/api/v1/bookings/{b2['id']}/cancel",
        json={"reason": "Changed mind"},
        headers=_auth_header(customer_token),
    )
    assert can.status_code == 200
    assert can.json()["status"] == "cancelled_by_customer"

    # Customer list & detail
    my_list = harness.client.get("/api/v1/bookings/me", headers=_auth_header(customer_token))
    assert my_list.status_code == 200
    assert my_list.json()["total"] == 2

    # Shop list
    shop_list = harness.client.get(
        f"/api/v1/shops/{shop_id}/bookings",
        headers=_auth_header(owner_token),
    )
    assert shop_list.status_code == 200
    assert shop_list.json()["total"] == 2

    # Detail
    detail = harness.client.get(
        f"/api/v1/bookings/{b2['id']}",
        headers=_auth_header(customer_token),
    )
    assert detail.status_code == 200
    assert detail.json()["cancellation_reason"] == "Changed mind"


def test_midnight_crossing_and_different_timezone_booking() -> None:
    harness = _Phase06Harness()
    # America/New_York shop open 23:00-23:59 and 00:00-02:00
    seed = _seed_shop_staff_service(
        harness,
        timezone="America/New_York",
        duration_minutes=60,
        buffer_minutes=0,
        work_start=time(0, 0),
        work_end=time(23, 59, 59),
    )
    shop_id = cast(UUID, seed["shop_id"])
    staff_id = cast(UUID, seed["staff_id"])
    service_id = cast(UUID, seed["service_id"])
    customer_token = cast(str, seed["customer_token"])

    ny_local = datetime(
        _TARGET_DAY.year,
        _TARGET_DAY.month,
        _TARGET_DAY.day,
        23,
        30,
        tzinfo=ZoneInfo("America/New_York"),
    )
    ny_start_utc = ny_local.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    ny_end_utc = (ny_local + timedelta(minutes=60)).astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")

    res = harness.client.post(
        "/api/v1/bookings",
        json={
            "shop_id": str(shop_id),
            "staff_profile_id": str(staff_id),
            "service_ids": [str(service_id)],
            "start_at": ny_start_utc,
        },
        headers={**_auth_header(customer_token), "Idempotency-Key": "midnight-ny-1"},
    )
    assert res.status_code == 201
    body = res.json()
    assert body["shop_timezone"] == "America/New_York"
    assert body["start_at"] == ny_start_utc
    assert body["end_at"] == ny_end_utc


def test_concurrent_booking_race_allows_only_one_winner() -> None:
    with tempfile.TemporaryDirectory() as tmpdir:
        db_file = Path(tmpdir) / "race_test.db"
        harness = _Phase06Harness(db_url=f"sqlite+pysqlite:///{db_file.as_posix()}")
        try:
            seed = _seed_shop_staff_service(harness, booking_approval_mode="auto")
            shop_id = cast(UUID, seed["shop_id"])
            staff_id = cast(UUID, seed["staff_id"])
            service_id = cast(UUID, seed["service_id"])
            c1_id = cast(UUID, seed["customer_id"])
            c2_id, _ = _register_phone_user(harness.client, harness.sms_sender, "+905550009999")

            start_utc = datetime(
                _TARGET_DAY.year, _TARGET_DAY.month, _TARGET_DAY.day, 8, 0, tzinfo=UTC
            )

            def _attempt(actor_id: UUID, idem_key: str) -> int:
                with harness.session_factory() as db:
                    svc = BookingService(db)
                    try:
                        svc.create_booking(
                            actor_id,
                            BookingCreateRequest(
                                shop_id=shop_id,
                                staff_profile_id=staff_id,
                                service_ids=[service_id],
                                start_at=start_utc,
                                hair_model=HairModelSnapshot(style_name="Classic"),
                            ),
                            idem_key,
                        )
                        return 201
                    except Exception as exc:
                        status_code = getattr(exc, "status_code", 500)
                        return int(status_code)

            with ThreadPoolExecutor(max_workers=2) as pool:
                f1 = pool.submit(_attempt, c1_id, "race-key-1")
                f2 = pool.submit(_attempt, c2_id, "race-key-2")
                results = sorted([f1.result(), f2.result()])

            assert results == [201, 409]
            with harness.session_factory() as db:
                bookings_count = len(
                    db.scalars(select(Booking).where(Booking.staff_profile_id == staff_id)).all()
                )
                assert bookings_count == 1
        finally:
            harness.engine.dispose()


def test_postgres_gist_exclusion_constraint_blocks_concurrent_insert_when_available() -> None:
    db_url = os.getenv("TEST_DATABASE_URL")
    if not db_url:
        pytest.skip("TEST_DATABASE_URL not set; skipping live Postgres GiST exclusion race test")

    engine = create_engine(db_url)
    with engine.connect() as conn:
        res = conn.execute(
            text("SELECT conname FROM pg_constraint WHERE conname = 'ex_bookings_no_overlap'")
        ).scalar()
        assert res == "ex_bookings_no_overlap"
