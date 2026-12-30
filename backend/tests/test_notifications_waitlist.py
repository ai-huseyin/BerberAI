"""Integration and unit tests for Phase 09 notifications, outbox worker, reminders, and waitlist."""

from __future__ import annotations

from collections.abc import Generator
from datetime import UTC, datetime, time, timedelta
from decimal import Decimal
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import StaticPool, create_engine, event, select, text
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
from app.modules.bookings.schemas import BookingCreateRequest
from app.modules.bookings.service import BookingService
from app.modules.identity.dependencies import (
    get_oidc_verifier,
    get_rate_limiter,
    get_sms_monitor,
    get_sms_sender,
)
from app.modules.identity.models import PlatformRole
from app.modules.identity.oidc import StubOidcTokenVerifier
from app.modules.identity.rate_limit import SlidingWindowRateLimiter, SmsAbuseMonitor
from app.modules.identity.sms import InMemorySmsSender
from app.modules.notifications.models import (
    DevicePushToken,
    Notification,
    NotificationPreference,
    WaitlistEntry,
    WaitlistOffer,
)
from app.modules.notifications.providers import (
    InMemoryNotificationSmsProvider,
    InMemoryPushProvider,
)
from app.modules.notifications.router import (
    get_notification_sms_provider,
    get_push_provider,
)
from app.modules.notifications.service import NotificationService, WaitlistService
from app.modules.notifications.templates import TEMPLATES, render_template
from app.modules.notifications.worker import (
    process_outbox_events,
    schedule_upcoming_booking_reminders,
)
from app.modules.scheduling.models import Break, ScheduleException, TimeOff, WorkingHour
from app.modules.services.models import Service, StaffService
from app.modules.shops.models import Shop, ShopMembership, StaffProfile
from tests.identity_test_helpers import IDENTITY_TEST_TABLES


def create_verified_user_and_login(
    client: TestClient,
    sms_sender: InMemorySmsSender,
    *,
    phone: str,
    display_name: str = "Test User",
) -> tuple[str, dict[str, str]]:
    _ = display_name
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
    return str(data["user_id"]), {"Authorization": f"Bearer {data['access_token']}"}


PHASE09_TEST_TABLES = [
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
    Notification.__table__,
    DevicePushToken.__table__,
    NotificationPreference.__table__,
    WaitlistEntry.__table__,
    WaitlistOffer.__table__,
    AuditLog.__table__,
]


@pytest.fixture()
def phase09_env() -> Generator[
    tuple[
        TestClient,
        sessionmaker[Session],
        InMemoryPushProvider,
        InMemoryNotificationSmsProvider,
        InMemorySmsSender,
    ],
    None,
    None,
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
        for table in IDENTITY_TEST_TABLES:
            table.create(bind=conn, checkfirst=True)  # type: ignore[attr-defined]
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
        for table in PHASE09_TEST_TABLES:
            if table not in IDENTITY_TEST_TABLES:
                table.create(bind=conn, checkfirst=True)  # type: ignore[attr-defined]

    session_factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    sms_sender = InMemorySmsSender()
    rate_limiter = SlidingWindowRateLimiter()
    sms_monitor = SmsAbuseMonitor(threshold_per_hour=100)
    oidc_verifier = StubOidcTokenVerifier()
    push_provider = InMemoryPushProvider()
    notif_sms_provider = InMemoryNotificationSmsProvider()

    test_settings = Settings(
        app_env=AppEnv.TEST,
        jwt_secret_key="test-phase09-jwt-secret-key-0123456789",
        otp_hmac_secret="test-phase09-otp-secret-key-0123456789",
        booking_reminder_lead_minutes=120,
        notification_worker_max_retries=3,
        notification_worker_base_backoff_seconds=10,
        waitlist_default_offer_ttl_minutes=15,
    )

    app = create_app()

    def override_db() -> Generator[Session, None, None]:
        with session_factory() as session:
            yield session

    app.dependency_overrides[get_db_session] = override_db
    app.dependency_overrides[get_settings] = lambda: test_settings
    app.dependency_overrides[get_sms_sender] = lambda: sms_sender
    app.dependency_overrides[get_rate_limiter] = lambda: rate_limiter
    app.dependency_overrides[get_sms_monitor] = lambda: sms_monitor
    app.dependency_overrides[get_oidc_verifier] = lambda: oidc_verifier
    app.dependency_overrides[get_push_provider] = lambda: push_provider
    app.dependency_overrides[get_notification_sms_provider] = lambda: notif_sms_provider

    with TestClient(app) as client:
        yield client, session_factory, push_provider, notif_sms_provider, sms_sender


def _seed_shop_and_staff(
    db: Session,
    *,
    owner_user_id: UUID,
    staff_user_id: UUID,
    timezone: str = "Europe/Istanbul",
    approval_mode: str = "auto",
) -> tuple[Shop, StaffProfile, Service]:
    shop = Shop(
        owner_user_id=owner_user_id,
        name="Phase 09 Barber",
        slug=f"phase09-barber-{owner_user_id.hex[:8]}",
        business_model="single_cashier",
        booking_approval_mode=approval_mode,
        timezone=timezone,
        address_line="Test Cad. No:1",
        city="Istanbul",
        district="Kadikoy",
        is_active=True,
    )
    db.add(shop)
    db.flush()

    membership = ShopMembership(
        shop_id=shop.id,
        user_id=staff_user_id,
        role="staff",
        status="active",
    )
    db.add(membership)
    db.flush()

    staff = StaffProfile(
        shop_id=shop.id,
        membership_id=membership.id,
        user_id=staff_user_id,
        display_name="Ali Usta",
        is_bookable=True,
    )
    db.add(staff)
    db.flush()

    service = Service(
        shop_id=shop.id,
        name="Sac Kesimi",
        duration_minutes=30,
        buffer_minutes=0,
        price_amount=Decimal("250.00"),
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
                end_time=time(20, 0),
                is_closed=False,
            )
        )
    db.commit()
    return shop, staff, service


def test_device_push_token_lifecycle_and_invalid_token_deactivation(
    phase09_env: tuple[
        TestClient,
        sessionmaker[Session],
        InMemoryPushProvider,
        InMemoryNotificationSmsProvider,
        InMemorySmsSender,
    ],
) -> None:
    client, session_factory, push_provider, sms_provider, auth_sms = phase09_env
    user_id_str, headers = create_verified_user_and_login(
        client, auth_sms, phone="+905551110001", display_name="Token User"
    )
    user_id = UUID(user_id_str)

    reg = client.post(
        "/api/v1/notifications/devices",
        headers=headers,
        json={"device_id": "iphone-15", "platform": "ios", "token": "fcm-token-v1-12345"},
    )
    assert reg.status_code == 200
    assert reg.json()["is_active"] is True

    # Refresh same device_id updates token
    reg2 = client.post(
        "/api/v1/notifications/devices",
        headers=headers,
        json={"device_id": "iphone-15", "platform": "ios", "token": "fcm-token-v2-67890"},
    )
    assert reg2.status_code == 200
    assert reg2.json()["id"] == reg.json()["id"]

    # Simulate provider reporting token invalid
    push_provider.invalid_tokens.add("fcm-token-v2-67890")
    with session_factory() as db:
        svc = NotificationService(db, push_provider=push_provider, sms_provider=sms_provider)
        notif = svc.dispatch_notification(
            user_id=user_id,
            template_key="booking_confirmed",
            idempotency_key="test-invalid-token-1",
            context={"shop_name": "Test Barber", "local_time": "2026-12-23 14:00"},
            raise_on_transient_failure=False,
        )
        assert notif.status == "skipped"

    listed = client.get("/api/v1/notifications/devices?active_only=true", headers=headers)
    assert listed.status_code == 200
    assert listed.json()["items"] == []

    # Re-register and logout unregister
    client.post(
        "/api/v1/notifications/devices",
        headers=headers,
        json={"device_id": "iphone-15", "platform": "ios", "token": "fcm-token-v3-valid"},
    )
    unreg = client.delete("/api/v1/notifications/devices/iphone-15", headers=headers)
    assert unreg.status_code == 200
    assert unreg.json()["is_active"] is False
    assert unreg.json()["invalidation_reason"] == "user_logout"


def test_preferences_transactional_vs_marketing_and_sms_fallback(
    phase09_env: tuple[
        TestClient,
        sessionmaker[Session],
        InMemoryPushProvider,
        InMemoryNotificationSmsProvider,
        InMemorySmsSender,
    ],
) -> None:
    client, session_factory, push_provider, sms_provider, auth_sms = phase09_env
    user_id_str, headers = create_verified_user_and_login(
        client, auth_sms, phone="+905551110002", display_name="Pref User"
    )
    user_id = UUID(user_id_str)

    # All templates render cleanly
    for key in TEMPLATES:
        rendered = render_template(
            key,
            {
                "shop_name": "Berber",
                "local_time": "14:00",
                "timezone": "Europe/Istanbul",
                "amount": "250 TRY",
                "title": "Kampanya",
                "body": "%20 indirim",
            },
        )
        assert rendered.title

    # Marketing is opt-in (blocked by default)
    with session_factory() as db:
        svc = NotificationService(db, push_provider=push_provider, sms_provider=sms_provider)
        mkt = svc.dispatch_notification(
            user_id=user_id,
            template_key="marketing_campaign",
            idempotency_key="mkt-1",
            context={"title": "Promo", "body": "20% off"},
        )
        assert mkt.status == "skipped"

    # Opt-in to marketing + set SMS phone, then unsubscribe marketing
    upd = client.put(
        "/api/v1/notifications/preferences",
        headers=headers,
        json={
            "marketing_push_enabled": True,
            "transactional_sms_fallback_enabled": True,
            "sms_phone_e164": "+905551110002",
        },
    )
    assert upd.status_code == 200
    assert upd.json()["marketing_push_enabled"] is True
    assert upd.json()["has_sms_phone"] is True

    unsub = client.post("/api/v1/notifications/preferences/unsubscribe-marketing", headers=headers)
    assert unsub.status_code == 200
    assert unsub.json()["marketing_push_enabled"] is False
    assert unsub.json()["marketing_unsubscribed_at"] is not None

    # Transactional still delivers via SMS fallback when push is unavailable
    client.post(
        "/api/v1/notifications/devices",
        headers=headers,
        json={"device_id": "android-1", "platform": "android", "token": "fcm-android-valid"},
    )
    push_provider.unavailable = True

    with session_factory() as db:
        svc = NotificationService(db, push_provider=push_provider, sms_provider=sms_provider)
        tx = svc.dispatch_notification(
            user_id=user_id,
            template_key="payment_refunded",
            idempotency_key="tx-refund-1",
            context={"amount": "250.00 TRY"},
        )
        assert tx.channel == "sms"
        assert tx.status == "sent"
        assert len(sms_provider.sent_messages) == 1

        # Idempotency prevents duplicate send
        tx_dup = svc.dispatch_notification(
            user_id=user_id,
            template_key="payment_refunded",
            idempotency_key="tx-refund-1",
            context={"amount": "250.00 TRY"},
        )
        assert tx_dup.id == tx.id
        assert len(sms_provider.sent_messages) == 1


def test_outbox_retry_exponential_backoff_and_dead_letter(
    phase09_env: tuple[
        TestClient,
        sessionmaker[Session],
        InMemoryPushProvider,
        InMemoryNotificationSmsProvider,
        InMemorySmsSender,
    ],
) -> None:
    client, session_factory, push_provider, sms_provider, auth_sms = phase09_env
    admin_id_str, admin_headers = create_verified_user_and_login(
        client, auth_sms, phone="+905551110003", display_name="Admin User"
    )
    customer_id_str, customer_headers = create_verified_user_and_login(
        client, auth_sms, phone="+905551110004", display_name="Cust User"
    )
    customer_id = UUID(customer_id_str)

    with session_factory() as db:
        db.add(PlatformRole(user_id=UUID(admin_id_str), role="support"))
        shop, _, _ = _seed_shop_and_staff(
            db, owner_user_id=UUID(admin_id_str), staff_user_id=UUID(admin_id_str)
        )
        shop_id = shop.id

    client.post(
        "/api/v1/notifications/devices",
        headers=customer_headers,
        json={"device_id": "dev-1", "platform": "ios", "token": "valid-token-dlq"},
    )

    t0 = datetime(2026, 12, 23, 10, 0, tzinfo=UTC)
    with session_factory() as db:
        event_row = OutboxEvent(
            shop_id=shop_id,
            aggregate_type="payment",
            aggregate_id="pay-1",
            event_type="payment.refunded",
            payload={"customer_user_id": customer_id_str, "amount": "100 TRY"},
            status="pending",
            correlation_id="corr-dlq",
            available_at=t0,
        )
        db.add(event_row)
        db.commit()
        event_id = event_row.id

    # Simulate total provider outage
    push_provider.unavailable = True
    sms_provider.available = False

    with session_factory() as db:
        s1 = process_outbox_events(
            db,
            push_provider=push_provider,
            sms_provider=sms_provider,
            now=t0,
            max_retries=3,
            base_backoff_seconds=10,
        )
        assert s1["retried"] == 1
        ev = db.get(OutboxEvent, event_id)
        assert ev is not None
        assert ev.retry_count == 1
        assert ev.status == "pending"
        # Backoff 1: 10s
        assert ev.available_at.replace(tzinfo=UTC) == t0 + timedelta(seconds=10)

        # Retry 2 at t0 + 10s -> backoff 20s
        s2 = process_outbox_events(
            db,
            push_provider=push_provider,
            sms_provider=sms_provider,
            now=t0 + timedelta(seconds=10),
            max_retries=3,
            base_backoff_seconds=10,
        )
        assert s2["retried"] == 1
        ev = db.get(OutboxEvent, event_id)
        assert ev is not None
        assert ev.retry_count == 2
        assert ev.available_at.replace(tzinfo=UTC) == t0 + timedelta(seconds=30)

        # Retry 3 at t0 + 30s -> dead_letter
        s3 = process_outbox_events(
            db,
            push_provider=push_provider,
            sms_provider=sms_provider,
            now=t0 + timedelta(seconds=30),
            max_retries=3,
            base_backoff_seconds=10,
        )
        assert s3["dead_lettered"] == 1
        ev = db.get(OutboxEvent, event_id)
        assert ev is not None
        assert ev.status == "dead_letter"
        assert ev.dead_lettered_at is not None

    dlq_resp = client.get("/api/v1/admin/notifications/dead-letter", headers=admin_headers)
    assert dlq_resp.status_code == 200
    assert len(dlq_resp.json()["outbox_dead_letters"]) == 1
    assert dlq_resp.json()["outbox_dead_letters"][0]["id"] == str(event_id)
    assert customer_id != UUID(admin_id_str)


def test_two_hour_timezone_aware_reminder_for_customer_and_staff(
    phase09_env: tuple[
        TestClient,
        sessionmaker[Session],
        InMemoryPushProvider,
        InMemoryNotificationSmsProvider,
        InMemorySmsSender,
    ],
) -> None:
    client, session_factory, push_provider, sms_provider, auth_sms = phase09_env
    staff_id_str, staff_headers = create_verified_user_and_login(
        client, auth_sms, phone="+905551110005", display_name="Staff User"
    )
    cust_id_str, cust_headers = create_verified_user_and_login(
        client, auth_sms, phone="+905551110006", display_name="Customer User"
    )

    client.post(
        "/api/v1/notifications/devices",
        headers=staff_headers,
        json={"device_id": "staff-dev", "platform": "android", "token": "staff-push-token"},
    )
    client.post(
        "/api/v1/notifications/devices",
        headers=cust_headers,
        json={"device_id": "cust-dev", "platform": "ios", "token": "cust-push-token"},
    )

    # Booking at 11:00 UTC = 14:00 Europe/Istanbul
    booking_start = datetime(2026, 12, 24, 11, 0, tzinfo=UTC)
    now_before = datetime(2026, 12, 24, 8, 30, tzinfo=UTC)  # 2.5h before
    now_in_window = datetime(2026, 12, 24, 9, 10, tzinfo=UTC)  # 1h50m before (scheduler delay)

    with session_factory() as db:
        shop, staff, service = _seed_shop_and_staff(
            db,
            owner_user_id=UUID(staff_id_str),
            staff_user_id=UUID(staff_id_str),
            timezone="Europe/Istanbul",
        )
        booking_resp, _ = BookingService(db).create_booking(
            UUID(cust_id_str),
            BookingCreateRequest(
                shop_id=shop.id,
                staff_profile_id=staff.id,
                service_ids=[service.id],
                start_at=booking_start,
            ),
            idempotency_key="rem-booking-1",
            now=now_before - timedelta(days=1),
        )
        assert booking_resp.status == "confirmed"

        # Too early (lead_minutes=120)
        count_early = schedule_upcoming_booking_reminders(
            db,
            push_provider=push_provider,
            sms_provider=sms_provider,
            now=now_before,
            lead_minutes=120,
        )
        assert count_early == 0

        # Inside 2h window -> sends to BOTH customer and staff in Europe/Istanbul local time (14:00)
        count_due = schedule_upcoming_booking_reminders(
            db,
            push_provider=push_provider,
            sms_provider=sms_provider,
            now=now_in_window,
            lead_minutes=120,
        )
        assert count_due == 2
        assert len(push_provider.sent_messages) == 2
        assert all("14:00" in msg.body for msg in push_provider.sent_messages)
        assert {msg.token for msg in push_provider.sent_messages} == {
            "cust-push-token",
            "staff-push-token",
        }

        # Re-run does not send duplicates
        count_dup = schedule_upcoming_booking_reminders(
            db,
            push_provider=push_provider,
            sms_provider=sms_provider,
            now=now_in_window + timedelta(minutes=10),
            lead_minutes=120,
        )
        assert count_dup == 0
        assert len(push_provider.sent_messages) == 2


def test_waitlist_fifo_single_slot_allocation_expiry_promotion_and_atomic_accept(
    phase09_env: tuple[
        TestClient,
        sessionmaker[Session],
        InMemoryPushProvider,
        InMemoryNotificationSmsProvider,
        InMemorySmsSender,
    ],
) -> None:
    client, session_factory, push_provider, sms_provider, auth_sms = phase09_env
    owner_id_str, _ = create_verified_user_and_login(
        client, auth_sms, phone="+905551110007", display_name="Owner"
    )
    cust_orig_str, _ = create_verified_user_and_login(
        client, auth_sms, phone="+905551110008", display_name="Original"
    )
    cust_a_str, cust_a_headers = create_verified_user_and_login(
        client, auth_sms, phone="+905551110009", display_name="Customer A"
    )
    cust_b_str, cust_b_headers = create_verified_user_and_login(
        client, auth_sms, phone="+905551110010", display_name="Customer B"
    )

    t_created = datetime(2026, 12, 24, 8, 0, tzinfo=UTC)
    slot_start = datetime(2026, 12, 25, 10, 0, tzinfo=UTC)

    with session_factory() as db:
        shop, staff, service = _seed_shop_and_staff(
            db,
            owner_user_id=UUID(owner_id_str),
            staff_user_id=UUID(owner_id_str),
        )
        shop_id, staff_id, service_id = shop.id, staff.id, service.id
        booking_resp, _ = BookingService(db).create_booking(
            UUID(cust_orig_str),
            BookingCreateRequest(
                shop_id=shop_id,
                staff_profile_id=staff_id,
                service_ids=[service_id],
                start_at=slot_start,
            ),
            idempotency_key="wl-orig-booking",
            now=t_created,
        )
        orig_booking_id = booking_resp.id

    # Customer A joins first, then Customer B
    wl_a = client.post(
        "/api/v1/waitlist",
        headers=cust_a_headers,
        json={
            "shop_id": str(shop_id),
            "staff_profile_id": str(staff_id),
            "service_ids": [str(service_id)],
            "window_start_at": "2026-12-25T09:00:00Z",
            "window_end_at": "2026-12-25T12:00:00Z",
            "offer_ttl_minutes": 15,
        },
    )
    assert wl_a.status_code == 201

    wl_b = client.post(
        "/api/v1/waitlist",
        headers=cust_b_headers,
        json={
            "shop_id": str(shop_id),
            "service_ids": [str(service_id)],
            "window_start_at": "2026-12-25T09:00:00Z",
            "window_end_at": "2026-12-25T12:00:00Z",
            "offer_ttl_minutes": 15,
        },
    )
    assert wl_b.status_code == 201

    # Ensure deterministic FIFO created_at ordering on coarse-timer platforms (e.g. Windows)
    with session_factory() as db:
        entry_a = db.get(WaitlistEntry, UUID(wl_a.json()["id"]))
        entry_b = db.get(WaitlistEntry, UUID(wl_b.json()["id"]))
        assert entry_a is not None and entry_b is not None
        entry_a.created_at = t_created
        entry_b.created_at = t_created + timedelta(seconds=1)
        db.commit()

    # Original customer cancels booking -> outbox triggers waitlist offer to Customer A
    t_cancel = datetime(2026, 12, 24, 9, 0, tzinfo=UTC)
    with session_factory() as db:
        BookingService(db).transition_booking(
            orig_booking_id,
            UUID(cust_orig_str),
            "cancelled_by_customer",
            now=t_cancel,
        )
        process_outbox_events(
            db, push_provider=push_provider, sms_provider=sms_provider, now=t_cancel
        )

    my_a = client.get("/api/v1/waitlist/me", headers=cust_a_headers).json()
    my_b = client.get("/api/v1/waitlist/me", headers=cust_b_headers).json()
    assert len(my_a["offers"]) == 1
    assert my_a["offers"][0]["status"] == "pending"
    assert len(my_b["offers"]) == 0

    offer_a_id = UUID(my_a["offers"][0]["id"])

    # Attempting to offer the same slot again while A's offer is pending is blocked by DB constraint
    with session_factory() as db:
        dup_offer = WaitlistService(db).offer_next_for_cancelled_slot(
            shop_id=shop_id,
            staff_profile_id=staff_id,
            slot_start_at=slot_start,
            slot_end_at=slot_start + timedelta(minutes=30),
            now=t_cancel + timedelta(minutes=1),
        )
        assert dup_offer is None

    # Customer B cannot accept Customer A's offer
    forbidden_accept = client.post(
        f"/api/v1/waitlist/offers/{offer_a_id}/accept", headers=cust_b_headers
    )
    assert forbidden_accept.status_code == 403

    # Expire Customer A's offer -> automatically promotes Customer B
    t_expire = t_cancel + timedelta(minutes=20)
    with session_factory() as db:
        expired_count = WaitlistService(db).expire_waitlist_offers(now=t_expire)
        assert expired_count == 1

    my_b_after = client.get("/api/v1/waitlist/me", headers=cust_b_headers).json()
    assert len(my_b_after["offers"]) == 1
    assert my_b_after["offers"][0]["status"] == "pending"
    offer_b_id = UUID(my_b_after["offers"][0]["id"])

    # Customer B atomically accepts offer -> creates booking
    accept_b = client.post(f"/api/v1/waitlist/offers/{offer_b_id}/accept", headers=cust_b_headers)
    assert accept_b.status_code == 201
    booking_data = accept_b.json()
    assert booking_data["customer_user_id"] == cust_b_str
    assert booking_data["status"] == "confirmed"

    with session_factory() as db:
        offer_b = db.get(WaitlistOffer, offer_b_id)
        assert offer_b is not None
        assert offer_b.status == "accepted"
        assert offer_b.booking_id == UUID(booking_data["id"])
        active_offers = list(
            db.scalars(
                select(WaitlistOffer).where(WaitlistOffer.status.in_(("pending", "accepted")))
            ).all()
        )
        assert len(active_offers) == 1
