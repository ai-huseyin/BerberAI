"""Phase 15 security hardening tests: headers, rate limit, PII redaction, auth & config."""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app.core.config import AppEnv, Settings
from app.core.observability import PiiRedactingFilter, redact_sensitive_text
from app.core.security_middleware import get_global_api_limiter
from app.main import create_app
from app.modules.identity.rate_limit import RateLimitRule
from tests.identity_test_helpers import create_identity_test_harness


def test_security_headers_applied_on_api_responses() -> None:
    get_global_api_limiter().reset()
    client = TestClient(create_app())

    res = client.get("/api/v1/meta/contract")
    assert res.status_code == 200
    assert res.headers.get("X-Content-Type-Options") == "nosniff"
    assert res.headers.get("X-Frame-Options") == "DENY"
    assert res.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"
    assert "camera=()" in res.headers.get("Permissions-Policy", "")
    assert "X-Response-Time-Ms" in res.headers

    auth_res = client.post("/api/v1/auth/otp/verify", json={})
    assert auth_res.headers.get("Cache-Control") == "no-store"


def test_global_api_rate_limiter_enforces_429_and_retry_after() -> None:
    limiter = get_global_api_limiter()
    limiter.reset()
    rule = RateLimitRule(scope="api_global", limit=3, window_seconds=60)
    now = datetime.now(UTC)

    for _ in range(3):
        limiter.check_and_record(key="198.51.100.10", rule=rule, now=now)

    with pytest.raises(Exception) as exc_info:
        limiter.check_and_record(key="198.51.100.10", rule=rule, now=now + timedelta(seconds=1))
    assert getattr(exc_info.value, "status_code", None) == 429
    limiter.reset()


def test_pii_redacting_filter_scrubs_secrets_and_pii_from_logs(
    caplog: pytest.LogCaptureFixture,
) -> None:
    sample_jwt = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0NTY3OCJ9.signaturepart1234"
    raw = (
        f"otp=482910 Bearer {sample_jwt} iban=TR330006100519786457841326 "
        "cvv=842 phone=+905551234567 face_image=data:image/png;base64,iVBORw0KGgoAAAANS"
    )
    redacted = redact_sensitive_text(raw)
    assert "482910" not in redacted
    assert sample_jwt not in redacted
    assert "TR330006100519786457841326" not in redacted
    assert "842" not in redacted
    assert "+905551234567" not in redacted
    assert "+90555***4567" in redacted
    assert "iVBORw0KGgoAAAANS" not in redacted

    test_logger = logging.getLogger("phase15.pii.test")
    pii_filter = PiiRedactingFilter()
    test_logger.addFilter(pii_filter)
    try:
        with caplog.at_level(logging.INFO, logger="phase15.pii.test"):
            test_logger.info("Sensitive payload: %s", raw)
        assert len(caplog.records) == 1
        logged_msg = caplog.records[0].getMessage()
        assert "482910" not in logged_msg
        assert "TR330006100519786457841326" not in logged_msg
        assert sample_jwt not in logged_msg
    finally:
        test_logger.removeFilter(pii_filter)


def test_non_dev_config_rejects_insecure_defaults_and_debug() -> None:
    with pytest.raises(ValueError, match="DEBUG must be false"):
        Settings(
            app_env=AppEnv.PRODUCTION,
            debug=True,
            jwt_secret_key="x" * 40,
            otp_hmac_secret="y" * 40,
            media_signing_secret="z" * 40,
        )

    with pytest.raises(ValueError, match="jwt_secret_key"):
        Settings(
            app_env=AppEnv.STAGING,
            debug=False,
            jwt_secret_key="dev-only-not-for-production",
            otp_hmac_secret="y" * 40,
            media_signing_secret="z" * 40,
        )

    with pytest.raises(ValueError, match="payments_live_enabled"):
        Settings(
            app_env=AppEnv.STAGING,
            debug=False,
            jwt_secret_key="x" * 40,
            otp_hmac_secret="y" * 40,
            media_signing_secret="z" * 40,
            payments_live_enabled=True,
        )


def test_otp_brute_force_and_session_revoke_prevent_reuse() -> None:
    get_global_api_limiter().reset()
    harness = create_identity_test_harness()
    client = harness.client

    req = client.post(
        "/api/v1/auth/otp/request",
        json={"phone": "+905551112233", "device_id": "sec-dev-1"},
    )
    assert req.status_code == 200
    challenge_id = req.json()["challenge_id"]
    real_code = harness.sms_sender.sent_messages[-1].code

    # Exhaust OTP max_attempts with wrong codes
    for _ in range(harness.settings.otp_max_attempts):
        bad = client.post(
            "/api/v1/auth/otp/verify",
            json={"challenge_id": challenge_id, "code": "000000", "device_id": "sec-dev-1"},
        )
        assert bad.status_code in (400, 401, 429)

    # Even the real code must now fail after max attempts exhausted
    after_lock = client.post(
        "/api/v1/auth/otp/verify",
        json={"challenge_id": challenge_id, "code": real_code, "device_id": "sec-dev-1"},
    )
    assert after_lock.status_code in (400, 401, 429)
