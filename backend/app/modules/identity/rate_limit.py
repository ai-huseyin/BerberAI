"""Multi-dimension sliding window rate limiter and SMS abuse/cost monitor."""

from __future__ import annotations

import logging
from collections import defaultdict, deque
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from threading import Lock

from fastapi import status

from app.core.api_standards import AppAPIError

logger = logging.getLogger("barber.identity.security")


@dataclass(frozen=True)
class RateLimitRule:
    """Rate limit bucket definition."""

    scope: str
    limit: int
    window_seconds: int


class SlidingWindowRateLimiter:
    """Thread-safe in-memory sliding-window rate limiter (Redis-compatible interface)."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._events: dict[str, deque[datetime]] = defaultdict(deque)

    def check_and_record(
        self,
        *,
        key: str,
        rule: RateLimitRule,
        now: datetime | None = None,
    ) -> None:
        """Record an attempt and raise 429 if the rule's limit is exceeded."""
        current = now or datetime.now(UTC)
        cutoff = current - timedelta(seconds=rule.window_seconds)
        bucket_key = f"{rule.scope}:{key}"

        with self._lock:
            queue = self._events[bucket_key]
            while queue and queue[0] <= cutoff:
                queue.popleft()
            if len(queue) >= rule.limit:
                raise AppAPIError(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    code="RATE_LIMIT_EXCEEDED",
                    message="Too many requests. Please try again later.",
                )
            queue.append(current)

    def reset(self) -> None:
        """Clear all recorded rate-limit buckets (used in tests)."""
        with self._lock:
            self._events.clear()


@dataclass(frozen=True)
class SmsAbuseAlert:
    """Alert emitted when hourly SMS volume exceeds the configured cost/abuse threshold."""

    triggered_at: datetime
    hourly_count: int
    threshold: int
    reason: str


class SmsAbuseMonitor:
    """Tracks hourly SMS volume and emits alerts when cost/abuse thresholds are crossed."""

    def __init__(self, threshold_per_hour: int = 100) -> None:
        self._threshold = threshold_per_hour
        self._lock = Lock()
        self._dispatches: deque[datetime] = deque()
        self.alerts: list[SmsAbuseAlert] = []

    @property
    def threshold_per_hour(self) -> int:
        return self._threshold

    def set_threshold(self, threshold: int) -> None:
        with self._lock:
            self._threshold = threshold

    def record_sms_sent(self, *, now: datetime | None = None) -> SmsAbuseAlert | None:
        """Record an SMS dispatch and emit an alert if hourly volume meets threshold."""
        current = now or datetime.now(UTC)
        cutoff = current - timedelta(hours=1)
        with self._lock:
            while self._dispatches and self._dispatches[0] <= cutoff:
                self._dispatches.popleft()
            self._dispatches.append(current)
            count = len(self._dispatches)
            if count >= self._threshold:
                alert = SmsAbuseAlert(
                    triggered_at=current,
                    hourly_count=count,
                    threshold=self._threshold,
                    reason="Hourly SMS OTP threshold reached",
                )
                self.alerts.append(alert)
                logger.warning(
                    "SMS abuse/cost alert: hourly_count=%s threshold=%s",
                    count,
                    self._threshold,
                )
                return alert
        return None

    def reset(self) -> None:
        """Clear recorded SMS dispatches and alerts (used in tests)."""
        with self._lock:
            self._dispatches.clear()
            self.alerts.clear()
