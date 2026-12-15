"""Background worker entrypoint placeholder for async jobs."""

import logging

from app.core.config import get_settings

logger = logging.getLogger(__name__)


def run_worker() -> None:
    """Initialize worker configuration."""
    settings = get_settings()
    logger.info("Worker initialized for env=%s", settings.app_env.value)


if __name__ == "__main__":
    run_worker()
