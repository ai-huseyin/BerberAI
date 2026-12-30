"""Comprehensive Phase 03 Identity, OTP, OIDC, Session, MFA, and Lifecycle tests."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import select

from app.modules.identity.models import (
    OtpChallenge,
    User,
    UserCredential,
    UserIdentity,
    UserSession,
)
from app.modules.identity.oidc import VerifiedOidcClaims
from app.modules.identity.security import (
    compute_pkce_s256,
    generate_totp_code,
    normalize_e164_phone,
)
from tests.identity_test_helpers import IdentityTestHarness, create_identity_test_harness


def _otp_login(
    h: IdentityTestHarness,
    phone: str = "+905551112233",
    device_id: str = "dev-1",
    device_name: str = "iPhone 15",
) -> dict[str, object]:
    req = h.client.post(
        "/api/v1/auth/otp/request",
        json={"phone": phone, "device_id": device_id, "device_name": device_name},
    )
    assert req.status_code == 200, req.text
    challenge_id = req.json()["challenge_id"]
    code = h.sms_sender.sent_messages[-1].code
    ver = h.client.post(
        "/api/v1/auth/otp/verify",
        json={
            "challenge_id": challenge_id,
            "code": code,
            "device_id": device_id,
            "device_name": device_name,
            "display_name": "Ali Barber",
        },
    )
    assert ver.status_code == 200, ver.text
    return dict(ver.json())


def test_e164_phone_normalization() -> None:
    assert normalize_e164_phone("0555 123 45 67") == "+905551234567"
    assert normalize_e164_phone("5551234567") == "+905551234567"
    assert normalize_e164_phone("00905551234567") == "+905551234567"
    assert normalize_e164_phone("+1 (415) 555-0199") == "+14155550199"

    h = create_identity_test_harness()
    bad = h.client.post(
        "/api/v1/auth/otp/request",
        json={"phone": "1234567", "device_id": "dev-1"},
    )
    assert bad.status_code == 422
    assert bad.json()["error"]["code"] == "INVALID_PHONE"


def test_otp_hashed_single_use_attempt_limit_expiry_and_cooldown() -> None:
    h = create_identity_test_harness()

    req = h.client.post(
        "/api/v1/auth/otp/request",
        json={"phone": "05551234567", "device_id": "dev-1"},
    )
    assert req.status_code == 200
    data = req.json()
    assert data["masked_phone"] == "+90555***4567"
    code = h.sms_sender.sent_messages[-1].code

    # Verify OTP is hashed in DB, never stored in plaintext
    with h.session_factory() as db:
        chal = db.scalar(select(OtpChallenge).where(OtpChallenge.id == UUID(data["challenge_id"])))
        assert chal is not None
        assert chal.code_hash != code
        assert code not in chal.code_hash

    # Resend within cooldown window must be rejected
    resend = h.client.post(
        "/api/v1/auth/otp/request",
        json={"phone": "+905551234567", "device_id": "dev-1"},
    )
    assert resend.status_code == 429
    assert resend.json()["error"]["code"] == "OTP_RESEND_COOLDOWN"

    # Wrong attempts up to max_attempts=3
    for _ in range(3):
        bad = h.client.post(
            "/api/v1/auth/otp/verify",
            json={"challenge_id": data["challenge_id"], "code": "000000", "device_id": "dev-1"},
        )
        assert bad.status_code == 401

    locked = h.client.post(
        "/api/v1/auth/otp/verify",
        json={"challenge_id": data["challenge_id"], "code": code, "device_id": "dev-1"},
    )
    assert locked.status_code == 429
    assert locked.json()["error"]["code"] == "OTP_ATTEMPTS_EXCEEDED"

    # Single-use check on a fresh challenge
    req2 = h.client.post(
        "/api/v1/auth/otp/request",
        json={"phone": "+905559998877", "device_id": "dev-2"},
    )
    assert req2.status_code == 200
    c2_id = req2.json()["challenge_id"]
    c2_code = h.sms_sender.sent_messages[-1].code

    ok = h.client.post(
        "/api/v1/auth/otp/verify",
        json={"challenge_id": c2_id, "code": c2_code, "device_id": "dev-2"},
    )
    assert ok.status_code == 200

    reuse = h.client.post(
        "/api/v1/auth/otp/verify",
        json={"challenge_id": c2_id, "code": c2_code, "device_id": "dev-2"},
    )
    assert reuse.status_code == 401
    assert reuse.json()["error"]["code"] == "INVALID_OTP"

    # Expired challenge check
    req3 = h.client.post(
        "/api/v1/auth/otp/request",
        json={"phone": "+905557776655", "device_id": "dev-3"},
    )
    c3_id = req3.json()["challenge_id"]
    c3_code = h.sms_sender.sent_messages[-1].code
    with h.session_factory() as db:
        chal3 = db.scalar(select(OtpChallenge).where(OtpChallenge.id == UUID(c3_id)))
        assert chal3 is not None
        chal3.expires_at = datetime.now(UTC) - timedelta(seconds=10)
        db.commit()

    exp = h.client.post(
        "/api/v1/auth/otp/verify",
        json={"challenge_id": c3_id, "code": c3_code, "device_id": "dev-3"},
    )
    assert exp.status_code == 401
    assert exp.json()["error"]["code"] == "OTP_EXPIRED"


def test_otp_rate_limits_and_sms_abuse_alert() -> None:
    h = create_identity_test_harness()
    h.sms_monitor.set_threshold(3)

    # Different phones/devices from same IP -> triggers SMS abuse alert at 3 and IP rate limit at 10
    for i in range(10):
        resp = h.client.post(
            "/api/v1/auth/otp/request",
            json={"phone": f"+9055500000{i:02d}", "device_id": f"dev-{i}"},
        )
        assert resp.status_code == 200

    assert len(h.sms_monitor.alerts) >= 1
    assert h.sms_monitor.alerts[0].threshold == 3

    blocked_ip = h.client.post(
        "/api/v1/auth/otp/request",
        json={"phone": "+905550000099", "device_id": "dev-99"},
    )
    assert blocked_ip.status_code == 429
    assert blocked_ip.json()["error"]["code"] == "RATE_LIMIT_EXCEEDED"


def test_oidc_pkce_state_nonce_and_safe_linking() -> None:
    h = create_identity_test_harness()
    verifier = "a" * 64
    challenge = compute_pkce_s256(verifier)

    start = h.client.post(
        "/api/v1/auth/oidc/google/start",
        json={"redirect_uri": "barber://auth/callback", "code_challenge": challenge},
    )
    assert start.status_code == 200
    state = start.json()["state"]
    nonce = start.json()["nonce"]

    # Wrong PKCE verifier rejected
    bad_pkce = h.client.post(
        "/api/v1/auth/oidc/google/callback",
        json={
            "state": state,
            "authorization_code": "code-1",
            "code_verifier": "b" * 64,
            "device_id": "dev-oidc",
        },
    )
    assert bad_pkce.status_code == 401
    assert bad_pkce.json()["error"]["code"] == "INVALID_PKCE"

    # Unverified email rejected
    h.oidc_verifier.register_test_code(
        "code-unverified",
        VerifiedOidcClaims(
            provider="google",
            subject="g-sub-1",
            nonce=nonce,
            email="u@example.com",
            email_verified=False,
        ),
    )
    unverified = h.client.post(
        "/api/v1/auth/oidc/google/callback",
        json={
            "state": state,
            "authorization_code": "code-unverified",
            "code_verifier": verifier,
            "device_id": "dev-oidc",
        },
    )
    assert unverified.status_code == 403
    assert unverified.json()["error"]["code"] == "OIDC_EMAIL_UNVERIFIED"

    # Start fresh state for valid Apple OIDC login
    start2 = h.client.post(
        "/api/v1/auth/oidc/apple/start",
        json={"redirect_uri": "barber://auth/callback", "code_challenge": challenge},
    )
    s2 = start2.json()["state"]
    n2 = start2.json()["nonce"]
    h.oidc_verifier.register_test_code(
        "apple-ok",
        VerifiedOidcClaims(
            provider="apple",
            subject="apple-sub-42",
            nonce=n2,
            email="apple@example.com",
            email_verified=True,
            display_name="Apple User",
        ),
    )
    ok = h.client.post(
        "/api/v1/auth/oidc/apple/callback",
        json={
            "state": s2,
            "authorization_code": "apple-ok",
            "code_verifier": verifier,
            "device_id": "dev-apple",
        },
    )
    assert ok.status_code == 200
    assert "access_token" in ok.json()


def test_argon2id_password_and_non_leaky_errors() -> None:
    h = create_identity_test_harness()
    tokens = _otp_login(h, phone="+905552223344", device_id="dev-pw")
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    set_pw = h.client.post(
        "/api/v1/auth/password/set",
        json={"password": "StrongPassword!123"},
        headers=headers,
    )
    assert set_pw.status_code == 204

    with h.session_factory() as db:
        cred = db.scalar(
            select(UserCredential).where(UserCredential.user_id == UUID(str(tokens["user_id"])))
        )
        assert cred is not None
        assert cred.password_hash.startswith("$argon2id$")

    # Wrong password and non-existent phone return identical generic 401 error
    bad_pw = h.client.post(
        "/api/v1/auth/password/login",
        json={"phone": "+905552223344", "password": "WrongPassword!", "device_id": "dev-pw"},
    )
    no_user = h.client.post(
        "/api/v1/auth/password/login",
        json={"phone": "+905559990000", "password": "WrongPassword!", "device_id": "dev-pw"},
    )
    assert bad_pw.status_code == 401
    assert no_user.status_code == 401
    assert bad_pw.json()["error"]["code"] == no_user.json()["error"]["code"]
    assert bad_pw.json()["error"]["code"] == "INVALID_CREDENTIALS"
    assert bad_pw.json()["error"]["message"] == no_user.json()["error"]["message"]

    good_pw = h.client.post(
        "/api/v1/auth/password/login",
        json={"phone": "+905552223344", "password": "StrongPassword!123", "device_id": "dev-pw2"},
    )
    assert good_pw.status_code == 200


def test_refresh_rotation_reuse_detection_and_session_revocation() -> None:
    h = create_identity_test_harness()
    t1 = _otp_login(h, phone="+905553334455", device_id="dev-a", device_name="Phone A")
    old_refresh = str(t1["refresh_token"])

    # Rotate once -> succeeds
    r1 = h.client.post("/api/v1/auth/token/refresh", json={"refresh_token": old_refresh})
    assert r1.status_code == 200
    new_refresh = str(r1.json()["refresh_token"])
    new_access = str(r1.json()["access_token"])
    assert new_refresh != old_refresh

    # Reuse old refresh token -> triggers family revocation
    reuse = h.client.post("/api/v1/auth/token/refresh", json={"refresh_token": old_refresh})
    assert reuse.status_code == 401
    assert reuse.json()["error"]["code"] == "TOKEN_REUSE_DETECTED"

    # Even the new refresh token in that family is now revoked
    after_reuse = h.client.post("/api/v1/auth/token/refresh", json={"refresh_token": new_refresh})
    assert after_reuse.status_code == 401

    # Access token tied to revoked session is also rejected
    me = h.client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {new_access}"})
    assert me.status_code == 401
    assert me.json()["error"]["code"] == "SESSION_REVOKED"

    # Multi-device session listing and logout-all
    s_a = _otp_login(h, phone="+905553334455", device_id="dev-a", device_name="Phone A")
    s_b = _otp_login(h, phone="+905553334455", device_id="dev-b", device_name="Phone B")
    sessions = h.client.get(
        "/api/v1/auth/sessions",
        headers={"Authorization": f"Bearer {s_a['access_token']}"},
    )
    assert sessions.status_code == 200
    assert len(sessions.json()) >= 2

    logout_all = h.client.post(
        "/api/v1/auth/logout-all",
        headers={"Authorization": f"Bearer {s_a['access_token']}"},
    )
    assert logout_all.status_code == 204
    me_b = h.client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {s_b['access_token']}"}
    )
    assert me_b.status_code == 401


def test_mfa_enrollment_and_step_up_flow() -> None:
    h = create_identity_test_harness()
    tokens = _otp_login(h, phone="+905554445566", device_id="dev-mfa")
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    enroll = h.client.post("/api/v1/auth/mfa/enroll", headers=headers)
    assert enroll.status_code == 200
    secret = enroll.json()["totp_secret"]
    assert len(enroll.json()["recovery_codes"]) == 8

    code = generate_totp_code(secret)
    verify = h.client.post("/api/v1/auth/mfa/verify", json={"code": code}, headers=headers)
    assert verify.status_code == 200
    assert "access_token" in verify.json()
    assert verify.json()["mfa_verified_at"] is not None


def test_account_recovery_phone_change_and_kvkk_deletion() -> None:
    h = create_identity_test_harness()
    tokens = _otp_login(h, phone="+905556667788", device_id="dev-life")
    user_id = UUID(str(tokens["user_id"]))
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    # Phone change
    pc_req = h.client.post(
        "/api/v1/auth/phone/change/request",
        json={"new_phone": "+905556667799", "device_id": "dev-life"},
        headers=headers,
    )
    assert pc_req.status_code == 200
    pc_code = h.sms_sender.sent_messages[-1].code
    pc_conf = h.client.post(
        "/api/v1/auth/phone/change/confirm",
        json={"challenge_id": pc_req.json()["challenge_id"], "code": pc_code},
        headers=headers,
    )
    assert pc_conf.status_code == 200
    assert pc_conf.json()["masked_phone"] == "+90555***7799"

    # Account recovery (non-existent phone still returns accepted=True)
    rec_unknown = h.client.post(
        "/api/v1/auth/recovery/request",
        json={"phone": "+905550009999", "device_id": "dev-rec"},
    )
    assert rec_unknown.status_code == 200
    assert rec_unknown.json()["accepted"] is True
    assert rec_unknown.json()["challenge_id"] is None

    rec_req = h.client.post(
        "/api/v1/auth/recovery/request",
        json={"phone": "+905556667799", "device_id": "dev-rec"},
    )
    assert rec_req.status_code == 200
    rec_code = h.sms_sender.sent_messages[-1].code
    rec_conf = h.client.post(
        "/api/v1/auth/recovery/confirm",
        json={
            "challenge_id": rec_req.json()["challenge_id"],
            "code": rec_code,
            "new_password": "RecoveredPassword!1",
            "device_id": "dev-rec",
        },
    )
    assert rec_conf.status_code == 200
    rec_headers = {"Authorization": f"Bearer {rec_conf.json()['access_token']}"}

    # Old session was revoked on recovery
    old_me = h.client.get("/api/v1/auth/me", headers=headers)
    assert old_me.status_code == 401

    # KVKK account deletion & anonymization
    del_req = h.client.post(
        "/api/v1/auth/account/delete-request",
        json={"reason": "No longer needed"},
        headers=rec_headers,
    )
    assert del_req.status_code == 202
    req_id = del_req.json()["request_id"]

    del_conf = h.client.post(
        f"/api/v1/auth/account/delete-confirm/{req_id}",
        headers=rec_headers,
    )
    assert del_conf.status_code == 200
    assert del_conf.json()["status"] == "completed"
    assert del_conf.json()["anonymized_at"] is not None

    with h.session_factory() as db:
        user = db.scalar(select(User).where(User.id == user_id))
        assert user is not None
        assert user.is_anonymized is True
        assert user.status == "deleted"
        assert user.display_name.startswith("Deleted User")
        identities = db.scalars(select(UserIdentity).where(UserIdentity.user_id == user_id)).all()
        assert identities == []
        active_sessions = db.scalars(
            select(UserSession).where(
                UserSession.user_id == user_id, UserSession.revoked_at.is_(None)
            )
        ).all()
        assert active_sessions == []


def test_email_register_and_login_with_roles() -> None:
    h = create_identity_test_harness()

    reg_customer = h.client.post(
        "/api/v1/auth/register",
        json={
            "email": "musteri@example.com",
            "password": "StrongPassword!123",
            "display_name": "Emre Yılmaz",
            "role": "customer",
            "device_id": "web-cust-1",
        },
    )
    assert reg_customer.status_code == 201
    cust_tokens = reg_customer.json()
    assert "access_token" in cust_tokens

    me_cust = h.client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {cust_tokens['access_token']}"},
    )
    assert me_cust.status_code == 200
    assert "customer" in me_cust.json()["platform_roles"]

    reg_barber = h.client.post(
        "/api/v1/auth/register",
        json={
            "email": "berber@example.com",
            "password": "StrongPassword!123",
            "display_name": "Kemal Usta",
            "role": "barber",
            "device_id": "web-barber-1",
        },
    )
    assert reg_barber.status_code == 201
    barber_tokens = reg_barber.json()

    me_barber = h.client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {barber_tokens['access_token']}"},
    )
    assert me_barber.status_code == 200
    assert "barber" in me_barber.json()["platform_roles"]

    dup = h.client.post(
        "/api/v1/auth/register",
        json={
            "email": "MUSTERI@example.com",
            "password": "StrongPassword!123",
            "display_name": "Duplicate",
            "role": "customer",
        },
    )
    assert dup.status_code == 409
    assert dup.json()["error"]["code"] == "EMAIL_ALREADY_REGISTERED"

    bad_login = h.client.post(
        "/api/v1/auth/login",
        json={"email": "berber@example.com", "password": "WrongPassword!"},
    )
    assert bad_login.status_code == 401
    assert bad_login.json()["error"]["code"] == "INVALID_CREDENTIALS"

    ok_login = h.client.post(
        "/api/v1/auth/login",
        json={"email": "BERBER@example.com", "password": "StrongPassword!123"},
    )
    assert ok_login.status_code == 200
    assert "access_token" in ok_login.json()


def test_cors_allows_netlify_origin() -> None:
    h = create_identity_test_harness()
    resp = h.client.options(
        "/api/v1/auth/login",
        headers={
            "Origin": "https://verdant-dieffenbachia-b26dc9.netlify.app",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert resp.status_code in (200, 204)
    allow_origin = resp.headers.get("access-control-allow-origin")
    assert allow_origin in (
        "*",
        "https://verdant-dieffenbachia-b26dc9.netlify.app",
    )
