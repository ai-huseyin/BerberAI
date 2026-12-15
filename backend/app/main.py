"""FastAPI application entrypoint for the Barber Platform modular monolith."""

from fastapi import FastAPI

from app.core.config import get_settings


def create_app() -> FastAPI:
    """Construct and configure the FastAPI application."""
    settings = get_settings()
    app = FastAPI(
        title="Barber Platform API",
        version="0.1.0",
        debug=settings.debug,
    )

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
