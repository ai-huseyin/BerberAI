"""Tests for Phase 13 AI Style Assistant catalogue, privacy enforcement, and quality metrics."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import create_app
from app.modules.style_assistant.service import clear_feedback_store
from tests.identity_test_helpers import IdentityTestHarness, create_identity_test_harness


def _register_otp_user(harness: IdentityTestHarness) -> str:
    phone = "+905551112233"
    req_res = harness.client.post(
        "/api/v1/auth/otp/request",
        json={"phone": phone, "device_id": "style-dev-1", "device_name": "Test Phone"},
    )
    assert req_res.status_code == 200
    challenge_id = req_res.json()["challenge_id"]
    code = harness.sms_sender.sent_messages[-1].code
    verify_res = harness.client.post(
        "/api/v1/auth/otp/verify",
        json={
            "challenge_id": challenge_id,
            "code": code,
            "device_id": "style-dev-1",
            "device_name": "Test Phone",
            "display_name": "Style Tester",
        },
    )
    assert verify_res.status_code == 200
    return str(verify_res.json()["access_token"])


def test_style_catalogue_covers_diverse_textures_and_privacy_notice() -> None:
    client = TestClient(create_app())
    res = client.get("/api/v1/style-assistant/catalogue")
    assert res.status_code == 200
    body = res.json()

    assert body["total"] >= 8
    notice = body["privacy_notice"]
    assert notice["server_photo_retention_seconds"] == 0
    assert notice["face_recognition_enabled"] is False
    assert notice["sensitive_attribute_inference_enabled"] is False
    assert "kesin uygunluk" in notice["disclaimer"].lower()

    textures_covered = {
        texture for item in body["items"] for texture in item["suitable_hair_textures"]
    }
    assert textures_covered == {"straight", "wavy", "curly", "coily"}


def test_manual_recommendations_reject_photo_or_biometric_fields() -> None:
    client = TestClient(create_app())

    # Valid manual recommendation
    ok_res = client.post(
        "/api/v1/style-assistant/recommendations",
        json={
            "face_shape": "oval",
            "hair_texture": "curly",
            "preferred_length": "medium",
            "maintenance_level": "medium",
            "limit": 3,
        },
    )
    assert ok_res.status_code == 200
    ok_body = ok_res.json()
    assert ok_body["input_mode"] == "manual"
    assert len(ok_body["recommendations"]) == 3
    assert (
        ok_body["recommendations"][0]["match_score"] >= ok_body["recommendations"][1]["match_score"]
    )
    assert "curly" in ok_body["recommendations"][0]["style"]["suitable_hair_textures"]

    # Extra fields like photo_base64 or face_embedding must be rejected (privacy by design)
    rejected_res = client.post(
        "/api/v1/style-assistant/recommendations",
        json={
            "face_shape": "oval",
            "photo_base64": "data:image/jpeg;base64,AAA",
            "face_embedding": [0.1, 0.2, 0.3],
        },
    )
    assert rejected_res.status_code == 422


def test_style_feedback_and_aggregate_quality_metrics() -> None:
    clear_feedback_store()
    harness = create_identity_test_harness()
    access_token = _register_otp_user(harness)
    headers = {"Authorization": f"Bearer {access_token}"}

    # Unauthenticated feedback must be rejected
    unauth_res = harness.client.post(
        "/api/v1/style-assistant/feedback",
        json={
            "style_code": "taper_fade_textured",
            "input_mode": "manual",
            "helpful": True,
        },
    )
    assert unauth_res.status_code == 401

    # Record helpful on-device feedback + non-helpful lighting issue feedback
    r1 = harness.client.post(
        "/api/v1/style-assistant/feedback",
        headers=headers,
        json={
            "style_code": "curly_top_undercut",
            "input_mode": "on_device",
            "helpful": True,
            "issue_category": "none",
            "hair_texture": "curly",
            "lighting_condition": "normal",
            "on_device_latency_ms": 42,
        },
    )
    assert r1.status_code == 201
    assert r1.json()["recorded"] is True

    r2 = harness.client.post(
        "/api/v1/style-assistant/feedback",
        headers=headers,
        json={
            "style_code": "taper_fade_textured",
            "input_mode": "on_device",
            "helpful": False,
            "issue_category": "lighting_issue",
            "hair_texture": "coily",
            "lighting_condition": "low",
            "on_device_latency_ms": 68,
        },
    )
    assert r2.status_code == 201

    # Sensitive attribute fields must be rejected
    r_sensitive = harness.client.post(
        "/api/v1/style-assistant/feedback",
        headers=headers,
        json={
            "style_code": "taper_fade_textured",
            "input_mode": "manual",
            "helpful": True,
            "ethnicity": "should_be_rejected",
        },
    )
    assert r_sensitive.status_code == 422

    metrics_res = harness.client.get("/api/v1/style-assistant/quality-metrics")
    assert metrics_res.status_code == 200
    metrics = metrics_res.json()
    assert metrics["total_feedback_count"] == 2
    assert metrics["helpful_count"] == 1
    assert metrics["helpful_rate"] == 0.5
    assert metrics["by_issue_category"] == {"lighting_issue": 1}
    assert metrics["by_hair_texture_total"] == {"curly": 1, "coily": 1}
    assert metrics["avg_on_device_latency_ms"] == 55.0
