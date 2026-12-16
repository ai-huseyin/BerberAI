"""Phase 01 engineering foundation tests."""

import pytest
from fastapi.testclient import TestClient

from app.core.config import AppEnv, Settings
from app.main import create_app
from scripts.seed_synthetic import build_synthetic_dataset


def test_health_and_ready_endpoints() -> None:
    """System health and readiness endpoints respond with status 200."""
    client = TestClient(create_app())

    health_resp = client.get("/health")
    assert health_resp.status_code == 200
    assert health_resp.json()["status"] == "ok"

    ready_resp = client.get("/ready")
    assert ready_resp.status_code == 200
    assert ready_resp.json()["status"] == "ready"


def test_non_dev_environments_reject_default_secrets() -> None:
    """Staging and production reject placeholder or short secrets."""
    with pytest.raises(ValueError, match="non-placeholder secret"):
        Settings(app_env=AppEnv.PRODUCTION)

    with pytest.raises(ValueError, match="non-placeholder secret"):
        Settings(app_env=AppEnv.STAGING, jwt_secret_key="short", otp_hmac_secret="short")


def test_non_dev_environments_reject_debug_mode() -> None:
    """Staging and production forbid debug=True."""
    strong_secret = "a" * 32
    with pytest.raises(ValueError, match="DEBUG must be false"):
        Settings(
            app_env=AppEnv.PRODUCTION,
            debug=True,
            jwt_secret_key=strong_secret,
            otp_hmac_secret=strong_secret,
        )


def test_non_dev_environments_accept_strong_secrets() -> None:
    """Staging and production boot when strong secrets are provided."""
    strong_secret = "x" * 32
    settings = Settings(
        app_env=AppEnv.STAGING,
        debug=False,
        jwt_secret_key=strong_secret,
        otp_hmac_secret=strong_secret,
        media_signing_secret=strong_secret,
    )
    assert settings.app_env == AppEnv.STAGING


def test_synthetic_seed_uses_reserved_test_phones() -> None:
    """Synthetic seed data never uses real phone numbers."""
    dataset = build_synthetic_dataset()
    assert len(dataset["shops"]) >= 2
    assert len(dataset["users"]) >= 3
    for user in dataset["users"]:
        assert user["phone_e164"].startswith("+905550000")
