"""Runtime feature flags and emergency kill-switch registry (Phase 17)."""

from __future__ import annotations

from collections.abc import Callable
from threading import Lock

from fastapi import status

from app.core.api_standards import AppAPIError
from app.core.config import get_settings


class FeatureFlagRegistry:
    """Thread-safe feature flag registry backed by Settings with runtime kill-switch overrides."""

    SUPPORTED_FLAGS: tuple[str, ...] = (
        "ai_style_assistant",
        "ar_try_on",
        "waitlist_auto_offer",
        "synthetic_ops_checks",
        "payments_live",
    )

    def __init__(self) -> None:
        self._lock = Lock()
        self._overrides: dict[str, bool] = {}

    def _default_for(self, flag_name: str) -> bool:
        settings = get_settings()
        mapping = {
            "ai_style_assistant": settings.feature_ai_style_assistant_enabled,
            "ar_try_on": settings.feature_ar_try_on_enabled,
            "waitlist_auto_offer": settings.feature_waitlist_auto_offer_enabled,
            "synthetic_ops_checks": settings.feature_synthetic_ops_checks_enabled,
            "payments_live": settings.payments_live_enabled,
        }
        if flag_name not in mapping:
            raise KeyError(f"Unknown feature flag: {flag_name}")
        return mapping[flag_name]

    def is_enabled(self, flag_name: str) -> bool:
        """Return whether a feature flag is currently enabled."""
        if flag_name not in self.SUPPORTED_FLAGS:
            raise KeyError(f"Unknown feature flag: {flag_name}")
        with self._lock:
            if flag_name in self._overrides:
                return self._overrides[flag_name]
        return self._default_for(flag_name)

    def set_override(self, flag_name: str, enabled: bool) -> dict[str, bool]:
        """Set an in-memory runtime override (e.g., emergency kill-switch drill)."""
        if flag_name not in self.SUPPORTED_FLAGS:
            raise KeyError(f"Unknown feature flag: {flag_name}")
        with self._lock:
            self._overrides[flag_name] = enabled
        return self.snapshot()

    def clear_overrides(self) -> None:
        """Clear all runtime overrides and revert to Settings defaults."""
        with self._lock:
            self._overrides.clear()

    def snapshot(self) -> dict[str, bool]:
        """Return effective boolean state of all supported feature flags."""
        return {name: self.is_enabled(name) for name in self.SUPPORTED_FLAGS}


_FEATURE_FLAGS = FeatureFlagRegistry()


def get_feature_flag_registry() -> FeatureFlagRegistry:
    """Return process-wide feature flag registry singleton."""
    return _FEATURE_FLAGS


def require_feature_flag(flag_name: str) -> Callable[[], None]:
    """FastAPI dependency that blocks requests when a feature kill-switch is off."""

    def _check() -> None:
        if not get_feature_flag_registry().is_enabled(flag_name):
            raise AppAPIError(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                code="FEATURE_DISABLED",
                message=f"Feature '{flag_name}' is temporarily disabled.",
            )

    return _check
