"""Phase 16 beta & release gate verification tests."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.core.config import AppEnv, Settings
from app.core.security_middleware import get_global_api_limiter
from app.main import create_app
from tests.identity_test_helpers import create_identity_test_harness


def test_beta_staging_blocks_live_payments_and_placeholder_secrets() -> None:
    strong = "s3cure-non-dev-secret-key-at-least-32-chars!"
    staging_cfg = Settings(
        app_env=AppEnv.STAGING,
        debug=False,
        jwt_secret_key=strong,
        otp_hmac_secret=strong,
        media_signing_secret=strong,
        payments_live_enabled=False,
    )
    assert staging_cfg.payments_live_enabled is False

    with pytest.raises(ValueError, match="payments_live_enabled"):
        Settings(
            app_env=AppEnv.STAGING,
            debug=False,
            jwt_secret_key=strong,
            otp_hmac_secret=strong,
            media_signing_secret=strong,
            payments_live_enabled=True,
            payments_live_approval_token="manual-approval-token-1234",
            payment_webhook_secret=strong,
        )


def test_kvkk_account_deletion_anonymizes_user_and_revokes_session() -> None:
    get_global_api_limiter().reset()
    harness = create_identity_test_harness()
    client = TestClient(harness.app)

    otp_req = client.post(
        "/api/v1/auth/otp/request",
        json={"phone": "+905551112233", "device_id": "beta-device-1", "purpose": "login"},
    )
    assert otp_req.status_code == 200
    challenge_id = otp_req.json()["challenge_id"]
    otp_code = harness.sms_sender.sent_messages[-1].code

    verify_res = client.post(
        "/api/v1/auth/otp/verify",
        json={
            "challenge_id": challenge_id,
            "code": otp_code,
            "device_id": "beta-device-1",
            "device_name": "Beta Android",
            "display_name": "Beta Test Kullanıcı",
        },
    )
    assert verify_res.status_code == 200
    access_token = verify_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {access_token}"}

    del_req = client.post(
        "/api/v1/auth/account/delete-request",
        headers=headers,
        json={"reason": "beta_qa_deletion_check"},
    )
    assert del_req.status_code == 202
    request_id = del_req.json()["request_id"]

    del_confirm = client.post(
        f"/api/v1/auth/account/delete-confirm/{request_id}",
        headers=headers,
    )
    assert del_confirm.status_code == 200
    body = del_confirm.json()
    assert body["status"] == "completed"
    assert body["anonymized_at"] is not None

    # Active session must be revoked immediately after account deletion.
    me_after = client.get("/api/v1/auth/me", headers=headers)
    assert me_after.status_code == 401


def test_rollout_health_and_contract_probes_succeed() -> None:
    get_global_api_limiter().reset()
    client = TestClient(create_app())

    assert client.get("/health").status_code == 200
    assert client.get("/api/v1/meta/contract").status_code == 200
