"""Stateless service for Phase 14 AR Hair Try-On assets, compatibility & telemetry."""

from __future__ import annotations

from collections import Counter
from datetime import UTC, datetime

from fastapi import HTTPException, status

from app.modules.ar_try_on.assets import (
    AR_HAIR_ASSETS,
    AR_PRIVACY_NOTICE,
    SUPPORTED_DEVICE_MATRIX,
)
from app.modules.ar_try_on.schemas import (
    ArAssetCatalogueResponse,
    ArCompatibilityCheckRequest,
    ArCompatibilityCheckResponse,
    ArFallbackReason,
    ArPerformanceReportResponse,
    ArPlatform,
    ArTelemetryRequest,
    ArTelemetryResponse,
    ArThermalState,
    SupportedDeviceMatrixResponse,
)


class _TelemetryStore:
    """In-memory aggregate telemetry store (non-PII, no images or biometrics)."""

    def __init__(self) -> None:
        self.total_sessions: int = 0
        self.live_ar_sessions: int = 0
        self.fallback_sessions: int = 0
        self.fps_samples: list[float] = []
        self.latency_samples: list[int] = []
        self.battery_drain_samples: list[float] = []
        self.fallback_breakdown: Counter[str] = Counter()


_TELEMETRY_STORE = _TelemetryStore()


def clear_telemetry_store() -> None:
    """Reset in-memory telemetry store for deterministic tests."""
    _TELEMETRY_STORE.total_sessions = 0
    _TELEMETRY_STORE.live_ar_sessions = 0
    _TELEMETRY_STORE.fallback_sessions = 0
    _TELEMETRY_STORE.fps_samples.clear()
    _TELEMETRY_STORE.latency_samples.clear()
    _TELEMETRY_STORE.battery_drain_samples.clear()
    _TELEMETRY_STORE.fallback_breakdown.clear()


class ArTryOnService:
    """Handles AR asset catalogue, device compatibility, and aggregate performance metrics."""

    def get_assets(self) -> ArAssetCatalogueResponse:
        assets = list(AR_HAIR_ASSETS)
        all_verified = all(a.license_verified and a.commercial_use_allowed for a in assets)
        return ArAssetCatalogueResponse(
            assets=assets,
            total=len(assets),
            all_licenses_verified=all_verified,
            privacy_notice=AR_PRIVACY_NOTICE,
        )

    def get_device_matrix(self) -> SupportedDeviceMatrixResponse:
        return SupportedDeviceMatrixResponse(
            tiers=list(SUPPORTED_DEVICE_MATRIX),
            privacy_notice=AR_PRIVACY_NOTICE,
        )

    def evaluate_compatibility(
        self, payload: ArCompatibilityCheckRequest
    ) -> ArCompatibilityCheckResponse:
        tier = self._resolve_tier(payload.platform, payload.os_major_version, payload.ram_gb)
        warnings: list[str] = []

        if not payload.has_camera_permission:
            return ArCompatibilityCheckResponse(
                live_ar_allowed=False,
                recommended_mode="static_2d",
                fallback_reason=ArFallbackReason.PERMISSION_DENIED,
                device_tier=tier,
                warnings=["Kamera izni verilmediği için statik 2D önizleme kullanılıyor."],
            )

        if tier.startswith("tier_b"):
            return ArCompatibilityCheckResponse(
                live_ar_allowed=False,
                recommended_mode="static_2d",
                fallback_reason=ArFallbackReason.UNSUPPORTED_DEVICE,
                device_tier=tier,
                warnings=["Cihaz donanım/OS sürümü canlı AR yerine statik önizleme gerektiriyor."],
            )

        if payload.thermal_state in {ArThermalState.SERIOUS, ArThermalState.CRITICAL}:
            return ArCompatibilityCheckResponse(
                live_ar_allowed=False,
                recommended_mode="static_2d",
                fallback_reason=ArFallbackReason.THERMAL_THROTTLING,
                device_tier=tier,
                warnings=["Cihaz ısınması nedeniyle canlı AR duraklatıldı."],
            )

        if payload.battery_percent < 15 and not payload.is_charging:
            return ArCompatibilityCheckResponse(
                live_ar_allowed=False,
                recommended_mode="static_2d",
                fallback_reason=ArFallbackReason.LOW_BATTERY,
                device_tier=tier,
                warnings=["Düşük pil seviyesi (<%15) nedeniyle statik moda geçildi."],
            )

        if payload.measured_fps is not None and payload.measured_fps < 18.0:
            return ArCompatibilityCheckResponse(
                live_ar_allowed=False,
                recommended_mode="static_2d",
                fallback_reason=ArFallbackReason.LOW_FPS,
                device_tier=tier,
                warnings=["Düşük FPS algılandığı için statik önizleme moduna geçildi."],
            )

        if payload.camera_latency_ms is not None and payload.camera_latency_ms > 80:
            return ArCompatibilityCheckResponse(
                live_ar_allowed=False,
                recommended_mode="static_2d",
                fallback_reason=ArFallbackReason.HIGH_CAMERA_LATENCY,
                device_tier=tier,
                warnings=["Yüksek kamera gecikmesi (>80 ms) nedeniyle statik moda geçildi."],
            )

        if payload.lighting_score is not None and payload.lighting_score < 0.30:
            return ArCompatibilityCheckResponse(
                live_ar_allowed=False,
                recommended_mode="static_2d",
                fallback_reason=ArFallbackReason.POOR_LIGHTING,
                device_tier=tier,
                warnings=["Yetersiz ortam ışığı; daha net sonuç için statik moda geçildi."],
            )

        if payload.lighting_score is not None and payload.lighting_score < 0.50:
            warnings.append(
                "Ortam ışığı orta düzeyde; daha iyi önizleme için ışığı artırabilirsiniz."
            )

        return ArCompatibilityCheckResponse(
            live_ar_allowed=True,
            recommended_mode="live_ar",
            fallback_reason=ArFallbackReason.NONE,
            device_tier=tier,
            warnings=warnings,
        )

    def record_telemetry(self, payload: ArTelemetryRequest) -> ArTelemetryResponse:
        known_codes = {asset.style_code for asset in AR_HAIR_ASSETS}
        if payload.style_code not in known_codes:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Unknown style_code for AR asset: {payload.style_code}",
            )

        _TELEMETRY_STORE.total_sessions += 1
        if payload.mode == "live_ar":
            _TELEMETRY_STORE.live_ar_sessions += 1
        else:
            _TELEMETRY_STORE.fallback_sessions += 1
            _TELEMETRY_STORE.fallback_breakdown[payload.fallback_reason.value] += 1

        _TELEMETRY_STORE.fps_samples.append(payload.fps)
        _TELEMETRY_STORE.latency_samples.append(payload.camera_latency_ms)
        if payload.battery_drain_percent_per_min is not None:
            _TELEMETRY_STORE.battery_drain_samples.append(payload.battery_drain_percent_per_min)

        return ArTelemetryResponse(
            recorded=True,
            style_code=payload.style_code,
            mode=payload.mode,
            recorded_at=datetime.now(UTC),
        )

    def get_performance_report(self) -> ArPerformanceReportResponse:
        total = _TELEMETRY_STORE.total_sessions
        avg_fps = (
            round(sum(_TELEMETRY_STORE.fps_samples) / len(_TELEMETRY_STORE.fps_samples), 2)
            if _TELEMETRY_STORE.fps_samples
            else None
        )
        avg_latency = (
            round(
                sum(_TELEMETRY_STORE.latency_samples) / len(_TELEMETRY_STORE.latency_samples),
                2,
            )
            if _TELEMETRY_STORE.latency_samples
            else None
        )
        avg_battery = (
            round(
                sum(_TELEMETRY_STORE.battery_drain_samples)
                / len(_TELEMETRY_STORE.battery_drain_samples),
                3,
            )
            if _TELEMETRY_STORE.battery_drain_samples
            else None
        )
        return ArPerformanceReportResponse(
            total_sessions=total,
            live_ar_sessions=_TELEMETRY_STORE.live_ar_sessions,
            fallback_sessions=_TELEMETRY_STORE.fallback_sessions,
            avg_fps=avg_fps,
            avg_camera_latency_ms=avg_latency,
            avg_battery_drain_percent_per_min=avg_battery,
            fallback_breakdown=dict(_TELEMETRY_STORE.fallback_breakdown),
        )

    @staticmethod
    def _resolve_tier(platform: ArPlatform, os_major: int, ram_gb: float) -> str:
        if platform == ArPlatform.IOS:
            return "tier_a_ios" if (os_major >= 15 and ram_gb >= 4.0) else "tier_b_ios_legacy"
        return "tier_a_android" if (os_major >= 10 and ram_gb >= 4.0) else "tier_b_android_legacy"
