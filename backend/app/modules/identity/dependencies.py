"""FastAPI dependencies for server-side authentication, RBAC, MFA step-up, and tenant scope."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from typing import Annotated
from uuid import UUID

from fastapi import Depends, Header, Path, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.api_standards import AppAPIError
from app.core.config import AppEnv, Settings, get_settings
from app.db.session import get_db_session
from app.modules.identity.models import MfaEnrollment, PlatformRole, User, UserSession
from app.modules.identity.oidc import (
    DevAwareOidcTokenVerifier,
    HttpOidcTokenVerifier,
    OidcTokenVerifier,
    StubOidcTokenVerifier,
)
from app.modules.identity.rate_limit import SlidingWindowRateLimiter, SmsAbuseMonitor
from app.modules.identity.security import TokenBlacklist, decode_access_token
from app.modules.identity.service import IdentityService, _as_utc
from app.modules.identity.sms import InMemorySmsSender, SmsSender
from app.modules.shops.models import ShopMembership


@dataclass(frozen=True)
class AuthContext:
    """Verified server-side authentication and role context."""

    user: User
    session: UserSession
    platform_roles: set[str]
    mfa_verified_at: datetime | None
    token_jti: str | None = None
    token_exp: int | None = None


@lru_cache(maxsize=1)
def get_token_blacklist() -> TokenBlacklist:
    return TokenBlacklist()


@lru_cache(maxsize=1)
def get_rate_limiter() -> SlidingWindowRateLimiter:
    return SlidingWindowRateLimiter()


@lru_cache(maxsize=1)
def get_sms_sender() -> SmsSender:
    return InMemorySmsSender()


@lru_cache(maxsize=1)
def get_sms_monitor() -> SmsAbuseMonitor:
    settings = get_settings()
    return SmsAbuseMonitor(threshold_per_hour=settings.sms_abuse_threshold_per_hour)


@lru_cache(maxsize=1)
def get_oidc_verifier() -> OidcTokenVerifier:
    settings = get_settings()
    if settings.app_env in (AppEnv.STAGING, AppEnv.PRODUCTION):
        return HttpOidcTokenVerifier(
            google_client_id=settings.oidc_google_client_id,
            apple_client_id=settings.oidc_apple_client_id,
        )
    if settings.app_env == AppEnv.DEVELOPMENT:
        return DevAwareOidcTokenVerifier()
    return StubOidcTokenVerifier()


def get_identity_service(
    db: Annotated[Session, Depends(get_db_session)],
    settings: Annotated[Settings, Depends(get_settings)],
    rate_limiter: Annotated[SlidingWindowRateLimiter, Depends(get_rate_limiter)],
    sms_sender: Annotated[SmsSender, Depends(get_sms_sender)],
    sms_monitor: Annotated[SmsAbuseMonitor, Depends(get_sms_monitor)],
    oidc_verifier: Annotated[OidcTokenVerifier, Depends(get_oidc_verifier)],
    token_blacklist: Annotated[TokenBlacklist, Depends(get_token_blacklist)],
) -> IdentityService:
    return IdentityService(
        db=db,
        settings=settings,
        rate_limiter=rate_limiter,
        sms_sender=sms_sender,
        sms_monitor=sms_monitor,
        oidc_verifier=oidc_verifier,
        token_blacklist=token_blacklist,
    )


def get_auth_context(
    db: Annotated[Session, Depends(get_db_session)],
    settings: Annotated[Settings, Depends(get_settings)],
    token_blacklist: Annotated[TokenBlacklist | None, Depends(get_token_blacklist)] = None,
    authorization: Annotated[str | None, Header()] = None,
) -> AuthContext:
    """Authenticate Bearer JWT and verify active session and user status in DB."""
    if not authorization or not authorization.lower().startswith("bearer "):
        raise AppAPIError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="UNAUTHORIZED",
            message="Missing or invalid Authorization header.",
        )
    token = authorization[7:].strip()
    payload = decode_access_token(token, secret=settings.jwt_secret_key)

    try:
        user_id = UUID(str(payload["sub"]))
        session_id = UUID(str(payload["sid"]))
    except ValueError as exc:
        raise AppAPIError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="INVALID_TOKEN",
            message="Invalid token claims.",
        ) from exc

    raw_jti = payload.get("jti")
    token_jti = str(raw_jti) if raw_jti is not None else None
    raw_exp = payload.get("exp")
    token_exp = int(raw_exp) if isinstance(raw_exp, int) else None
    if token_blacklist is not None and token_blacklist.is_blacklisted(session_id=session_id):
        raise AppAPIError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="SESSION_REVOKED",
            message="Session is invalid or revoked.",
        )
    if token_blacklist is not None and token_blacklist.is_blacklisted(jti=token_jti):
        raise AppAPIError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="TOKEN_REVOKED",
            message="Authentication token has been revoked.",
        )

    now = datetime.now(UTC)
    session = db.scalar(select(UserSession).where(UserSession.id == session_id))
    if (
        session is None
        or session.user_id != user_id
        or session.revoked_at is not None
        or _as_utc(session.expires_at) <= now
    ):
        raise AppAPIError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="SESSION_REVOKED",
            message="Session is invalid or revoked.",
        )

    user = db.scalar(select(User).where(User.id == user_id))
    if user is None or user.status != "active":
        raise AppAPIError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="ACCOUNT_INACTIVE",
            message="Account is not active.",
        )

    roles = set(
        db.scalars(
            select(PlatformRole.role).where(
                PlatformRole.user_id == user_id,
                PlatformRole.revoked_at.is_(None),
            )
        ).all()
    )
    mfa_verified_at = _as_utc(session.mfa_verified_at) if session.mfa_verified_at else None
    return AuthContext(
        user=user,
        session=session,
        platform_roles=roles,
        mfa_verified_at=mfa_verified_at,
        token_jti=token_jti,
        token_exp=token_exp,
    )


def require_platform_roles(
    *allowed_roles: str, require_mfa_for_admin: bool = True
) -> Callable[..., AuthContext]:
    """Dependency factory enforcing platform-level RBAC and admin MFA."""
    allowed_set = set(allowed_roles)

    def _dependency(
        auth: Annotated[AuthContext, Depends(get_auth_context)],
        db: Annotated[Session, Depends(get_db_session)],
    ) -> AuthContext:
        if not (auth.platform_roles & allowed_set):
            raise AppAPIError(
                status_code=status.HTTP_403_FORBIDDEN,
                code="FORBIDDEN",
                message="Insufficient platform permissions.",
            )
        if require_mfa_for_admin and "platform_admin" in auth.platform_roles:
            mfa = db.scalar(
                select(MfaEnrollment).where(
                    MfaEnrollment.user_id == auth.user.id,
                    MfaEnrollment.is_active.is_(True),
                )
            )
            if mfa is None:
                raise AppAPIError(
                    status_code=status.HTTP_403_FORBIDDEN,
                    code="MFA_REQUIRED",
                    message="Platform admin accounts require active MFA.",
                )
        return auth

    return _dependency


def require_step_up() -> Callable[..., AuthContext]:
    """Dependency factory enforcing recent MFA step-up verification on sensitive operations."""

    def _dependency(
        auth: Annotated[AuthContext, Depends(get_auth_context)],
        settings: Annotated[Settings, Depends(get_settings)],
    ) -> AuthContext:
        now = datetime.now(UTC)
        if auth.mfa_verified_at is None or (
            now - auth.mfa_verified_at > timedelta(seconds=settings.step_up_ttl_seconds)
        ):
            raise AppAPIError(
                status_code=status.HTTP_403_FORBIDDEN,
                code="STEP_UP_REQUIRED",
                message="Recent MFA verification is required for this sensitive operation.",
            )
        return auth

    return _dependency


def require_shop_membership(
    allowed_roles: set[str] | None = None,
    *,
    require_owner_step_up: bool = False,
) -> Callable[..., ShopMembership]:
    """Dependency factory enforcing server-side shop_id membership and role checks."""

    def _dependency(
        shop_id: Annotated[UUID, Path(...)],
        auth: Annotated[AuthContext, Depends(get_auth_context)],
        db: Annotated[Session, Depends(get_db_session)],
        settings: Annotated[Settings, Depends(get_settings)],
    ) -> ShopMembership:
        membership = db.scalar(
            select(ShopMembership).where(
                ShopMembership.shop_id == shop_id,
                ShopMembership.user_id == auth.user.id,
                ShopMembership.status == "active",
            )
        )
        if membership is None:
            raise AppAPIError(
                status_code=status.HTTP_403_FORBIDDEN,
                code="SHOP_ACCESS_DENIED",
                message="User is not an active member of this shop.",
            )
        if allowed_roles is not None and membership.role not in allowed_roles:
            raise AppAPIError(
                status_code=status.HTTP_403_FORBIDDEN,
                code="FORBIDDEN",
                message="Insufficient shop role permissions.",
            )
        if require_owner_step_up and membership.role == "owner":
            now = datetime.now(UTC)
            if auth.mfa_verified_at is None or (
                now - auth.mfa_verified_at > timedelta(seconds=settings.step_up_ttl_seconds)
            ):
                raise AppAPIError(
                    status_code=status.HTTP_403_FORBIDDEN,
                    code="STEP_UP_REQUIRED",
                    message="Shop owner must complete MFA step-up for this action.",
                )
        return membership

    return _dependency
