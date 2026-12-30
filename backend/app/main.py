"""FastAPI application entrypoint for the Barber Platform modular monolith."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_v1_router
from app.core.api_standards import register_api_standards
from app.core.config import AppEnv, get_settings
from app.core.observability import ObservabilityMiddleware, configure_structured_logging
from app.core.security_middleware import (
    ApiAbuseProtectionMiddleware,
    SecurityHeadersMiddleware,
)
from app.db.session import init_db

logger = logging.getLogger(__name__)


@asynccontextmanager
async def _lifespan(_app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    if settings.app_env != AppEnv.TEST:
        try:
            init_db()
        except Exception as exc:  # pragma: no cover - depends on external DB availability
            logger.warning("Startup database initialization skipped: %s", exc)
    yield


def create_app() -> FastAPI:
    """Construct and configure the FastAPI application."""
    settings = get_settings()
    configure_structured_logging()
    is_prod = settings.app_env == AppEnv.PRODUCTION
    app = FastAPI(
        title="Barber Platform API",
        version="0.1.0",
        description="Barber Platform modular monolith REST API (/api/v1).",
        debug=settings.debug,
        docs_url=None if is_prod else "/docs",
        redoc_url=None,
        openapi_url=None if is_prod else "/openapi.json",
        lifespan=_lifespan,
    )
    cors_origins = (
        list(dict.fromkeys([*settings.cors_allowed_origins, "*"]))
        if settings.app_env == AppEnv.DEVELOPMENT
        else settings.cors_allowed_origins
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=[
            "Authorization",
            "Content-Type",
            "Idempotency-Key",
            "X-Correlation-ID",
        ],
    )
    app.add_middleware(ApiAbuseProtectionMiddleware)
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(ObservabilityMiddleware)
    register_api_standards(app)
    app.include_router(api_v1_router)

    @app.get("/health", tags=["system"])
    def health() -> dict[str, str]:
        """Liveness probe endpoint."""
        return {"status": "ok", "env": settings.app_env.value}

    @app.get("/ready", tags=["system"])
    def ready() -> dict[str, str]:
        """Readiness probe endpoint (DB/Redis checks added in Phase 02+)."""
        return {"status": "ready", "env": settings.app_env.value}

    return app


app = create_app()
