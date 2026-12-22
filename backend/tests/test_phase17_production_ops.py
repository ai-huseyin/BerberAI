"""Phase 17 tests: ops telemetry, feature flag kill-switches, synthetic & reconciliation."""

from __future__ import annotations

from collections.abc import Generator
from datetime import UTC, datetime, timedelta
from typing import Any, cast
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Table, create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.db.models  # noqa: F401
from app.core.config import get_settings
from app.core.feature_flags import get_feature_flag_registry
from app.core.observability import get_metrics_registry
from app.db.base import Base
from app.db.session import get_db_session
from app.main import app as fastapi_app
from app.modules.admin.models import (
    AuditLog,
    ReconciliationDiscrepancy,
    ReconciliationRun,
)
from app.modules.identity.models import MfaEnrollment, PlatformRole, User, UserSession
from app.modules.identity.security import create_access_token
from app.modules.payments.models import LedgerEntry, Payment, Payout, Refund
from scripts.reconciliation_check import run_reconciliation_audit
from scripts.synthetic_health_check import run_synthetic_checks
from tests.identity_test_helpers import IDENTITY_TEST_TABLES

PHASE17_TEST_TABLES: list[Any] = [
    *IDENTITY_TEST_TABLES,
    Payment.__table__,
    Refund.__table__,
    Payout.__table__,
    LedgerEntry.__table__,
    AuditLog.__table__,
    ReconciliationRun.__table__,
    ReconciliationDiscrepancy.__table__,
]


@pytest.fixture()
def ops_client() -> Generator[tuple[TestClient, sessionmaker[Session]], None, None]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    Base.metadata.create_all(engine, tables=cast(list[Table], PHASE17_TEST_TABLES))
    session_local = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    def _override_db() -> Generator[Session, None, None]:
        with session_local() as session:
            yield session

    fastapi_app.dependency_overrides[get_db_session] = _override_db
    get_feature_flag_registry().clear_overrides()
    get_metrics_registry().reset()
    try:
        with TestClient(fastapi_app) as client:
            yield client, session_local
    finally:
        fastapi_app.dependency_overrides.clear()
        get_feature_flag_registry().clear_overrides()
        get_metrics_registry().reset()
        Base.metadata.drop_all(engine, tables=cast(list[Table], PHASE17_TEST_TABLES))


def _create_user_with_token(
    session: Session,
    *,
    display_name: str,
    role: str | None = None,
    with_mfa: bool = False,
    mfa_verified_at: datetime | None = None,
) -> dict[str, str]:
    user = User(display_name=display_name, status="active")
    session.add(user)
    session.flush()
    if role is not None:
        session.add(PlatformRole(user_id=user.id, role=role))
    if with_mfa:
        session.add(
            MfaEnrollment(
                user_id=user.id,
                totp_secret="JBSWY3DPEHPK3PXP",
                is_active=True,
                recovery_codes_hashes="[]",
            )
        )
    sess = UserSession(
        user_id=user.id,
        device_id=f"dev-{user.id}",
        device_name="ops-test-device",
        ip_hash="0" * 64,
        user_agent="pytest-ops-client",
        token_family_id=uuid4(),
        refresh_token_hash=f"hash-{user.id}",
        mfa_verified_at=mfa_verified_at,
        expires_at=datetime.now(UTC) + timedelta(days=7),
    )
    session.add(sess)
    session.commit()
    settings = get_settings()
    token = create_access_token(
        user_id=user.id,
        session_id=sess.id,
        secret=settings.jwt_secret_key,
        ttl_minutes=settings.access_token_ttl_minutes,
        mfa_verified_at=mfa_verified_at,
    )
    return {"Authorization": f"Bearer {token}"}


def test_feature_flag_kill_switch_disables_and_restores_endpoints(
    ops_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, _ = ops_client
    flags = get_feature_flag_registry()

    assert client.get("/api/v1/style-assistant/catalogue").status_code == 200
    assert client.get("/api/v1/ar-try-on/assets").status_code == 200

    flags.set_override("ai_style_assistant", False)
    resp_style = client.get("/api/v1/style-assistant/catalogue")
    assert resp_style.status_code == 503
    assert resp_style.json()["error"]["code"] == "FEATURE_DISABLED"

    flags.set_override("ar_try_on", False)
    resp_ar = client.get("/api/v1/ar-try-on/assets")
    assert resp_ar.status_code == 503
    assert resp_ar.json()["error"]["code"] == "FEATURE_DISABLED"

    flags.clear_overrides()
    assert client.get("/api/v1/style-assistant/catalogue").status_code == 200
    assert client.get("/api/v1/ar-try-on/assets").status_code == 200


def test_ops_telemetry_and_admin_flag_toggle_rbac(
    ops_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_local = ops_client
    metrics = get_metrics_registry()
    metrics.record_domain_event("booking_created", 10)
    metrics.record_domain_event("booking_conflict", 1)
    metrics.record_domain_event("payment_success", 9)
    metrics.record_domain_event("payment_failure", 1)
    metrics.record_webhook_lag(42.5)
    metrics.set_queue_lag_seconds(1.25)

    with session_local() as session:
        customer_headers = _create_user_with_token(session, display_name="Customer")
        no_step_up_headers = _create_user_with_token(
            session,
            display_name="Ops Admin",
            role="platform_admin",
            with_mfa=True,
            mfa_verified_at=None,
        )
        step_up_headers = _create_user_with_token(
            session,
            display_name="Ops Admin StepUp",
            role="platform_admin",
            with_mfa=True,
            mfa_verified_at=datetime.now(UTC),
        )

    assert client.get("/api/v1/admin/ops/telemetry", headers=customer_headers).status_code == 403

    res_tel = client.get("/api/v1/admin/ops/telemetry", headers=no_step_up_headers)
    assert res_tel.status_code == 200
    body = res_tel.json()
    assert body["telemetry"]["domain_kpis"]["booking_created"] == 10
    assert body["telemetry"]["domain_kpis"]["payment_success_rate"] == 0.9
    assert body["telemetry"]["domain_kpis"]["queue_lag_seconds"] == 1.25
    assert body["feature_flags"]["ai_style_assistant"] is True

    res_no_step = client.post(
        "/api/v1/admin/ops/feature-flags/ar_try_on",
        json={"enabled": False},
        headers=no_step_up_headers,
    )
    assert res_no_step.status_code == 403
    assert res_no_step.json()["error"]["code"] == "STEP_UP_REQUIRED"

    res_ok = client.post(
        "/api/v1/admin/ops/feature-flags/ar_try_on",
        json={"enabled": False},
        headers=step_up_headers,
    )
    assert res_ok.status_code == 200
    assert res_ok.json()["feature_flags"]["ar_try_on"] is False


def test_synthetic_health_check_and_reconciliation_audit(
    ops_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    _, session_local = ops_client
    synth = run_synthetic_checks(max_p95_ms=500.0)
    assert synth["overall_ok"] is True
    assert len(synth["checks"]) == 5

    with session_local() as session:
        recon = run_reconciliation_audit(session)
        assert recon["ok"] is True
        assert recon["open_discrepancies"] == 0
