"""Tests for Phase 14 AR Hair Try-On assets, device matrix, privacy & telemetry."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import create_app
from app.modules.ar_try_on.service import clear_telemetry_store
from app.modules.style_assistant.catalogue import STYLE_CATALOGUE
from tests.identity_test_helpers import IdentityTestHarness, create_identity_test_harness


def _register_otp_user(harness: IdentityTestHarness) -> str:
    phone = "+905559998877"
    req_res = harness.client.post(
        "/api/v1/auth/otp/request",
        json={"phone": phone, "device_id": "ar-dev-1", "device_name": "AR Test Phone"},
    )
    assert req_res.status_code == 200
    challenge_id = req_res.json()["challenge_id"]
    code = harness.sms_sender.sent_messages[-1].code
    verify_res = harness.client.post(
        "/api/v1/auth/otp/verify",
        json={
            "challenge_id": challenge_id,
            "code": code,
            "device_id": "ar-dev-1",
            "device_name": "AR Test Phone",
            "display_name": "AR Tester",
        },
    )
    assert verify_res.status_code == 200
    return str(verify_res.json()["access_token"])


def test_ar_assets_linked_to_catalogue_and_licenses_verified() -> None:
    client = TestClient(create_app())
    res = client.get("/api/v1/ar-try-on/assets")
    assert res.status_code == 200
    body = res.json()

    assert body["all_licenses_verified"] is True
    assert body["total"] == len(STYLE_CATALOGUE)
    catalogue_codes = {item.style_code for item in STYLE_CATALOGUE}
    asset_codes = {asset["style_code"] for asset in body["assets"]}
    assert asset_codes == catalogue_codes

    for asset in body["assets"]:
        assert asset["commercial_use_allowed"] is True
        assert asset["license_verified"] is True

    privacy = body["privacy_notice"]
    assert privacy["default_camera_storage_enabled"] is False
    assert privacy["server_upload_enabled"] is False
    assert privacy["explicit_save_confirmation_required"] is True
    assert privacy["face_recognition_enabled"] is False
    assert privacy["identity_extraction_enabled"] is False
    assert privacy["biometric_retention_seconds"] == 0


def test_supported_device_matrix_contains_ios_and_android_tiers() -> None:
    client = TestClient(create_app())
    res = client.get("/api/v1/ar-try-on/device-matrix")
    assert res.status_code == 200
    tiers = res.json()["tiers"]
    tier_ids = {t["tier_id"] for t in tiers}
    expected_tiers = {
        "tier_a_ios",
        "tier_a_android",
        "tier_b_android_legacy",
        "tier_b_ios_legacy",
    }
    assert expected_tiers <= tier_ids


def test_compatibility_fallbacks_for_runtime_and_device_conditions() -> None:
    client = TestClient(create_app())

    # 1. Eligible flagship iOS device
    ok_res = client.post(
        "/api/v1/ar-try-on/compatibility",
        json={
            "platform": "ios",
            "os_major_version": 17,
            "ram_gb": 6.0,
            "has_camera_permission": True,
            "thermal_state": "nominal",
            "battery_percent": 80,
            "measured_fps": 30.0,
            "camera_latency_ms": 28,
            "lighting_score": 0.85,
        },
    )
    assert ok_res.status_code == 200
    assert ok_res.json()["live_ar_allowed"] is True
    assert ok_res.json()["recommended_mode"] == "live_ar"

    # 2. Permission denied
    perm_res = client.post(
        "/api/v1/ar-try-on/compatibility",
        json={
            "platform": "android",
            "os_major_version": 13,
            "ram_gb": 8.0,
            "has_camera_permission": False,
        },
    )
    assert perm_res.status_code == 200
    assert perm_res.json()["live_ar_allowed"] is False
    assert perm_res.json()["fallback_reason"] == "permission_denied"

    # 3. Unsupported legacy Android device
    legacy_res = client.post(
        "/api/v1/ar-try-on/compatibility",
        json={
            "platform": "android",
            "os_major_version": 8,
            "ram_gb": 2.0,
            "has_camera_permission": True,
        },
    )
    assert legacy_res.status_code == 200
    assert legacy_res.json()["fallback_reason"] == "unsupported_device"

    # 4. Thermal throttling
    thermal_res = client.post(
        "/api/v1/ar-try-on/compatibility",
        json={
            "platform": "ios",
            "os_major_version": 17,
            "ram_gb": 6.0,
            "has_camera_permission": True,
            "thermal_state": "serious",
        },
    )
    assert thermal_res.status_code == 200
    assert thermal_res.json()["fallback_reason"] == "thermal_throttling"

    # 5. Low battery (not charging)
    battery_res = client.post(
        "/api/v1/ar-try-on/compatibility",
        json={
            "platform": "android",
            "os_major_version": 13,
            "ram_gb": 6.0,
            "has_camera_permission": True,
            "battery_percent": 10,
            "is_charging": False,
        },
    )
    assert battery_res.status_code == 200
    assert battery_res.json()["fallback_reason"] == "low_battery"

    # 6. Low FPS, high latency, poor lighting
    cases: list[tuple[dict[str, object], str]] = [
        ({"measured_fps": 12.0}, "low_fps"),
        ({"camera_latency_ms": 110}, "high_camera_latency"),
        ({"lighting_score": 0.15}, "poor_lighting"),
    ]
    for overrides, expected_reason in cases:
        payload: dict[str, object] = {
            "platform": "android",
            "os_major_version": 13,
            "ram_gb": 6.0,
            "has_camera_permission": True,
            **overrides,
        }
        res = client.post("/api/v1/ar-try-on/compatibility", json=payload)
        assert res.status_code == 200
        assert res.json()["fallback_reason"] == expected_reason


def test_compatibility_and_telemetry_reject_extra_photo_or_biometric_fields() -> None:
    harness = create_identity_test_harness()
    token = _register_otp_user(harness)

    comp_res = harness.client.post(
        "/api/v1/ar-try-on/compatibility",
        json={
            "platform": "ios",
            "os_major_version": 17,
            "ram_gb": 6.0,
            "has_camera_permission": True,
            "face_embedding": [0.1, 0.2],
        },
    )
    assert comp_res.status_code == 422

    tel_res = harness.client.post(
        "/api/v1/ar-try-on/telemetry",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "style_code": "french_crop",
            "mode": "live_ar",
            "fps": 28.0,
            "camera_latency_ms": 34,
            "camera_frame_base64": "ZmFrZQ==",
        },
    )
    assert tel_res.status_code == 422


def test_telemetry_and_performance_report_aggregation() -> None:
    clear_telemetry_store()
    harness = create_identity_test_harness()
    token = _register_otp_user(harness)

    r1 = harness.client.post(
        "/api/v1/ar-try-on/telemetry",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "style_code": "taper_fade_textured",
            "mode": "live_ar",
            "fallback_reason": "none",
            "fps": 30.0,
            "camera_latency_ms": 30,
            "battery_drain_percent_per_min": 0.4,
            "lighting_condition": "normal",
            "had_glasses": True,
            "had_headwear": False,
        },
    )
    assert r1.status_code == 201

    r2 = harness.client.post(
        "/api/v1/ar-try-on/telemetry",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "style_code": "french_crop",
            "mode": "static_2d",
            "fallback_reason": "poor_lighting",
            "fps": 14.0,
            "camera_latency_ms": 70,
            "battery_drain_percent_per_min": 0.2,
            "lighting_condition": "low",
            "had_glasses": False,
            "had_headwear": True,
        },
    )
    assert r2.status_code == 201

    report_res = harness.client.get("/api/v1/ar-try-on/performance-report")
    assert report_res.status_code == 200
    report = report_res.json()
    assert report["total_sessions"] == 2
    assert report["live_ar_sessions"] == 1
    assert report["fallback_sessions"] == 1
    assert report["avg_fps"] == 22.0
    assert report["avg_camera_latency_ms"] == 50.0
    assert report["fallback_breakdown"]["poor_lighting"] == 1
