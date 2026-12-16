"""Integration tests for Phase 04 shops, staff, permissions, media, and moderation."""

from __future__ import annotations

import base64
import secrets
import struct
from collections.abc import Generator
from datetime import UTC, datetime, timedelta
from typing import cast
from uuid import UUID

from fastapi.testclient import TestClient
from sqlalchemy import StaticPool, Table, create_engine, event, select, text
from sqlalchemy.orm import Session, sessionmaker

import app.db.models  # noqa: F401
from app.core.config import AppEnv, Settings, get_settings
from app.db.session import get_db_session
from app.main import create_app
from app.modules.admin.models import AuditLog
from app.modules.identity.dependencies import (
    get_oidc_verifier,
    get_rate_limiter,
    get_sms_monitor,
    get_sms_sender,
)
from app.modules.identity.models import PlatformRole
from app.modules.identity.oidc import StubOidcTokenVerifier
from app.modules.identity.rate_limit import SlidingWindowRateLimiter, SmsAbuseMonitor
from app.modules.identity.security import generate_totp_code
from app.modules.identity.sms import InMemorySmsSender
from app.modules.shops.media import InMemoryObjectStorage, SignatureMalwareScanner
from app.modules.shops.models import (
    ShopMedia,
    ShopMembership,
    ShopReport,
    StaffInvitation,
    StaffProfile,
)
from app.modules.shops.router import get_malware_scanner, get_object_storage
from tests.identity_test_helpers import IDENTITY_TEST_TABLES


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _grant_platform_role(db: Session, user_id: UUID, role: str) -> None:
    db.add(PlatformRole(user_id=user_id, role=role))
    db.commit()


def _register_phone_user(
    client: TestClient,
    sms_sender: InMemorySmsSender,
    phone: str,
    *,
    full_name: str,
) -> dict[str, object]:
    _ = full_name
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
    return cast(dict[str, object], ver.json())


def _make_jpeg_with_gps() -> bytes:
    exif_body = b"Exif\x00\x00GPSLatitude=41.0082N"
    app1 = b"\xff\xe1" + struct.pack(">H", len(exif_body) + 2) + exif_body
    sof0_body = b"\x08\x00\x01\x00\x01\x01\x01\x11\x00"
    sof0 = b"\xff\xc0" + struct.pack(">H", len(sof0_body) + 2) + sof0_body
    sos = b"\xff\xda\x00\x08\x01\x01\x00\x00\x3f\x00\x7f\xff\xd9"
    return b"\xff\xd8" + app1 + sof0 + sos


class _ShopTestHarness:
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
            # SQLite-compatible shops table (omits PostGIS Geography column)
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
                    "address_line VARCHAR(320) NOT NULL, "
                    "city VARCHAR(80) NOT NULL, "
                    "district VARCHAR(80) NOT NULL, "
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
            for tbl in (
                ShopMembership.__table__,
                StaffProfile.__table__,
                ShopMedia.__table__,
                StaffInvitation.__table__,
                ShopReport.__table__,
                AuditLog.__table__,
            ):
                cast(Table, tbl).create(bind=conn, checkfirst=True)

        self.session_factory = sessionmaker(
            bind=engine, autoflush=False, autocommit=False, expire_on_commit=False
        )
        self.settings = Settings(
            app_env=AppEnv.TEST,
            jwt_secret_key=secrets.token_hex(24),
            otp_hmac_secret=secrets.token_hex(24),
            media_signing_secret=secrets.token_hex(24),
            otp_resend_cooldown_seconds=10,
            otp_max_attempts=3,
        )
        self.sms_sender = InMemorySmsSender()
        self.sms_monitor = SmsAbuseMonitor(threshold_per_hour=100)
        self.rate_limiter = SlidingWindowRateLimiter()
        self.oidc_verifier = StubOidcTokenVerifier()
        self.storage = InMemoryObjectStorage()
        self.scanner = SignatureMalwareScanner()

        app = create_app()

        def _override_db() -> Generator[Session, None, None]:
            session = self.session_factory()
            try:
                yield session
            finally:
                session.close()

        app.dependency_overrides[get_db_session] = _override_db
        app.dependency_overrides[get_settings] = lambda: self.settings
        app.dependency_overrides[get_sms_sender] = lambda: self.sms_sender
        app.dependency_overrides[get_sms_monitor] = lambda: self.sms_monitor
        app.dependency_overrides[get_rate_limiter] = lambda: self.rate_limiter
        app.dependency_overrides[get_oidc_verifier] = lambda: self.oidc_verifier
        app.dependency_overrides[get_object_storage] = lambda: self.storage
        app.dependency_overrides[get_malware_scanner] = lambda: self.scanner

        self.app = app
        self.client = TestClient(app)


def _setup_admin_with_mfa(h: _ShopTestHarness, phone: str) -> dict[str, str]:
    tokens = _register_phone_user(h.client, h.sms_sender, phone, full_name="Platform Admin")
    user_id = UUID(str(tokens["user_id"]))
    with h.session_factory() as db:
        _grant_platform_role(db, user_id, "platform_admin")

    headers = _auth_header(str(tokens["access_token"]))
    enroll = h.client.post("/api/v1/auth/mfa/enroll", headers=headers)
    assert enroll.status_code == 200
    secret_b32 = str(enroll.json()["totp_secret"])

    code = generate_totp_code(secret_b32)
    verify = h.client.post("/api/v1/auth/mfa/verify", headers=headers, json={"code": code})
    assert verify.status_code == 200
    return _auth_header(str(verify.json()["access_token"]))


def _step_up_user(h: _ShopTestHarness, access_token: str) -> dict[str, str]:
    headers = _auth_header(access_token)
    enroll = h.client.post("/api/v1/auth/mfa/enroll", headers=headers)
    assert enroll.status_code == 200

    code = generate_totp_code(str(enroll.json()["totp_secret"]))
    verify = h.client.post("/api/v1/auth/mfa/verify", headers=headers, json={"code": code})
    assert verify.status_code == 200
    return _auth_header(str(verify.json()["access_token"]))


def test_shop_lifecycle_location_media_and_public_privacy() -> None:
    h = _ShopTestHarness()
    owner = _register_phone_user(h.client, h.sms_sender, "+905551110001", full_name="Owner One")
    owner_headers = _auth_header(str(owner["access_token"]))
    admin_headers = _setup_admin_with_mfa(h, "+905551110099")

    # 1. Create shop with manual_address (GPS denied fallback)
    create_res = h.client.post(
        "/api/v1/shops",
        headers=owner_headers,
        json={
            "name": "Kadikoy Makas Studio",
            "description": "Geleneksel ve modern tras",
            "business_model": "single_cashier",
            "address_line": "Bahariye Cad. No: 12",
            "city": "Istanbul",
            "district": "Kadikoy",
            "contact_phone": "+902165550101",
            "location_source": "manual_address",
        },
    )
    assert create_res.status_code == 201
    shop = create_res.json()
    shop_id = shop["id"]
    assert shop["approval_status"] == "draft"
    assert shop["location_source"] == "manual_address"

    # Draft shop is NOT publicly visible
    assert h.client.get(f"/api/v1/shops/{shop_id}").status_code == 404
    assert h.client.get("/api/v1/shops").json()["items"] == []

    # 2. Update location later with manual pin
    loc_res = h.client.patch(
        f"/api/v1/shops/{shop_id}/location",
        headers=owner_headers,
        json={
            "address_line": "Bahariye Cad. No: 14",
            "city": "Istanbul",
            "district": "Kadikoy",
            "latitude": "40.990123",
            "longitude": "29.029456",
            "location_source": "manual_pin",
        },
    )
    assert loc_res.status_code == 200
    assert loc_res.json()["location_source"] == "manual_pin"
    assert loc_res.json()["latitude"] == "40.990123"

    # 3. Upload cover JPEG (with GPS EXIF) and private verification_doc PDF
    cover_b64 = base64.b64encode(_make_jpeg_with_gps()).decode("ascii")
    cover_res = h.client.post(
        f"/api/v1/shops/{shop_id}/media",
        headers=owner_headers,
        json={
            "media_type": "cover",
            "content_type": "image/jpeg",
            "content_base64": cover_b64,
            "is_public": True,
        },
    )
    assert cover_res.status_code == 201
    signed_url = cover_res.json()["signed_url"]

    # Fetch signed URL -> EXIF/GPS stripped!
    media_fetch = h.client.get(signed_url)
    assert media_fetch.status_code == 200
    assert b"GPSLatitude" not in media_fetch.content

    doc_b64 = base64.b64encode(b"%PDF-1.7\n1 0 obj\n<<>>\nendobj\n").decode("ascii")
    doc_res = h.client.post(
        f"/api/v1/shops/{shop_id}/media",
        headers=owner_headers,
        json={
            "media_type": "verification_doc",
            "content_type": "application/pdf",
            "content_base64": doc_b64,
            "is_public": True,  # Server must force False
        },
    )
    assert doc_res.status_code == 201
    assert doc_res.json()["is_public"] is False

    # 4. Submit for review and admin approve
    submit_res = h.client.post(f"/api/v1/shops/{shop_id}/submit-review", headers=owner_headers)
    assert submit_res.status_code == 200
    assert submit_res.json()["approval_status"] == "pending_review"

    approve_res = h.client.post(
        f"/api/v1/admin/shops/{shop_id}/approval",
        headers=admin_headers,
        json={"approval_status": "approved", "note": "Verified"},
    )
    assert approve_res.status_code == 200
    assert approve_res.json()["approval_status"] == "approved"

    # 5. Public listing & detail expose ONLY publishable fields
    list_res = h.client.get("/api/v1/shops?city=Istanbul")
    assert list_res.status_code == 200
    assert len(list_res.json()["items"]) == 1

    pub = h.client.get(f"/api/v1/shops/{shop_id}").json()
    assert "owner_user_id" not in pub
    assert "approval_status" not in pub
    assert len(pub["media"]) == 1
    assert pub["media"][0]["media_type"] == "cover"


def test_invitations_rbac_multi_shop_cross_tenant_and_transfer_close() -> None:
    h = _ShopTestHarness()
    owner_a = _register_phone_user(h.client, h.sms_sender, "+905552220001", full_name="Owner A")
    owner_b = _register_phone_user(h.client, h.sms_sender, "+905552220002", full_name="Owner B")
    manager_a = _register_phone_user(h.client, h.sms_sender, "+905552220003", full_name="Manager A")
    barber = _register_phone_user(h.client, h.sms_sender, "+905552220004", full_name="Barber One")

    owner_a_headers = _auth_header(str(owner_a["access_token"]))
    owner_b_headers = _auth_header(str(owner_b["access_token"]))
    manager_a_headers = _auth_header(str(manager_a["access_token"]))
    barber_headers = _auth_header(str(barber["access_token"]))

    shop_a = h.client.post(
        "/api/v1/shops",
        headers=owner_a_headers,
        json={
            "name": "Shop A",
            "address_line": "Adres A 123",
            "city": "Istanbul",
            "district": "Besiktas",
        },
    ).json()
    shop_b = h.client.post(
        "/api/v1/shops",
        headers=owner_b_headers,
        json={
            "name": "Shop B",
            "address_line": "Adres B 456",
            "city": "Ankara",
            "district": "Cankaya",
        },
    ).json()

    # Cross-tenant BOLA: Owner B cannot manage or invite to Shop A
    assert (
        h.client.patch(
            f"/api/v1/shops/{shop_a['id']}",
            headers=owner_b_headers,
            json={"name": "Hacked"},
        ).status_code
        == 403
    )
    assert (
        h.client.post(
            f"/api/v1/shops/{shop_a['id']}/invitations",
            headers=owner_b_headers,
            json={"role": "staff"},
        ).status_code
        == 403
    )

    # Owner A invites Manager A
    mgr_inv = h.client.post(
        f"/api/v1/shops/{shop_a['id']}/invitations",
        headers=owner_a_headers,
        json={"role": "manager"},
    ).json()
    assert (
        h.client.post(
            "/api/v1/shops/invitations/accept",
            headers=manager_a_headers,
            json={"invite_token": mgr_inv["invite_token"], "display_name": "Manager A"},
        ).status_code
        == 200
    )

    # Single-use invite: second accept fails
    assert (
        h.client.post(
            "/api/v1/shops/invitations/accept",
            headers=barber_headers,
            json={"invite_token": mgr_inv["invite_token"], "display_name": "Hijack"},
        ).status_code
        == 409
    )

    # Manager A cannot invite another manager (least privilege), CAN invite staff
    assert (
        h.client.post(
            f"/api/v1/shops/{shop_a['id']}/invitations",
            headers=manager_a_headers,
            json={"role": "manager"},
        ).status_code
        == 403
    )
    staff_inv_a = h.client.post(
        f"/api/v1/shops/{shop_a['id']}/invitations",
        headers=manager_a_headers,
        json={"role": "staff"},
    ).json()
    accept_a = h.client.post(
        "/api/v1/shops/invitations/accept",
        headers=barber_headers,
        json={"invite_token": staff_inv_a["invite_token"], "display_name": "Usta Berber"},
    )
    assert accept_a.status_code == 200
    staff_profile_id = accept_a.json()["staff_profile_id"]

    # Expired invite check
    expired_inv = h.client.post(
        f"/api/v1/shops/{shop_a['id']}/invitations",
        headers=owner_a_headers,
        json={"role": "staff"},
    ).json()
    with h.session_factory() as db:
        inv_row = db.scalar(
            select(StaffInvitation).where(StaffInvitation.id == UUID(expired_inv["invitation_id"]))
        )
        assert inv_row is not None
        inv_row.expires_at = datetime.now(UTC) - timedelta(minutes=5)
        db.commit()
    assert (
        h.client.post(
            "/api/v1/shops/invitations/accept",
            headers=owner_b_headers,
            json={"invite_token": expired_inv["invite_token"], "display_name": "Late"},
        ).status_code
        == 410
    )

    # Multi-shop staff: Barber also joins Shop B
    staff_inv_b = h.client.post(
        f"/api/v1/shops/{shop_b['id']}/invitations",
        headers=owner_b_headers,
        json={"role": "staff"},
    ).json()
    assert (
        h.client.post(
            "/api/v1/shops/invitations/accept",
            headers=barber_headers,
            json={"invite_token": staff_inv_b["invite_token"], "display_name": "Usta Berber B"},
        ).status_code
        == 200
    )
    my_shops = h.client.get("/api/v1/shops/me/memberships", headers=barber_headers).json()
    assert len(my_shops) == 2

    # Owner sets commission_rate; manager cannot view or edit it; staff can only edit own bio
    assert (
        h.client.patch(
            f"/api/v1/shops/{shop_a['id']}/staff/{staff_profile_id}",
            headers=owner_a_headers,
            json={"commission_rate": "0.4500"},
        ).status_code
        == 200
    )
    assert (
        h.client.patch(
            f"/api/v1/shops/{shop_a['id']}/staff/{staff_profile_id}",
            headers=manager_a_headers,
            json={"commission_rate": "0.9000"},
        ).status_code
        == 403
    )
    mgr_members = h.client.get(
        f"/api/v1/shops/{shop_a['id']}/members", headers=manager_a_headers
    ).json()
    barber_row_for_mgr = next(m for m in mgr_members if m["staff_profile_id"] == staff_profile_id)
    assert barber_row_for_mgr["commission_rate"] is None

    assert (
        h.client.patch(
            f"/api/v1/shops/{shop_a['id']}/staff/{staff_profile_id}",
            headers=barber_headers,
            json={"bio": "10 yil deneyim"},
        ).status_code
        == 200
    )
    assert (
        h.client.patch(
            f"/api/v1/shops/{shop_a['id']}/staff/{staff_profile_id}",
            headers=barber_headers,
            json={"is_bookable": False},
        ).status_code
        == 403
    )

    # Barber leaves Shop B; Owner A cannot leave Shop A
    assert (
        h.client.post(
            f"/api/v1/shops/{shop_b['id']}/memberships/me/leave", headers=barber_headers
        ).status_code
        == 200
    )
    assert (
        h.client.post(
            f"/api/v1/shops/{shop_a['id']}/memberships/me/leave", headers=owner_a_headers
        ).status_code
        == 409
    )

    # Ownership transfer requires MFA step-up
    manager_a_user_id = str(manager_a["user_id"])
    assert (
        h.client.post(
            f"/api/v1/shops/{shop_a['id']}/transfer-ownership",
            headers=owner_a_headers,
            json={"target_user_id": manager_a_user_id},
        ).status_code
        == 403
    )
    owner_a_stepup = _step_up_user(h, str(owner_a["access_token"]))
    transfer = h.client.post(
        f"/api/v1/shops/{shop_a['id']}/transfer-ownership",
        headers=owner_a_stepup,
        json={"target_user_id": manager_a_user_id},
    )
    assert transfer.status_code == 200
    assert transfer.json()["owner_user_id"] == manager_a_user_id

    # New owner (Manager A) closes Shop A with MFA step-up
    manager_a_stepup = _step_up_user(h, str(manager_a["access_token"]))
    closed = h.client.post(
        f"/api/v1/shops/{shop_a['id']}/close",
        headers=manager_a_stepup,
        json={"reason": "Moved location"},
    )
    assert closed.status_code == 200
    assert closed.json()["approval_status"] == "closed"
    assert closed.json()["is_active"] is False


def test_shop_reporting_and_admin_moderation_flow() -> None:
    h = _ShopTestHarness()
    owner = _register_phone_user(h.client, h.sms_sender, "+905553330001", full_name="Owner R")
    reporter = _register_phone_user(h.client, h.sms_sender, "+905553330002", full_name="Customer R")
    admin_headers = _setup_admin_with_mfa(h, "+905553330099")

    owner_headers = _auth_header(str(owner["access_token"]))
    reporter_headers = _auth_header(str(reporter["access_token"]))

    shop = h.client.post(
        "/api/v1/shops",
        headers=owner_headers,
        json={
            "name": "Fake Barber",
            "address_line": "Yanlis Adres 1",
            "city": "Izmir",
            "district": "Konak",
        },
    ).json()
    h.client.post(
        f"/api/v1/admin/shops/{shop['id']}/approval",
        headers=admin_headers,
        json={"approval_status": "approved"},
    )

    rep_res = h.client.post(
        f"/api/v1/shops/{shop['id']}/reports",
        headers=reporter_headers,
        json={"reason": "wrong_address", "details": "Bu adreste dukkan yok."},
    )
    assert rep_res.status_code == 201
    report_id = rep_res.json()["id"]

    # Non-admin cannot view or resolve reports
    assert h.client.get("/api/v1/admin/shop-reports", headers=reporter_headers).status_code == 403

    reports = h.client.get("/api/v1/admin/shop-reports", headers=admin_headers).json()
    assert len(reports) == 1

    resolve = h.client.post(
        f"/api/v1/admin/shop-reports/{report_id}/resolve",
        headers=admin_headers,
        json={
            "decision": "resolved_action_taken",
            "suspend_shop": True,
            "resolution_note": "Confirmed wrong address, shop suspended.",
        },
    )
    assert resolve.status_code == 200
    assert resolve.json()["status"] == "resolved_action_taken"

    # Suspended shop removed from public discovery
    assert h.client.get(f"/api/v1/shops/{shop['id']}").status_code == 404
