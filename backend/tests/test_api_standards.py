"""Tests for API standards, error envelope, correlation ID, and OpenAPI contract."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

from fastapi.testclient import TestClient

from app.core.api_standards import CORRELATION_ID_HEADER, MoneyAmount
from app.main import create_app
from scripts.export_openapi import build_openapi_document


def test_correlation_id_generated_and_echoed() -> None:
    client = TestClient(create_app())

    res_auto = client.get("/health")
    assert res_auto.status_code == 200
    assert CORRELATION_ID_HEADER in res_auto.headers
    assert len(res_auto.headers[CORRELATION_ID_HEADER]) >= 16

    custom_cid = "req-phase02-test-123"
    res_echo = client.get("/health", headers={CORRELATION_ID_HEADER: custom_cid})
    assert res_echo.status_code == 200
    assert res_echo.headers[CORRELATION_ID_HEADER] == custom_cid


def test_standard_error_envelope_on_404_and_validation_error() -> None:
    client = TestClient(create_app())

    res_404 = client.get("/api/v1/does-not-exist", headers={CORRELATION_ID_HEADER: "cid-404"})
    assert res_404.status_code == 404
    body_404 = res_404.json()
    assert body_404["error"]["code"] == "NOT_FOUND"
    assert body_404["meta"]["request_id"] == "cid-404"
    assert "timestamp" in body_404["meta"]

    # Missing Idempotency-Key and invalid body -> 422 VALIDATION_ERROR envelope
    res_422 = client.post(
        "/api/v1/bookings",
        json={"shop_id": "not-a-uuid"},
        headers={CORRELATION_ID_HEADER: "cid-422"},
    )
    assert res_422.status_code == 422
    body_422 = res_422.json()
    assert body_422["error"]["code"] == "VALIDATION_ERROR"
    assert body_422["meta"]["request_id"] == "cid-422"
    assert len(body_422["error"]["details"]) >= 1


def test_app_api_error_envelope_for_contract_placeholder() -> None:
    client = TestClient(create_app())
    res = client.post(
        "/api/v1/bookings",
        json={
            "shop_id": "00000000-0000-0000-0000-000000000001",
            "service_ids": ["00000000-0000-0000-0000-000000000002"],
            "start_at": "2026-12-20T10:00:00Z",
        },
        headers={CORRELATION_ID_HEADER: "cid-501", "Idempotency-Key": "test-key-1"},
    )
    assert res.status_code == 501
    body = res.json()
    assert body["error"]["code"] == "NOT_IMPLEMENTED"
    assert body["meta"]["request_id"] == "cid-501"


def test_contract_metadata_and_money_serialization() -> None:
    client = TestClient(create_app())
    res = client.get("/api/v1/meta/contract")
    assert res.status_code == 200
    data = res.json()
    assert data["api_version"] == "v1"
    assert "pending" in data["booking_states"]
    assert "captured" in data["payment_states"]

    money = MoneyAmount(amount=Decimal("150.50"), currency="TRY")
    assert money.model_dump(mode="json") == {"amount": "150.50", "currency": "TRY"}


def test_openapi_snapshot_is_up_to_date() -> None:
    repo_root = Path(__file__).resolve().parents[2]
    snapshot_path = repo_root / "docs" / "architecture" / "openapi.json"
    assert snapshot_path.exists(), "docs/architecture/openapi.json must be generated"
    assert snapshot_path.read_text(encoding="utf-8") == build_openapi_document()
