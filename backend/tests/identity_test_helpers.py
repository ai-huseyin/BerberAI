"""Shared SQLite test harness for Phase 03 Identity & Access tests."""

from __future__ import annotations

from collections.abc import Generator
from dataclasses import dataclass
from typing import cast

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import StaticPool, Table, create_engine, text
from sqlalchemy.orm import Session, sessionmaker

import app.db.models  # noqa: F401
from app.core.config import AppEnv, Settings, get_settings
from app.db.session import get_db_session
from app.main import create_app
from app.modules.identity.dependencies import (
    get_oidc_verifier,
    get_rate_limiter,
    get_sms_monitor,
    get_sms_sender,
)
from app.modules.identity.models import (
    AccountDeletionRequest,
    Consent,
    MfaEnrollment,
    OidcAuthState,
    OtpChallenge,
    PlatformRole,
    RotatedRefreshToken,
    User,
    UserCredential,
    UserIdentity,
    UserSession,
)
from app.modules.identity.oidc import StubOidcTokenVerifier
from app.modules.identity.rate_limit import SlidingWindowRateLimiter, SmsAbuseMonitor
from app.modules.identity.sms import InMemorySmsSender
from app.modules.shops.models import ShopMembership

IDENTITY_TEST_TABLES = [
    User.__table__,
    UserIdentity.__table__,
    PlatformRole.__table__,
    Consent.__table__,
    UserCredential.__table__,
    OtpChallenge.__table__,
    UserSession.__table__,
    RotatedRefreshToken.__table__,
    OidcAuthState.__table__,
    MfaEnrollment.__table__,
    AccountDeletionRequest.__table__,
]


@dataclass
class IdentityTestHarness:
    app: FastAPI
    client: TestClient
    session_factory: sessionmaker[Session]
    sms_sender: InMemorySmsSender
    sms_monitor: SmsAbuseMonitor
    rate_limiter: SlidingWindowRateLimiter
    oidc_verifier: StubOidcTokenVerifier
    settings: Settings


def create_identity_test_harness() -> IdentityTestHarness:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    with engine.begin() as conn:
        conn.execute(text("PRAGMA foreign_keys=ON"))
        # Lightweight shops table in SQLite (avoids PostGIS Geography DDL)
        conn.execute(
            text(
                "CREATE TABLE IF NOT EXISTS shops ("
                "id CHAR(36) PRIMARY KEY, "
                "owner_user_id CHAR(36) NOT NULL REFERENCES users(id), "
                "name VARCHAR(160) NOT NULL, "
                "slug VARCHAR(180) NOT NULL UNIQUE"
                ")"
            )
        )
        for tbl in IDENTITY_TEST_TABLES:
            cast(Table, tbl).create(bind=conn, checkfirst=True)
        cast(Table, ShopMembership.__table__).create(bind=conn, checkfirst=True)

    session_factory = sessionmaker(
        bind=engine, autoflush=False, autocommit=False, expire_on_commit=False
    )

    settings = Settings(
        app_env=AppEnv.TEST,
        jwt_secret_key="test-jwt-secret-key-at-least-32-bytes-long",
        otp_hmac_secret="test-otp-hmac-secret-at-least-32-bytes",
        otp_resend_cooldown_seconds=10,
        otp_max_attempts=3,
        sms_abuse_threshold_per_hour=10,
    )
    sms_sender = InMemorySmsSender()
    sms_monitor = SmsAbuseMonitor(threshold_per_hour=settings.sms_abuse_threshold_per_hour)
    rate_limiter = SlidingWindowRateLimiter()
    oidc_verifier = StubOidcTokenVerifier()

    app = create_app()

    def _override_db() -> Generator[Session, None, None]:
        session = session_factory()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db_session] = _override_db
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_sms_sender] = lambda: sms_sender
    app.dependency_overrides[get_sms_monitor] = lambda: sms_monitor
    app.dependency_overrides[get_rate_limiter] = lambda: rate_limiter
    app.dependency_overrides[get_oidc_verifier] = lambda: oidc_verifier

    return IdentityTestHarness(
        app=app,
        client=TestClient(app),
        session_factory=session_factory,
        sms_sender=sms_sender,
        sms_monitor=sms_monitor,
        rate_limiter=rate_limiter,
        oidc_verifier=oidc_verifier,
        settings=settings,
    )
