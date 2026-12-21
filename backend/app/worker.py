"""Background worker entrypoint for async jobs, booking expiry, outbox, and waitlist."""

import logging

from app.core.config import get_settings
from app.db.session import get_session_factory
from app.modules.bookings.worker import expire_stale_pending_bookings
from app.modules.notifications.providers import (
    InMemoryNotificationSmsProvider,
    InMemoryPushProvider,
)
from app.modules.notifications.worker import run_notifications_and_waitlist_cycle

logger = logging.getLogger(__name__)


def run_booking_expiry_cycle() -> int:
    """Run one synchronous booking hold-expiry sweep."""
    session_factory = get_session_factory()
    with session_factory() as db:
        expired_count = expire_stale_pending_bookings(db)
        if expired_count:
            logger.info("Expired %d stale pending booking(s)", expired_count)
        return expired_count


def run_notification_cycle() -> dict[str, int]:
    """Run one synchronous waitlist expiry, outbox dispatch, and reminder cycle."""
    session_factory = get_session_factory()
    with session_factory() as db:
        stats = run_notifications_and_waitlist_cycle(
            db,
            push_provider=InMemoryPushProvider(),
            sms_provider=InMemoryNotificationSmsProvider(),
        )
        logger.info("Notification cycle stats: %s", stats)
        return stats


def run_worker() -> None:
    """Initialize worker configuration and run one expiry and notification cycle."""
    settings = get_settings()
    logger.info("Worker initialized for env=%s", settings.app_env.value)
    run_booking_expiry_cycle()
    run_notification_cycle()


if __name__ == "__main__":
    run_worker()
