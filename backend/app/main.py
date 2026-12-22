"""FastAPI application entrypoint for the Barber Platform modular monolith."""

from fastapi import FastAPI

from app.api.v1.router import api_v1_router
from app.core.api_standards import register_api_standards
from app.core.config import get_settings
from app.core.observability import ObservabilityMiddleware, configure_structured_logging
from app.core.security_middleware import (
    ApiAbuseProtectionMiddleware,
    SecurityHeadersMiddleware,
)


def create_app() -> FastAPI:
    """Construct and configure the FastAPI application."""
    settings = get_settings()
    configure_structured_logging()
    app = FastAPI(
        title="Barber Platform API",
        version="0.1.0",
        description="Barber Platform modular monolith REST API (/api/v1).",
        debug=settings.debug,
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
