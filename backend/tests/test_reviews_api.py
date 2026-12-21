"""Integration tests for Phase 08 review API, moderation queue, reports, blocks, and appeals."""

from __future__ import annotations

import logging
import os
import secrets
import tempfile
from collections.abc import Generator
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any, cast
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Table, create_engine, event, select, text
from sqlalchemy.orm import Session, sessionmaker

import app.db.models  # noqa: F401
from app.core.config import AppEnv, Settings, get_settings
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
from app.modules.identity.models import PlatformRole, User
from app.modules.identity.oidc import StubOidcTokenVerifier
from app.modules.identity.rate_limit import SlidingWindowRateLimiter, SmsAbuseMonitor
from app.modules.identity.security import generate_totp_code
from app.modules.identity.sms import InMemorySmsSender
from app.modules.reviews.models import (
    Review,
    ReviewAppeal,
    ReviewModeration,
    ReviewReport,
    UserBlock,
)
from app.modules.shops.models import ShopMembership, StaffProfile
from tests.identity_test_helpers import IDENTITY_TEST_TABLES

REVIEW_TEST_TABLES = [
    *IDENTITY_TEST_TABLES,
    ShopMembership.__table__,
    StaffProfile.__table__,
    Booking.__table__,
    Review.__table__,
    ReviewModeration.__table__,
    ReviewReport.__table__,
    ReviewAppeal.__table__,
    UserBlock.__table__,
    AuditLog.__table__,
]


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _register_customer_with_phone(
    client: TestClient,
    sms_sender: InMemorySmsSender,
    phone: str,
    full_name: str,
) -> dict[str, Any]:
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
    data = cast(dict[str, Any], ver.json())
    client.patch(
        "/api/v1/auth/me",
        json={"display_name": full_name},
        headers=_auth_header(str(data["access_token"])),
    )
    return data


def _enroll_and_verify_mfa(client: TestClient, access_token: str) -> str:
    headers = _auth_header(access_token)
    enroll = client.post("/api/v1/auth/mfa/enroll", headers=headers)
    assert enroll.status_code == 200
    code = generate_totp_code(str(enroll.json()["totp_secret"]))
    verify = client.post("/api/v1/auth/mfa/verify", headers=headers, json={"code": code})
    assert verify.status_code == 200
    return str(verify.json()["access_token"])


@pytest.fixture()
def review_ctx() -> Generator[dict[str, Any], None, None]:
    fd, db_file = tempfile.mkstemp(prefix="barber_reviews_", suffix=".db")
    os.close(fd)
    engine = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def _enable_fk(dbapi_connection: Any, _connection_record: Any) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    with engine.begin() as conn:
        for tbl in IDENTITY_TEST_TABLES:
            cast(Table, tbl).create(bind=conn, checkfirst=True)
        conn.execute(
            text(
                "CREATE TABLE IF NOT EXISTS shops ("
                "id CHAR(36) PRIMARY KEY, "
                "owner_user_id CHAR(36) NOT NULL REFERENCES users(id), "
                "name VARCHAR(160) NOT NULL, "
                "slug VARCHAR(180) NOT NULL UNIQUE, "
                "business_model VARCHAR(32) NOT NULL DEFAULT 'single_cashier', "
                "approval_status VARCHAR(32) NOT NULL DEFAULT 'approved', "
                "timezone VARCHAR(64) NOT NULL DEFAULT 'Europe/Istanbul', "
                "city VARCHAR(80) NOT NULL DEFAULT 'Istanbul', "
                "district VARCHAR(80) NOT NULL DEFAULT 'Kadikoy', "
                "address_line VARCHAR(240) NOT NULL DEFAULT 'Moda Cd. No 1', "
                "created_at DATETIME DEFAULT CURRENT_TIMESTAMP, "
                "updated_at DATETIME DEFAULT CURRENT_TIMESTAMP"
                ")"
            )
        )
        for tbl in REVIEW_TEST_TABLES[len(IDENTITY_TEST_TABLES) :]:
            cast(Table, tbl).create(bind=conn, checkfirst=True)

    SessionLocal = sessionmaker(
        bind=engine, autoflush=False, autocommit=False, expire_on_commit=False
    )
    sms_sender = InMemorySmsSender()
    rate_limiter = SlidingWindowRateLimiter()
    sms_monitor = SmsAbuseMonitor(threshold_per_hour=20)
    oidc_verifier = StubOidcTokenVerifier()
    test_settings = Settings(
        app_env=AppEnv.TEST,
        database_url=f"sqlite:///{db_file}",
        jwt_secret_key=secrets.token_hex(24),
        otp_hmac_secret=secrets.token_hex(24),
        media_signing_secret=secrets.token_hex(24),
    )

    app = create_app()

    def _override_db() -> Generator[Session, None, None]:
        db = SessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db_session] = _override_db
    app.dependency_overrides[get_settings] = lambda: test_settings
    app.dependency_overrides[get_sms_sender] = lambda: sms_sender
    app.dependency_overrides[get_rate_limiter] = lambda: rate_limiter
    app.dependency_overrides[get_sms_monitor] = lambda: sms_monitor
    app.dependency_overrides[get_oidc_verifier] = lambda: oidc_verifier

    with TestClient(app) as client:
        yield {
            "client": client,
            "SessionLocal": SessionLocal,
            "sms_sender": sms_sender,
        }

    engine.dispose()
    Path(db_file).unlink(missing_ok=True)


def _seed_shop_and_staff(db: Session, owner_id: UUID) -> tuple[UUID, UUID]:
    shop_id = uuid4()
    db.execute(
        text(
            "INSERT INTO shops (id, owner_user_id, name, slug) "
            "VALUES (:id, :owner_user_id, :name, :slug)"
        ),
        {
            "id": shop_id.hex,
            "owner_user_id": owner_id.hex,
            "name": "Usta Berber",
            "slug": f"usta-berber-{uuid4().hex[:6]}",
        },
    )
    membership = ShopMembership(
        shop_id=shop_id,
        user_id=owner_id,
        role="owner",
        status="active",
    )
    db.add(membership)
    db.flush()
    staff = StaffProfile(
        shop_id=shop_id,
        membership_id=membership.id,
        user_id=owner_id,
        display_name="Ali Usta",
        is_bookable=True,
    )
    db.add(staff)
    db.commit()
    return shop_id, staff.id


def _seed_booking(
    db: Session,
    *,
    shop_id: UUID,
    staff_id: UUID,
    customer_id: UUID,
    booking_status: str,
) -> UUID:
    start_at = datetime.now(UTC) - timedelta(hours=2)
    end_at = start_at + timedelta(minutes=30)
    booking = Booking(
        shop_id=shop_id,
        customer_user_id=customer_id,
        staff_profile_id=staff_id,
        status=booking_status,
        booking_source="app",
        start_at=start_at,
        end_at=end_at,
        blocked_end_at=end_at,
        total_service_minutes=30,
        buffer_minutes=0,
        subtotal_amount=Decimal("250.00"),
        currency="TRY",
        shop_timezone="Europe/Istanbul",
    )
    db.add(booking)
    db.commit()
    return booking.id


def test_review_requires_completed_booking_and_single_review_per_booking(
    review_ctx: dict[str, Any],
) -> None:
    client: TestClient = review_ctx["client"]
    SessionLocal = review_ctx["SessionLocal"]
    sms_sender: InMemorySmsSender = review_ctx["sms_sender"]

    owner = _register_customer_with_phone(client, sms_sender, "+905551110001", "Owner One")
    customer = _register_customer_with_phone(client, sms_sender, "+905551110002", "Ahmet Yılmaz")
    other = _register_customer_with_phone(client, sms_sender, "+905551110003", "Mehmet Kaya")

    with SessionLocal() as db:
        user_row = db.scalar(select(User).where(User.id == UUID(customer["user_id"])))
        assert user_row is not None
        user_row.display_name = "Ahmet Yılmaz"
        db.commit()
        shop_id, staff_id = _seed_shop_and_staff(db, UUID(owner["user_id"]))
        confirmed_booking_id = _seed_booking(
            db,
            shop_id=shop_id,
            staff_id=staff_id,
            customer_id=UUID(customer["user_id"]),
            booking_status="confirmed",
        )
        completed_booking_id = _seed_booking(
            db,
            shop_id=shop_id,
            staff_id=staff_id,
            customer_id=UUID(customer["user_id"]),
            booking_status="completed",
        )

    # Non-completed booking cannot be reviewed
    res_uncompleted = client.post(
        "/api/v1/reviews",
        json={"booking_id": str(confirmed_booking_id), "rating": 5, "comment_text": "Harika"},
        headers=_auth_header(customer["access_token"]),
    )
    assert res_uncompleted.status_code == 409
    assert res_uncompleted.json()["error"]["code"] == "BOOKING_NOT_COMPLETED"

    # Another user cannot review customer's booking
    res_other = client.post(
        "/api/v1/reviews",
        json={"booking_id": str(completed_booking_id), "rating": 5, "comment_text": "Harika"},
        headers=_auth_header(other["access_token"]),
    )
    assert res_other.status_code == 403

    # Completed booking succeeds and returns pseudonymized author
    res_ok = client.post(
        "/api/v1/reviews",
        json={"booking_id": str(completed_booking_id), "rating": 5, "comment_text": "Çok temiz"},
        headers=_auth_header(customer["access_token"]),
    )
    assert res_ok.status_code == 201
    body = res_ok.json()
    assert body["status"] == "published"
    assert body["author_pseudonym"] == "Ahmet Y."

    # Second review for same booking fails
    res_dup = client.post(
        "/api/v1/reviews",
        json={"booking_id": str(completed_booking_id), "rating": 4},
        headers=_auth_header(customer["access_token"]),
    )
    assert res_dup.status_code == 409
    assert res_dup.json()["error"]["code"] == "REVIEW_ALREADY_EXISTS"

    # Public shop reviews omit customer_user_id and show pseudonym
    pub = client.get(f"/api/v1/shops/{shop_id}/reviews")
    assert pub.status_code == 200
    pub_data = pub.json()
    assert pub_data["total_published_reviews"] == 1
    assert pub_data["average_rating"] == "5.00"
    assert "customer_user_id" not in pub_data["items"][0]
    assert pub_data["items"][0]["author_pseudonym"] == "Ahmet Y."


def test_flagged_and_rejected_reviews_never_publish_and_raw_text_not_logged(
    review_ctx: dict[str, Any],
    caplog: pytest.LogCaptureFixture,
) -> None:
    client: TestClient = review_ctx["client"]
    SessionLocal = review_ctx["SessionLocal"]
    sms_sender: InMemorySmsSender = review_ctx["sms_sender"]

    owner = _register_customer_with_phone(client, sms_sender, "+905551110011", "Owner Two")
    customer = _register_customer_with_phone(client, sms_sender, "+905551110012", "Ayşe Demir")

    with SessionLocal() as db:
        user_row = db.scalar(select(User).where(User.id == UUID(customer["user_id"])))
        assert user_row is not None
        user_row.display_name = "Ahmet Yılmaz"
        db.commit()
        shop_id, staff_id = _seed_shop_and_staff(db, UUID(owner["user_id"]))
        b_flag = _seed_booking(
            db,
            shop_id=shop_id,
            staff_id=staff_id,
            customer_id=UUID(customer["user_id"]),
            booking_status="completed",
        )
        b_reject = _seed_booking(
            db,
            shop_id=shop_id,
            staff_id=staff_id,
            customer_id=UUID(customer["user_id"]),
            booking_status="completed",
        )

    flagged_raw_comment = "Çok rezil bir deneyimdi gizli_yorum_metni_123"
    rejected_raw_comment = "a.m.k berbat gizli_kufur_metni_456"

    with caplog.at_level(logging.INFO, logger="barber.reviews"):
        res_flag = client.post(
            "/api/v1/reviews",
            json={"booking_id": str(b_flag), "rating": 2, "comment_text": flagged_raw_comment},
            headers=_auth_header(customer["access_token"]),
        )
        res_reject = client.post(
            "/api/v1/reviews",
            json={"booking_id": str(b_reject), "rating": 1, "comment_text": rejected_raw_comment},
            headers=_auth_header(customer["access_token"]),
        )

    assert res_flag.status_code == 201
    assert res_flag.json()["status"] == "flagged_for_review"
    assert res_flag.json()["moderation_decision"] == "review_required"

    assert res_reject.status_code == 201
    assert res_reject.json()["status"] == "rejected"
    assert res_reject.json()["moderation_decision"] == "rejected"

    # Neither flagged nor rejected review appears in public listing
    pub = client.get(f"/api/v1/shops/{shop_id}/reviews")
    assert pub.status_code == 200
    assert pub.json()["total_published_reviews"] == 0

    # Raw comment text must not appear in logs or audit logs
    assert flagged_raw_comment not in caplog.text
    assert rejected_raw_comment not in caplog.text
    with SessionLocal() as db:
        audits = db.scalars(select(AuditLog)).all()
        for audit in audits:
            serialized = f"{audit.before_state} {audit.after_state}"
            assert flagged_raw_comment not in serialized
            assert rejected_raw_comment not in serialized

    # Customer edits and resubmits the flagged comment -> becomes published
    flag_review_id = res_flag.json()["id"]
    res_edit = client.patch(
        f"/api/v1/reviews/{flag_review_id}/comment",
        json={"comment_text": "Bekleme süresi biraz uzundu ama kesim güzeldi."},
        headers=_auth_header(customer["access_token"]),
    )
    assert res_edit.status_code == 200
    assert res_edit.json()["status"] == "published"

    pub_after = client.get(f"/api/v1/shops/{shop_id}/reviews")
    assert pub_after.json()["total_published_reviews"] == 1


def test_report_block_appeal_and_admin_mfa_moderation_flow(
    review_ctx: dict[str, Any],
) -> None:
    client: TestClient = review_ctx["client"]
    SessionLocal = review_ctx["SessionLocal"]
    sms_sender: InMemorySmsSender = review_ctx["sms_sender"]

    owner = _register_customer_with_phone(client, sms_sender, "+905551110021", "Owner Three")
    author = _register_customer_with_phone(client, sms_sender, "+905551110022", "Burak Can")
    viewer = _register_customer_with_phone(client, sms_sender, "+905551110023", "Zeynep Ak")
    admin_user = _register_customer_with_phone(
        client, sms_sender, "+905551110024", "Platform Admin"
    )

    with SessionLocal() as db:
        db.add(PlatformRole(user_id=UUID(admin_user["user_id"]), role="platform_admin"))
        db.commit()
        shop_id, staff_id = _seed_shop_and_staff(db, UUID(owner["user_id"]))
        b_pub = _seed_booking(
            db,
            shop_id=shop_id,
            staff_id=staff_id,
            customer_id=UUID(author["user_id"]),
            booking_status="completed",
        )
        b_flag = _seed_booking(
            db,
            shop_id=shop_id,
            staff_id=staff_id,
            customer_id=UUID(author["user_id"]),
            booking_status="completed",
        )

    # Policy endpoint explains pseudonymity without promising full anonymity
    policy = client.get("/api/v1/reviews/policy")
    assert policy.status_code == 200
    assert "Tam anonimlik vaat edilmez" in policy.json()["anonymity_notice"]

    pub_rev = client.post(
        "/api/v1/reviews",
        json={"booking_id": str(b_pub), "rating": 5, "comment_text": "Çok iyi berber."},
        headers=_auth_header(author["access_token"]),
    ).json()
    flag_rev = client.post(
        "/api/v1/reviews",
        json={"booking_id": str(b_flag), "rating": 3, "comment_text": "Çok rezil bir bekleyiş"},
        headers=_auth_header(author["access_token"]),
    ).json()

    # Viewer blocks author -> public listing for viewer filters out author's review
    block_res = client.post(
        f"/api/v1/reviews/{pub_rev['id']}/block-author",
        json={"reason": "İstenmeyen içerik"},
        headers=_auth_header(viewer["access_token"]),
    )
    assert block_res.status_code == 201
    block_id = block_res.json()["id"]

    viewer_list = client.get(
        f"/api/v1/shops/{shop_id}/reviews",
        headers=_auth_header(viewer["access_token"]),
    )
    assert viewer_list.json()["total_published_reviews"] == 0

    anon_list = client.get(f"/api/v1/shops/{shop_id}/reviews")
    assert anon_list.json()["total_published_reviews"] == 1

    # Unblock restores visibility
    del_block = client.delete(
        f"/api/v1/reviews/blocks/{block_id}",
        headers=_auth_header(viewer["access_token"]),
    )
    assert del_block.status_code == 204
    assert (
        client.get(
            f"/api/v1/shops/{shop_id}/reviews",
            headers=_auth_header(viewer["access_token"]),
        ).json()["total_published_reviews"]
        == 1
    )

    # Viewer reports published review
    rep_res = client.post(
        f"/api/v1/reviews/{pub_rev['id']}/reports",
        json={"reason": "spam", "details": "Şüpheli tekrar"},
        headers=_auth_header(viewer["access_token"]),
    )
    assert rep_res.status_code == 201
    report_id = rep_res.json()["id"]

    # Author appeals flagged review
    appeal_res = client.post(
        f"/api/v1/reviews/{flag_rev['id']}/appeals",
        json={"reason": "Hakaret içermiyor, sadece bekleme süresini eleştirdim."},
        headers=_auth_header(author["access_token"]),
    )
    assert appeal_res.status_code == 201
    appeal_id = appeal_res.json()["id"]

    # Non-MFA admin is blocked from admin endpoints
    no_mfa = client.get(
        "/api/v1/admin/reviews/moderation-queue",
        headers=_auth_header(admin_user["access_token"]),
    )
    assert no_mfa.status_code == 403

    # Enroll & verify MFA for platform_admin
    admin_mfa_token = _enroll_and_verify_mfa(client, admin_user["access_token"])

    queue = client.get(
        "/api/v1/admin/reviews/moderation-queue",
        headers=_auth_header(admin_mfa_token),
    )
    assert queue.status_code == 200
    assert len(queue.json()) == 1
    assert queue.json()[0]["id"] == flag_rev["id"]

    # Admin upholds appeal -> flagged review becomes published
    uphold = client.post(
        f"/api/v1/admin/review-appeals/{appeal_id}/decide",
        json={"decision": "upheld", "resolution_note": "Eleştiri sınırları içinde"},
        headers=_auth_header(admin_mfa_token),
    )
    assert uphold.status_code == 200
    assert uphold.json()["status"] == "upheld"

    # Admin resolves report & hides pub_rev
    resolve = client.post(
        f"/api/v1/admin/review-reports/{report_id}/resolve",
        json={
            "decision": "resolved_action_taken",
            "resolution_note": "Spam doğrulandı",
            "hide_review": True,
        },
        headers=_auth_header(admin_mfa_token),
    )
    assert resolve.status_code == 200
    assert resolve.json()["status"] == "resolved_action_taken"

    # Final public reviews: only flag_rev (upheld) is published; pub_rev is hidden
    final_pub = client.get(f"/api/v1/shops/{shop_id}/reviews").json()
    assert final_pub["total_published_reviews"] == 1
    assert final_pub["items"][0]["id"] == flag_rev["id"]
