"""Observability: PII-redacting logging, request latency metrics, and SLO snapshot."""

from __future__ import annotations

import logging
import math
import re
import time
from collections import defaultdict, deque
from dataclasses import dataclass
from threading import Lock
from typing import Any

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

_JWT_RE = re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b")
_BEARER_RE = re.compile(r"(?i)(Bearer\s+)[A-Za-z0-9\-._~+/]+=*")
_IBAN_RE = re.compile(r"\bTR\d{2}[0-9A-Z]{16,24}\b")
_CARD_PAN_RE = re.compile(r"\b(?:\d[ -]*?){13,19}\b")
_KV_SECRET_RE = re.compile(
    r"(?i)\b(otp|otp_code|password|passcode|refresh_token|access_token|secret|api_key|cvv|cvc|"
    r"face_image|biometric_vector|webhook_secret)\b(\s*[:=]\s*['\"]?)([^'\",\s\}\]]+)"
)
_BASE64_IMAGE_RE = re.compile(r"data:image/[a-zA-Z0-9.+-]+;base64,[A-Za-z0-9+/=]+")
_E164_PHONE_RE = re.compile(r"(\+\d{2})(\d{3})(\d+)(\d{4})\b")


def redact_sensitive_text(text: str) -> str:
    """Redact OTPs, tokens, IBANs, PANs, CVVs, biometrics, and phone PII from log text."""
    redacted = _BASE64_IMAGE_RE.sub("data:image/[REDACTED];base64,[REDACTED]", text)
    redacted = _JWT_RE.sub("[REDACTED_JWT]", redacted)
    redacted = _BEARER_RE.sub(r"\1[REDACTED_TOKEN]", redacted)
    redacted = _IBAN_RE.sub("[REDACTED_IBAN]", redacted)
    redacted = _KV_SECRET_RE.sub(r"\1\2[REDACTED]", redacted)
    redacted = _CARD_PAN_RE.sub("[REDACTED_PAN]", redacted)
    redacted = _E164_PHONE_RE.sub(r"\1\2***\4", redacted)
    return redacted


class PiiRedactingFilter(logging.Filter):
    """Logging filter that strips PII, OTPs, tokens, IBANs, and card data."""

    def filter(self, record: logging.LogRecord) -> bool:
        msg = record.getMessage()
        clean_msg = redact_sensitive_text(msg)
        record.msg = clean_msg
        record.args = ()
        return True


def configure_structured_logging(level: int = logging.INFO) -> None:
    """Install PII-redacting filter on root logger handlers."""
    root = logging.getLogger()
    root.setLevel(level)
    if not root.handlers:
        stream_handler: logging.Handler = logging.StreamHandler()
        stream_handler.setFormatter(
            logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s")
        )
        root.addHandler(stream_handler)
    pii_filter = PiiRedactingFilter()
    for handler in root.handlers:
        if not any(isinstance(f, PiiRedactingFilter) for f in handler.filters):
            handler.addFilter(pii_filter)


def _percentile(sorted_values: list[float], pct: float) -> float:
    if not sorted_values:
        return 0.0
    if len(sorted_values) == 1:
        return round(sorted_values[0], 3)
    rank = (pct / 100.0) * (len(sorted_values) - 1)
    low = math.floor(rank)
    high = math.ceil(rank)
    if low == high:
        return round(sorted_values[low], 3)
    weight = rank - low
    return round(sorted_values[low] * (1.0 - weight) + sorted_values[high] * weight, 3)


@dataclass
class RouteStats:
    """Per-route request and latency summary."""

    count: int = 0
    errors_5xx: int = 0
    errors_4xx: int = 0


class MetricsRegistry:
    """Thread-safe in-memory OTel-compatible HTTP and security metrics registry."""

    def __init__(self, max_samples: int = 5000) -> None:
        self._lock = Lock()
        self._max_samples = max_samples
        self._latencies_ms: deque[float] = deque(maxlen=max_samples)
        self._total_requests = 0
        self._errors_5xx = 0
        self._errors_4xx = 0
        self._rate_limit_hits = 0
        self._routes: dict[str, RouteStats] = defaultdict(RouteStats)
        self._domain_counters: dict[str, int] = defaultdict(int)
        self._webhook_lags_ms: deque[float] = deque(maxlen=max_samples)
        self._queue_lag_seconds: float = 0.0

    def record_domain_event(self, event_name: str, count: int = 1) -> None:
        """Increment a named domain operational counter (e.g., booking_conflict)."""
        with self._lock:
            self._domain_counters[event_name] += count

    def record_webhook_lag(self, lag_ms: float) -> None:
        """Record payment/provider webhook processing lag in milliseconds."""
        with self._lock:
            self._webhook_lags_ms.append(max(0.0, lag_ms))

    def set_queue_lag_seconds(self, lag_seconds: float) -> None:
        """Update latest observed notification/outbox queue lag in seconds."""
        with self._lock:
            self._queue_lag_seconds = max(0.0, lag_seconds)

    def record_request(self, *, route: str, status_code: int, duration_ms: float) -> None:
        with self._lock:
            self._total_requests += 1
            self._latencies_ms.append(duration_ms)
            stats = self._routes[route]
            stats.count += 1
            if status_code >= 500:
                self._errors_5xx += 1
                stats.errors_5xx += 1
            elif status_code >= 400:
                self._errors_4xx += 1
                stats.errors_4xx += 1
            if status_code == 429:
                self._rate_limit_hits += 1

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            sorted_lat = sorted(self._latencies_ms)
            total = self._total_requests
            error_rate_5xx = round(self._errors_5xx / total, 6) if total else 0.0
            return {
                "total_requests": total,
                "errors_5xx": self._errors_5xx,
                "errors_4xx": self._errors_4xx,
                "rate_limit_hits": self._rate_limit_hits,
                "error_rate_5xx": error_rate_5xx,
                "latency_ms": {
                    "p50": _percentile(sorted_lat, 50.0),
                    "p95": _percentile(sorted_lat, 95.0),
                    "p99": _percentile(sorted_lat, 99.0),
                },
            }

    def ops_snapshot(self) -> dict[str, Any]:
        """Return full production SLO + domain KPI telemetry snapshot."""
        base = self.snapshot()
        with self._lock:
            sorted_lags = sorted(self._webhook_lags_ms)
            bookings_created = self._domain_counters["booking_created"]
            bookings_conflict = self._domain_counters["booking_conflict"]
            bookings_no_show = self._domain_counters["booking_no_show"]
            payments_ok = self._domain_counters["payment_success"]
            payments_fail = self._domain_counters["payment_failure"]
            notif_sent = self._domain_counters["notification_sent"]
            notif_fail = self._domain_counters["notification_failed"]
            payment_total = payments_ok + payments_fail
            notif_total = notif_sent + notif_fail
            return {
                **base,
                "domain_kpis": {
                    "booking_created": bookings_created,
                    "booking_conflict": bookings_conflict,
                    "booking_no_show": bookings_no_show,
                    "payment_success": payments_ok,
                    "payment_failure": payments_fail,
                    "payment_success_rate": round(payments_ok / payment_total, 4)
                    if payment_total
                    else 1.0,
                    "webhook_lag_p95_ms": _percentile(sorted_lags, 95.0),
                    "notification_sent": notif_sent,
                    "notification_failed": notif_fail,
                    "notification_delivery_rate": round(notif_sent / notif_total, 4)
                    if notif_total
                    else 1.0,
                    "queue_lag_seconds": round(self._queue_lag_seconds, 3),
                },
            }

    def reset(self) -> None:
        with self._lock:
            self._latencies_ms.clear()
            self._total_requests = 0
            self._errors_5xx = 0
            self._errors_4xx = 0
            self._rate_limit_hits = 0
            self._routes.clear()
            self._domain_counters.clear()
            self._webhook_lags_ms.clear()
            self._queue_lag_seconds = 0.0


_METRICS_REGISTRY = MetricsRegistry()


def get_metrics_registry() -> MetricsRegistry:
    """Return process-wide metrics registry singleton."""
    return _METRICS_REGISTRY


class ObservabilityMiddleware(BaseHTTPMiddleware):
    """Record request latencies, status codes, and emit X-Response-Time-Ms header."""

    async def dispatch(
        self,
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:
        start = time.perf_counter()
        status_code = 500
        try:
            response = await call_next(request)
            status_code = response.status_code
            duration_ms = (time.perf_counter() - start) * 1000.0
            response.headers["X-Response-Time-Ms"] = f"{duration_ms:.2f}"
            return response
        finally:
            duration_ms = (time.perf_counter() - start) * 1000.0
            get_metrics_registry().record_request(
                route=request.url.path,
                status_code=status_code,
                duration_ms=duration_ms,
            )
