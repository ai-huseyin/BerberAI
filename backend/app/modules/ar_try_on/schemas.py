"""Pydantic schemas for Phase 14 AR Hair Try-On (zero biometric/photo storage)."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ArPlatform(StrEnum):
    """Supported mobile OS platforms."""

    IOS = "ios"
    ANDROID = "android"


class ArAssetFormat(StrEnum):
    """Supported AR hair preview asset formats."""

    SVG_2D_OVERLAY = "svg_2d_overlay"
    GLTF_3D_LOWPOLY = "gltf_3d_lowpoly"


class ArThermalState(StrEnum):
    """Device thermal states reported for fallback evaluation."""

    NOMINAL = "nominal"
    FAIR = "fair"
    SERIOUS = "serious"
    CRITICAL = "critical"


class ArFallbackReason(StrEnum):
    """Non-PII reasons for switching from live AR to static/manual fallback."""

    NONE = "none"
    PERMISSION_DENIED = "permission_denied"
    UNSUPPORTED_DEVICE = "unsupported_device"
    THERMAL_THROTTLING = "thermal_throttling"
    LOW_BATTERY = "low_battery"
    LOW_FPS = "low_fps"
    HIGH_CAMERA_LATENCY = "high_camera_latency"
    POOR_LIGHTING = "poor_lighting"
    HEADWEAR_DETECTED = "headwear_detected"


class ArHairAsset(BaseModel):
    """Licensed 2D/3D hair overlay asset linked to a catalogue style_code."""

    asset_id: str = Field(min_length=2, max_length=64)
    style_code: str = Field(min_length=2, max_length=64)
    style_name: str = Field(min_length=2, max_length=120)
    asset_format: ArAssetFormat
    license_type: str = Field(min_length=2, max_length=64)
    commercial_use_allowed: bool = True
    license_verified: bool = True
    attribution: str = Field(min_length=2, max_length=160)
    checksum_sha256: str = Field(min_length=16, max_length=64)
    vertex_count: int = Field(ge=0, le=50000)
    target_fps: int = Field(ge=15, le=60)
    estimated_duration_minutes: int = Field(ge=10, le=180)
    suggested_service_category: str = Field(min_length=2, max_length=64)
    barber_notes_template: str = Field(min_length=4, max_length=240)


class ArPrivacyNotice(BaseModel):
    """Machine-readable privacy & consent contract for AR Try-On."""

    purpose: str
    default_camera_storage_enabled: bool = False
    server_upload_enabled: bool = False
    explicit_save_confirmation_required: bool = True
    face_recognition_enabled: bool = False
    identity_extraction_enabled: bool = False
    biometric_retention_seconds: int = Field(default=0, ge=0, le=0)
    disclaimer: str


class ArAssetCatalogueResponse(BaseModel):
    """AR hair assets linked to the style catalogue with license verification."""

    assets: list[ArHairAsset]
    total: int = Field(ge=0)
    all_licenses_verified: bool
    privacy_notice: ArPrivacyNotice


class SupportedDeviceTier(BaseModel):
    """Supported device/OS tier definition from the AR compatibility matrix."""

    tier_id: str
    platform: ArPlatform
    min_os_version: int = Field(ge=1)
    min_ram_gb: float = Field(ge=1.0)
    ar_engine: str
    live_ar_supported: bool
    target_fps: int = Field(ge=0, le=60)
    max_latency_ms: int = Field(ge=0, le=500)
    fallback_mode: Literal["static_2d", "manual_catalogue"]


class SupportedDeviceMatrixResponse(BaseModel):
    """Full supported-device matrix and privacy notice."""

    tiers: list[SupportedDeviceTier]
    privacy_notice: ArPrivacyNotice


class ArCompatibilityCheckRequest(BaseModel):
    """Stateless device/runtime capability check. Rejects extra fields (no images/PII)."""

    model_config = ConfigDict(extra="forbid")

    platform: ArPlatform
    os_major_version: int = Field(ge=1, le=99)
    ram_gb: float = Field(ge=0.5, le=64.0)
    has_camera_permission: bool
    thermal_state: ArThermalState = ArThermalState.NOMINAL
    battery_percent: int = Field(default=100, ge=0, le=100)
    is_charging: bool = False
    measured_fps: float | None = Field(default=None, ge=0.0, le=120.0)
    camera_latency_ms: int | None = Field(default=None, ge=0, le=5000)
    lighting_score: float | None = Field(default=None, ge=0.0, le=1.0)


class ArCompatibilityCheckResponse(BaseModel):
    """Authoritative live AR vs static fallback recommendation."""

    live_ar_allowed: bool
    recommended_mode: Literal["live_ar", "static_2d"]
    fallback_reason: ArFallbackReason
    device_tier: str
    warnings: list[str] = Field(default_factory=list)


class ArTelemetryRequest(BaseModel):
    """Aggregate non-PII AR performance & fallback telemetry."""

    model_config = ConfigDict(extra="forbid")

    style_code: str = Field(min_length=2, max_length=64)
    mode: Literal["live_ar", "static_2d"]
    fallback_reason: ArFallbackReason = ArFallbackReason.NONE
    fps: float = Field(ge=0.0, le=120.0)
    camera_latency_ms: int = Field(ge=0, le=5000)
    battery_drain_percent_per_min: float | None = Field(default=None, ge=0.0, le=20.0)
    lighting_condition: Literal["low", "normal", "bright"] = "normal"
    had_glasses: bool = False
    had_headwear: bool = False


class ArTelemetryResponse(BaseModel):
    """Confirmation of recorded non-PII AR performance telemetry."""

    recorded: bool = True
    style_code: str
    mode: Literal["live_ar", "static_2d"]
    recorded_at: datetime


class ArPerformanceReportResponse(BaseModel):
    """Aggregate AR FPS, latency, battery and fallback performance report."""

    total_sessions: int = Field(ge=0)
    live_ar_sessions: int = Field(ge=0)
    fallback_sessions: int = Field(ge=0)
    avg_fps: float | None = Field(default=None, ge=0.0)
    avg_camera_latency_ms: float | None = Field(default=None, ge=0.0)
    avg_battery_drain_percent_per_min: float | None = Field(default=None, ge=0.0)
    fallback_breakdown: dict[str, int] = Field(default_factory=dict)
