"""Integration and edge-case tests for Phase 05 services, combinations, and scheduling."""

from __future__ import annotations

import secrets
from collections.abc import Generator
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import cast
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
from sqlalchemy import StaticPool, Table, create_engine, event, text
from sqlalchemy.orm import Session, sessionmaker

import app.db.models  # noqa: F401
from app.core.config import AppEnv, Settings, get_settings
from app.db.session import get_db_session
from app.main import create_app
from app.modules.bookings.models import Booking, BookingItem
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
from app.modules.scheduling.service import SchedulingService
from app.modules.services.models import (
    Service,
    ServiceCombination,
    ServiceCombinationItem,
    StaffService,
)
from app.modules.services.schemas import CombinationItemInput
from app.modules.services.service import CatalogService
from app.modules.shops.models import ShopMembership, StaffProfile
from tests.identity_test_helpers import IDENTITY_TEST_TABLES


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


class _Phase05Harness:
    def __init__(self) -> None:
        engine = create_engine(
            "sqlite+pysqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
            future=True,
        )

        @event.listens_for(engine, "connect")
        def _register_sqlite_gis_stubs(dbapi_conn: object, _record: object) -> None:
            dbapi_conn.create_function("ST_GeogFromText", 1, lambda val: val)  # type: ignore[attr-defined]
            dbapi_conn.create_function("AsEWKB", 1, lambda val: val)  # type: ignore[attr-defined]
            dbapi_conn.create_function("AsBinary", 1, lambda val: val)  # type: ignore[attr-defined]

        with engine.begin() as conn:
            conn.execute(text("PRAGMA foreign_keys=ON"))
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
            for model in (
                ShopMembership,
                StaffProfile,
                Service,
                StaffService,
                ServiceCombination,
                ServiceCombinationItem,
                WorkingHour,
                Break,
                TimeOff,
                ScheduleException,
                Booking,
                BookingItem,
            ):
                cast(Table, model.__table__).create(bind=conn, checkfirst=True)

        self.session_factory = sessionmaker(
            bind=engine, autoflush=False, autocommit=False, expire_on_commit=False
        )
        self.sms_sender = InMemorySmsSender()
        settings = Settings(
            app_env=AppEnv.TEST,
            database_url="sqlite+pysqlite:///:memory:",
            jwt_secret_key=secrets.token_urlsafe(32),
        )
        app = create_app()

        def override_db() -> Generator[Session, None, None]:
            with self.session_factory() as db:
                yield db

        app.dependency_overrides[get_db_session] = override_db
        app.dependency_overrides[get_settings] = lambda: settings
        app.dependency_overrides[get_sms_sender] = lambda: self.sms_sender
        app.dependency_overrides[get_oidc_verifier] = lambda: StubOidcTokenVerifier()
        app.dependency_overrides[get_rate_limiter] = lambda: SlidingWindowRateLimiter()
        app.dependency_overrides[get_sms_monitor] = lambda: SmsAbuseMonitor()

        self.client = TestClient(app)


def _seed_shop_and_staff(
    h: _Phase05Harness,
    *,
    timezone_name: str = "Europe/Istanbul",
) -> dict[str, object]:
    owner_id, owner_tok = _register_phone_user(h.client, h.sms_sender, "+905552000001")
    staff_user_id, staff_tok = _register_phone_user(h.client, h.sms_sender, "+905552000002")
    customer_id, customer_tok = _register_phone_user(h.client, h.sms_sender, "+905552000003")
    shop_id = uuid4()
    staff_id = uuid4()

    with h.session_factory() as db:
        db.execute(
            text(
                "INSERT INTO shops (id, owner_user_id, name, slug, timezone) "
                "VALUES (:id, :own, :name, :slug, :tz)"
            ),
            {
                "id": shop_id.hex,
                "own": owner_id.hex,
                "name": "Phase 05 Barber",
                "slug": f"phase05-{shop_id.hex[:8]}",
                "tz": timezone_name,
            },
        )
        staff_membership = ShopMembership(
            shop_id=shop_id, user_id=staff_user_id, role="staff", status="active"
        )
        db.add(ShopMembership(shop_id=shop_id, user_id=owner_id, role="owner", status="active"))
        db.add(staff_membership)
        db.flush()
        db.add(
            StaffProfile(
                id=staff_id,
                shop_id=shop_id,
                membership_id=staff_membership.id,
                user_id=staff_user_id,
                display_name="Ahmet Usta",
            )
        )
        db.commit()

    return {
        "shop_id": shop_id,
        "staff_id": staff_id,
        "owner_id": owner_id,
        "owner_tok": owner_tok,
        "staff_tok": staff_tok,
        "customer_id": customer_id,
        "customer_tok": customer_tok,
    }


def test_service_catalog_rbac_staff_overrides_and_combinations() -> None:
    h = _Phase05Harness()
    ctx = _seed_shop_and_staff(h)
    shop_id = cast(UUID, ctx["shop_id"])
    staff_id = cast(UUID, ctx["staff_id"])
    owner_tok = cast(str, ctx["owner_tok"])
    staff_tok = cast(str, ctx["staff_tok"])

    # Staff cannot create services (RBAC 403)
    forbidden = h.client.post(
        f"/api/v1/shops/{shop_id}/services",
        headers=_auth_header(staff_tok),
        json={
            "name": "Saç Kesimi",
            "category": "hair",
            "duration_minutes": 30,
            "buffer_minutes": 5,
            "price_amount": "250.00",
        },
    )
    assert forbidden.status_code == 403

    # Owner creates hair, beard, and skincare services
    hair = h.client.post(
        f"/api/v1/shops/{shop_id}/services",
        headers=_auth_header(owner_tok),
        json={
            "name": "Saç Kesimi",
            "category": "hair",
            "duration_minutes": 30,
            "buffer_minutes": 5,
            "price_amount": "250.00",
            "description": "Klasik ve modern saç kesimi",
        },
    )
    assert hair.status_code == 201
    hair_id = hair.json()["id"]

    beard = h.client.post(
        f"/api/v1/shops/{shop_id}/services",
        headers=_auth_header(owner_tok),
        json={
            "name": "Sakal Tıraşı",
            "category": "beard",
            "duration_minutes": 20,
            "buffer_minutes": 5,
            "price_amount": "150.00",
        },
    )
    assert beard.status_code == 201
    beard_id = beard.json()["id"]

    mask = h.client.post(
        f"/api/v1/shops/{shop_id}/services",
        headers=_auth_header(owner_tok),
        json={
            "name": "Cilt Maskesi",
            "category": "skincare",
            "duration_minutes": 15,
            "buffer_minutes": 10,
            "price_amount": "180.00",
        },
    )
    assert mask.status_code == 201
    mask_id = mask.json()["id"]

    # Owner updates hair service price and duration
    upd = h.client.patch(
        f"/api/v1/shops/{shop_id}/services/{hair_id}",
        headers=_auth_header(owner_tok),
        json={"price_amount": "300.00", "duration_minutes": 35},
    )
    assert upd.status_code == 200
    assert upd.json()["price_amount"] == "300.00"
    assert upd.json()["duration_minutes"] == 35

    # Assign services to staff with custom duration/price override on hair
    assign_hair = h.client.put(
        f"/api/v1/shops/{shop_id}/staff/{staff_id}/services",
        headers=_auth_header(owner_tok),
        json={
            "service_id": hair_id,
            "custom_duration_minutes": 45,
            "custom_price_amount": "350.00",
        },
    )
    assert assign_hair.status_code == 200
    assert assign_hair.json()["effective_duration_minutes"] == 45
    assert assign_hair.json()["effective_price_amount"] == "350.00"

    # Assign beard (no override -> inherits 20 min / 150.00)
    assert (
        h.client.put(
            f"/api/v1/shops/{shop_id}/staff/{staff_id}/services",
            headers=_auth_header(owner_tok),
            json={"service_id": beard_id},
        ).status_code
        == 200
    )

    # Create combination where beard (20m) and mask (15m) share parallel_group=1
    combo = h.client.post(
        f"/api/v1/shops/{shop_id}/service-combinations",
        headers=_auth_header(owner_tok),
        json={
            "name": "VIP Bakım Paketi",
            "items": [
                {"service_id": hair_id, "sequence_order": 0},
                {"service_id": beard_id, "sequence_order": 1, "parallel_group": 1},
                {"service_id": mask_id, "sequence_order": 2, "parallel_group": 1},
            ],
        },
    )
    assert combo.status_code == 201
    combo_data = combo.json()
    # Shop default: hair(35) + max(beard=20, mask=15) = 55 min
    assert combo_data["total_duration_minutes"] == 55
    assert combo_data["total_buffer_minutes"] == 10
    assert combo_data["total_price_amount"] == "630.00"

    # Quote for staff_id fails when mask is not assigned to staff_id
    unassigned_quote = h.client.post(
        f"/api/v1/shops/{shop_id}/service-combinations/quote",
        json={"staff_profile_id": str(staff_id), "combination_id": combo_data["id"]},
    )
    assert unassigned_quote.status_code == 422
    assert unassigned_quote.json()["error"]["code"] == "STAFF_SERVICE_NOT_ASSIGNED"

    # Assign mask to staff, then quote uses staff's 45m/350.00 override for hair!
    assert (
        h.client.put(
            f"/api/v1/shops/{shop_id}/staff/{staff_id}/services",
            headers=_auth_header(owner_tok),
            json={"service_id": mask_id},
        ).status_code
        == 200
    )
    staff_quote = h.client.post(
        f"/api/v1/shops/{shop_id}/service-combinations/quote",
        json={"staff_profile_id": str(staff_id), "combination_id": combo_data["id"]},
    )
    assert staff_quote.status_code == 200
    q = staff_quote.json()
    # Staff override: hair(45) + max(20, 15) = 65 min, price = 350 + 150 + 180 = 680.00
    assert q["total_service_minutes"] == 65
    assert q["subtotal_amount"] == "680.00"


def test_booking_snapshot_immutable_after_catalog_change_and_impact_confirmation() -> None:
    h = _Phase05Harness()
    ctx = _seed_shop_and_staff(h)
    shop_id = cast(UUID, ctx["shop_id"])
    staff_id = cast(UUID, ctx["staff_id"])
    customer_id = cast(UUID, ctx["customer_id"])
    owner_tok = cast(str, ctx["owner_tok"])

    svc_resp = h.client.post(
        f"/api/v1/shops/{shop_id}/services",
        headers=_auth_header(owner_tok),
        json={
            "name": "Klasik Kesim",
            "category": "hair",
            "duration_minutes": 30,
            "buffer_minutes": 5,
            "price_amount": "200.00",
        },
    )
    assert svc_resp.status_code == 201
    service_id = UUID(svc_resp.json()["id"])

    h.client.put(
        f"/api/v1/shops/{shop_id}/staff/{staff_id}/services",
        headers=_auth_header(owner_tok),
        json={"service_id": str(service_id)},
    )

    future_start = datetime.now(UTC) + timedelta(days=3)
    with h.session_factory() as db:
        snap = CatalogService(db).build_booking_snapshot(
            shop_id=shop_id,
            staff_profile_id=staff_id,
            items=[CombinationItemInput(service_id=service_id, sequence_order=0)],
        )
        booking = Booking(
            shop_id=shop_id,
            customer_user_id=customer_id,
            staff_profile_id=staff_id,
            status="confirmed",
            booking_source="app",
            start_at=future_start,
            end_at=future_start + timedelta(minutes=snap.total_service_minutes),
            blocked_end_at=future_start
            + timedelta(minutes=snap.total_service_minutes + snap.buffer_minutes),
            total_service_minutes=snap.total_service_minutes,
            buffer_minutes=snap.buffer_minutes,
            subtotal_amount=snap.subtotal_amount,
            currency=snap.currency,
            shop_timezone=snap.shop_timezone,
        )
        db.add(booking)
        db.flush()
        for item in snap.items:
            db.add(
                BookingItem(
                    shop_id=shop_id,
                    booking_id=booking.id,
                    service_id=item.service_id,
                    service_name_snapshot=item.service_name_snapshot,
                    duration_minutes_snapshot=item.duration_minutes_snapshot,
                    unit_price_snapshot=item.unit_price_snapshot,
                    currency=item.currency,
                    sort_order=item.sort_order,
                )
            )
        db.commit()
        booking_id = booking.id

    # Updating service without acknowledgement returns 409 and does NOT cancel booking
    blocked = h.client.patch(
        f"/api/v1/shops/{shop_id}/services/{service_id}",
        headers=_auth_header(owner_tok),
        json={"name": "Yeni Kesim", "price_amount": "400.00", "duration_minutes": 45},
    )
    assert blocked.status_code == 409
    assert blocked.json()["error"]["code"] == "AFFECTED_BOOKINGS_CONFIRMATION_REQUIRED"

    # Confirm with acknowledge_affected_bookings=True -> succeeds, keeps booking confirmed
    allowed = h.client.patch(
        f"/api/v1/shops/{shop_id}/services/{service_id}",
        headers=_auth_header(owner_tok),
        json={
            "name": "Yeni Kesim",
            "price_amount": "400.00",
            "duration_minutes": 45,
            "acknowledge_affected_bookings": True,
        },
    )
    assert allowed.status_code == 200
    assert len(allowed.json()["affected_bookings"]) == 1
    assert allowed.json()["affected_bookings"][0]["booking_id"] == str(booking_id)

    with h.session_factory() as db:
        persisted = db.get(Booking, booking_id)
        assert persisted is not None
        assert persisted.status == "confirmed"
        assert persisted.total_service_minutes == 30
        assert persisted.subtotal_amount == Decimal("200.00")
        persisted_item = db.query(BookingItem).filter(BookingItem.booking_id == booking_id).one()
        assert persisted_item.service_name_snapshot == "Klasik Kesim"
        assert persisted_item.duration_minutes_snapshot == 30
        assert persisted_item.unit_price_snapshot == Decimal("200.00")


def test_schedule_precedence_breaks_time_off_and_impact_protection() -> None:
    h = _Phase05Harness()
    ctx = _seed_shop_and_staff(h, timezone_name="Europe/Istanbul")
    shop_id = cast(UUID, ctx["shop_id"])
    staff_id = cast(UUID, ctx["staff_id"])
    customer_id = cast(UUID, ctx["customer_id"])
    owner_tok = cast(str, ctx["owner_tok"])

    # Pick a future Monday (weekday 0)
    monday = date(2027, 1, 18)
    assert monday.weekday() == 0

    # 1. Shop default hours on Monday: 09:00 - 18:00
    assert (
        h.client.put(
            f"/api/v1/shops/{shop_id}/working-hours",
            headers=_auth_header(owner_tok),
            json={
                "hours": [
                    {
                        "day_of_week": 0,
                        "start_time": "09:00:00",
                        "end_time": "18:00:00",
                        "is_closed": False,
                    }
                ]
            },
        ).status_code
        == 200
    )

    avail_shop = h.client.get(
        f"/api/v1/shops/{shop_id}/staff/{staff_id}/availability",
        params={"date": monday.isoformat()},
    )
    assert avail_shop.status_code == 200
    assert avail_shop.json()["source"] == "shop_working_hour"
    assert len(avail_shop.json()["windows"]) == 1

    # 2. Staff-specific hours override shop default: 10:00 - 19:00
    assert (
        h.client.put(
            f"/api/v1/shops/{shop_id}/working-hours",
            headers=_auth_header(owner_tok),
            json={
                "staff_profile_id": str(staff_id),
                "hours": [
                    {
                        "day_of_week": 0,
                        "start_time": "10:00:00",
                        "end_time": "19:00:00",
                        "is_closed": False,
                    }
                ],
            },
        ).status_code
        == 200
    )

    # 3. Add lunch break 12:30 - 13:30 -> splits 10:00-19:00 into two windows
    assert (
        h.client.post(
            f"/api/v1/shops/{shop_id}/breaks",
            headers=_auth_header(owner_tok),
            json={
                "staff_profile_id": str(staff_id),
                "day_of_week": 0,
                "start_time": "12:30:00",
                "end_time": "13:30:00",
                "label": "Öğle Molası",
            },
        ).status_code
        == 201
    )

    # 4. Pending time-off does NOT block; approved time-off DOES block
    assert (
        h.client.post(
            f"/api/v1/shops/{shop_id}/time-off",
            headers=_auth_header(owner_tok),
            json={
                "staff_profile_id": str(staff_id),
                "start_at": "2027-01-18T14:00:00+03:00",
                "end_at": "2027-01-18T15:00:00+03:00",
                "status": "pending",
                "reason": "Doktor randevusu",
            },
        ).status_code
        == 201
    )

    avail_with_break = h.client.get(
        f"/api/v1/shops/{shop_id}/staff/{staff_id}/availability",
        params={"date": monday.isoformat()},
    )
    assert avail_with_break.status_code == 200
    data = avail_with_break.json()
    assert data["source"] == "staff_working_hour"
    assert len(data["windows"]) == 2
    assert data["windows"][0]["local_start"].startswith("2027-01-18T10:00:00+03:00")
    assert data["windows"][0]["local_end"].startswith("2027-01-18T12:30:00+03:00")
    assert data["windows"][1]["local_start"].startswith("2027-01-18T13:30:00+03:00")
    assert data["windows"][1]["local_end"].startswith("2027-01-18T19:00:00+03:00")

    # 5. Approved time-off from 17:00 to 19:00 trims the end of the second window
    assert (
        h.client.post(
            f"/api/v1/shops/{shop_id}/time-off",
            headers=_auth_header(owner_tok),
            json={
                "staff_profile_id": str(staff_id),
                "start_at": "2027-01-18T17:00:00+03:00",
                "end_at": "2027-01-18T19:00:00+03:00",
                "status": "approved",
            },
        ).status_code
        == 201
    )
    avail_after_to = h.client.get(
        f"/api/v1/shops/{shop_id}/staff/{staff_id}/availability",
        params={"date": monday.isoformat()},
    )
    assert avail_after_to.json()["windows"][1]["local_end"].startswith("2027-01-18T17:00:00+03:00")

    # 6. Shop-wide public holiday closes the shop even with staff hours
    assert (
        h.client.post(
            f"/api/v1/shops/{shop_id}/schedule-exceptions",
            headers=_auth_header(owner_tok),
            json={
                "exception_date": monday.isoformat(),
                "exception_type": "public_holiday",
                "is_closed": True,
                "reason": "Resmi Tatil",
            },
        ).status_code
        == 201
    )
    avail_holiday = h.client.get(
        f"/api/v1/shops/{shop_id}/staff/{staff_id}/availability",
        params={"date": monday.isoformat()},
    )
    assert avail_holiday.json()["is_closed"] is True
    assert avail_holiday.json()["source"] == "shop_exception_closed"
    assert avail_holiday.json()["windows"] == []

    # 7. Non-silent booking protection when narrowing working hours on a future Tuesday
    tuesday_start_utc = datetime(2027, 1, 19, 15, 0, tzinfo=UTC)  # 18:00 Istanbul
    with h.session_factory() as db:
        b = Booking(
            shop_id=shop_id,
            customer_user_id=customer_id,
            staff_profile_id=staff_id,
            status="confirmed",
            booking_source="app",
            start_at=tuesday_start_utc,
            end_at=tuesday_start_utc + timedelta(minutes=30),
            blocked_end_at=tuesday_start_utc + timedelta(minutes=35),
            total_service_minutes=30,
            buffer_minutes=5,
            subtotal_amount=Decimal("200.00"),
            currency="TRY",
            shop_timezone="Europe/Istanbul",
        )
        db.add(b)
        db.commit()
        b_id = b.id

    conflict_wh = h.client.put(
        f"/api/v1/shops/{shop_id}/working-hours",
        headers=_auth_header(owner_tok),
        json={
            "staff_profile_id": str(staff_id),
            "hours": [
                {
                    "day_of_week": 1,
                    "start_time": "09:00:00",
                    "end_time": "17:00:00",
                    "is_closed": False,
                }
            ],
        },
    )
    assert conflict_wh.status_code == 409
    assert conflict_wh.json()["error"]["code"] == "AFFECTED_BOOKINGS_CONFIRMATION_REQUIRED"

    with h.session_factory() as db:
        still_confirmed = db.get(Booking, b_id)
        assert still_confirmed is not None
        assert still_confirmed.status == "confirmed"


def test_past_date_midnight_boundary_and_dst_transitions() -> None:
    h = _Phase05Harness()
    ctx = _seed_shop_and_staff(h, timezone_name="Europe/Berlin")
    shop_id = cast(UUID, ctx["shop_id"])
    staff_id = cast(UUID, ctx["staff_id"])
    owner_tok = cast(str, ctx["owner_tok"])

    # Configure Sunday (6) 01:00 - 04:00 and Friday (4) 00:30 - 03:00
    assert (
        h.client.put(
            f"/api/v1/shops/{shop_id}/working-hours",
            headers=_auth_header(owner_tok),
            json={
                "hours": [
                    {
                        "day_of_week": 6,
                        "start_time": "01:00:00",
                        "end_time": "04:00:00",
                        "is_closed": False,
                    },
                    {
                        "day_of_week": 4,
                        "start_time": "00:30:00",
                        "end_time": "03:00:00",
                        "is_closed": False,
                    },
                ]
            },
        ).status_code
        == 200
    )

    with h.session_factory() as db:
        sched = SchedulingService(db)

        # Past date returns closed/empty
        past = sched.get_staff_day_availability(
            shop_id,
            staff_id,
            date(2026, 12, 1),
            now=datetime(2026, 12, 16, 10, 0, tzinfo=UTC),
        )
        assert past.is_closed is True
        assert past.source == "past_date"
        assert past.windows == []

        # Midnight boundary: 2027-01-15 (Friday) 00:30+01:00 == 2027-01-14T23:30:00Z
        midnight_avail = sched.get_staff_day_availability(
            shop_id,
            staff_id,
            date(2027, 1, 15),
            now=datetime(2027, 1, 14, 12, 0, tzinfo=UTC),
        )
        assert len(midnight_avail.windows) == 1
        assert midnight_avail.windows[0].start_at_utc == datetime(2027, 1, 14, 23, 30, tzinfo=UTC)
        assert midnight_avail.windows[0].end_at_utc == datetime(2027, 1, 15, 2, 0, tzinfo=UTC)

        # DST spring-forward in Europe/Berlin: 2027-03-28 (Sunday), clocks jump 02:00 -> 03:00
        # 01:00+01:00 (00:00Z) to 04:00+02:00 (02:00Z) => 2 elapsed hours
        spring_avail = sched.get_staff_day_availability(
            shop_id,
            staff_id,
            date(2027, 3, 28),
            now=datetime(2027, 3, 27, 12, 0, tzinfo=UTC),
        )
        assert len(spring_avail.windows) == 1
        spring_dur = spring_avail.windows[0].end_at_utc - spring_avail.windows[0].start_at_utc
        assert spring_dur == timedelta(hours=2)

        # DST fall-back in Europe/Berlin: 2027-10-31 (Sunday), clocks repeat 02:00 -> 03:00
        # 01:00+02:00 (23:00Z prev day) to 04:00+01:00 (03:00Z) => 4 elapsed hours
        fall_avail = sched.get_staff_day_availability(
            shop_id,
            staff_id,
            date(2027, 10, 31),
            now=datetime(2027, 10, 30, 12, 0, tzinfo=UTC),
        )
        assert len(fall_avail.windows) == 1
        fall_dur = fall_avail.windows[0].end_at_utc - fall_avail.windows[0].start_at_utc
        assert fall_dur == timedelta(hours=4)
