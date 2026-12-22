"""HTTP security headers and global API abuse/rate-limit middleware."""

from __future__ import annotations

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

from app.core.api_standards import AppAPIError, _build_error_response
from app.core.config import AppEnv, get_settings
from app.modules.identity.rate_limit import RateLimitRule, SlidingWindowRateLimiter

_GLOBAL_API_LIMITER = SlidingWindowRateLimiter()


def get_global_api_limiter() -> SlidingWindowRateLimiter:
    """Return global API sliding-window rate limiter."""
    return _GLOBAL_API_LIMITER


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Attach defensive HTTP security headers to all API responses."""

    async def dispatch(
        self,
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:
        response = await call_next(request)
        settings = get_settings()

        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault(
            "Permissions-Policy", "camera=(), microphone=(), geolocation=()"
        )

        path = request.url.path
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
        rule = RateLimitRule(
            scope="api_global",
            limit=settings.api_rate_limit_per_minute,
            window_seconds=60,
        )
        try:
            _GLOBAL_API_LIMITER.check_and_record(key=client_ip, rule=rule)
        except AppAPIError as exc:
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
