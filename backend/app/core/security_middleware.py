"""HTTP security headers and global API abuse/rate-limit middleware."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from threading import Lock

from fastapi import status
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

from app.core.api_standards import AppAPIError, _build_error_response
from app.core.config import AppEnv, get_settings
from app.modules.identity.rate_limit import RateLimitRule, SlidingWindowRateLimiter

_GLOBAL_API_LIMITER = SlidingWindowRateLimiter()
_BAN_LOCK = Lock()
_BANNED_IPS: dict[str, datetime] = {}


def get_global_api_limiter() -> SlidingWindowRateLimiter:
    """Return global API sliding-window rate limiter."""
    return _GLOBAL_API_LIMITER


def clear_ip_bans() -> None:
    """Clear temporary IP bans (used in tests)."""
    with _BAN_LOCK:
        _BANNED_IPS.clear()


def _is_ip_banned(client_ip: str, now: datetime) -> bool:
    with _BAN_LOCK:
        until = _BANNED_IPS.get(client_ip)
        if until is None:
            return False
        if until <= now:
            _BANNED_IPS.pop(client_ip, None)
            return False
        return True


def _ban_ip(client_ip: str, now: datetime, ban_seconds: int) -> None:
    with _BAN_LOCK:
        _BANNED_IPS[client_ip] = now + timedelta(seconds=ban_seconds)


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Attach defensive HTTP security headers to all API responses."""

    async def dispatch(
        self,
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:
        response = await call_next(request)
        settings = get_settings()

        path = request.url.path
        if settings.app_env != AppEnv.PRODUCTION and path in (
            "/docs",
            "/docs/oauth2-redirect",
            "/redoc",
        ):
            csp = (
                "default-src 'self'; "
                "script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
                "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net https://fonts.googleapis.com; "
                "font-src 'self' data: https://cdn.jsdelivr.net https://fonts.gstatic.com; "
                "img-src 'self' data: https://fastapi.tiangolo.com https://cdn.jsdelivr.net; "
                "worker-src 'self' blob:; "
                "frame-ancestors 'none'; base-uri 'self'"
            )
        else:
            csp = "default-src 'none'; frame-ancestors 'none'; base-uri 'none'"

        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Content-Security-Policy", csp)
        response.headers.setdefault(
            "Permissions-Policy", "camera=(), microphone=(), geolocation=()"
        )

        if path.startswith(("/api/v1/auth", "/api/v1/payments", "/api/v1/admin")):
            response.headers.setdefault("Cache-Control", "no-store")

        if settings.app_env in (AppEnv.STAGING, AppEnv.PRODUCTION):
            response.headers.setdefault(
                "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
            )

        return response


class ApiAbuseProtectionMiddleware(BaseHTTPMiddleware):
    """Global per-IP sliding-window rate limiter for API endpoints."""

    async def dispatch(
        self,
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:
        settings = get_settings()
        path = request.url.path
        if not settings.api_rate_limit_enabled or path in ("/health", "/ready"):
            return await call_next(request)

        client_ip = request.client.host if request.client else "unknown"
        now = datetime.now(UTC)
        if _is_ip_banned(client_ip, now):
            resp = _build_error_response(
                request=request,
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                code="IP_TEMPORARILY_BLOCKED",
                message="Too many repeated rate-limit violations. IP temporarily blocked.",
            )
            resp.headers["Retry-After"] = str(settings.rate_limit_ban_seconds)
            return resp

        rule = RateLimitRule(
            scope="api_global",
            limit=settings.api_rate_limit_per_minute,
            window_seconds=60,
        )
        try:
            _GLOBAL_API_LIMITER.check_and_record(key=client_ip, rule=rule, now=now)
            if path.startswith("/api/v1/bookings") and request.method == "POST":
                _GLOBAL_API_LIMITER.check_and_record(
                    key=client_ip,
                    rule=RateLimitRule(scope="api_booking_create", limit=60, window_seconds=60),
                    now=now,
                )
            elif path.startswith("/api/v1/reviews") and request.method == "POST":
                _GLOBAL_API_LIMITER.check_and_record(
                    key=client_ip,
                    rule=RateLimitRule(scope="api_review_create", limit=30, window_seconds=60),
                    now=now,
                )
        except AppAPIError as exc:
            try:
                _GLOBAL_API_LIMITER.check_and_record(
                    key=client_ip,
                    rule=RateLimitRule(
                        scope="api_abuse_strikes",
                        limit=settings.rate_limit_ban_threshold,
                        window_seconds=60,
                    ),
                    now=now,
                )
            except AppAPIError:
                _ban_ip(client_ip, now, settings.rate_limit_ban_seconds)
            resp = _build_error_response(
                request=request,
                status_code=exc.status_code,
                code=exc.code,
                message=exc.message,
                details=exc.details,
            )
            resp.headers["Retry-After"] = "60"
            return resp

        return await call_next(request)
