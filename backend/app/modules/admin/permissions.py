"""Admin permission matrix, least-privilege RBAC, MFA, short session, and step-up dependencies."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.api_standards import AppAPIError
from app.core.config import Settings, get_settings
from app.db.session import get_db_session
from app.modules.identity.dependencies import AuthContext, get_auth_context
from app.modules.identity.models import MfaEnrollment
from app.modules.identity.service import _as_utc

ALL_ADMIN_ROLES: frozenset[str] = frozenset(
    {"platform_owner", "platform_admin", "finance", "moderation", "moderator", "support"}
)

ADMIN_PERMISSION_MATRIX: dict[str, frozenset[str]] = {
    "platform_owner": frozenset({"*"}),
    "platform_admin": frozenset({"*"}),
    "finance": frozenset(
        {
            "admin:session:read",
            "analytics:platform:read",
            "finance:plans:read",
            "finance:plans:write",
            "finance:reconciliation:read",
            "finance:reconciliation:write",
            "audit:read",
            "exports:create",
        }
    ),
    "moderation": frozenset(
        {
            "admin:session:read",
            "analytics:platform:read",
            "shops:moderate",
            "reviews:moderate",
            "abuse:read",
            "abuse:write",
            "audit:read",
        }
    ),
    "moderator": frozenset(
        {
            "admin:session:read",
            "analytics:platform:read",
            "shops:moderate",
            "reviews:moderate",
            "abuse:read",
            "abuse:write",
            "audit:read",
        }
    ),
    "support": frozenset(
        {
            "admin:session:read",
            "analytics:platform:read",
            "support:read",
            "support:write",
            "abuse:read",
            "audit:read",
            "exports:create",
        }
    ),
}


def has_admin_permission(platform_roles: set[str], permission: str) -> bool:
    """Return True if any assigned platform role grants the required permission."""
    for role in platform_roles:
        grants = ADMIN_PERMISSION_MATRIX.get(role)
        if grants and ("*" in grants or permission in grants):
            return True
    return False


def get_effective_permissions(platform_roles: set[str]) -> list[str]:
    """Return sorted list of effective permissions for the caller's platform roles."""
    perms: set[str] = set()
    for role in platform_roles:
        perms |= ADMIN_PERMISSION_MATRIX.get(role, frozenset())
    return sorted(perms)


def require_admin_permission(
    permission: str,
    *,
    require_step_up_auth: bool = False,
) -> Callable[..., AuthContext]:
    """Enforce least-privilege admin permission, active MFA, short session, and optional step-up."""

    def _dependency(
        auth: Annotated[AuthContext, Depends(get_auth_context)],
        db: Annotated[Session, Depends(get_db_session)],
        settings: Annotated[Settings, Depends(get_settings)],
    ) -> AuthContext:
        if not (auth.platform_roles & ALL_ADMIN_ROLES):
            raise AppAPIError(
                status_code=status.HTTP_403_FORBIDDEN,
                code="FORBIDDEN",
                message="Admin platform role is required.",
            )

        if not has_admin_permission(auth.platform_roles, permission):
            raise AppAPIError(
                status_code=status.HTTP_403_FORBIDDEN,
                code="ADMIN_PERMISSION_DENIED",
                message=f"Missing required admin permission: {permission}.",
            )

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
                message="Admin accounts require active MFA enrollment.",
            )

        now = datetime.now(UTC)
        session_age = now - _as_utc(auth.session.created_at)
        if session_age > timedelta(seconds=settings.admin_session_max_age_seconds):
            raise AppAPIError(
                status_code=status.HTTP_401_UNAUTHORIZED,
                code="ADMIN_SESSION_EXPIRED",
                message="Admin short-lived session has expired; re-authenticate.",
            )

        if require_step_up_auth:
            if auth.mfa_verified_at is None or (
                now - auth.mfa_verified_at > timedelta(seconds=settings.step_up_ttl_seconds)
            ):
                raise AppAPIError(
                    status_code=status.HTTP_403_FORBIDDEN,
                    code="STEP_UP_REQUIRED",
                    message="Recent MFA step-up verification is required for this critical action.",
                )

        return auth

    return _dependency
