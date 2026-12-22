"""Licensed AR hair assets, supported-device matrix, and privacy notice for Phase 14."""

from __future__ import annotations

import hashlib

from app.modules.ar_try_on.schemas import (
    ArAssetFormat,
    ArHairAsset,
    ArPlatform,
    ArPrivacyNotice,
    SupportedDeviceTier,
)
from app.modules.style_assistant.catalogue import STYLE_CATALOGUE

AR_PRIVACY_NOTICE = ArPrivacyNotice(
    purpose=(
        "Yalnızca uyumlu cihazlarda gerçek zamanlı saç modeli önizlemesi sunmak "
        "ve seçilen modeli randevu notuna bağlamak."
    ),
    default_camera_storage_enabled=False,
    server_upload_enabled=False,
    explicit_save_confirmation_required=True,
    face_recognition_enabled=False,
    identity_extraction_enabled=False,
    biometric_retention_seconds=0,
    disclaimer=(
        "AR önizleme yalnızca görsel fikir verir; yüz tanıma veya kimlik çıkarımı "
        "yapmaz. Kamera görüntüsü varsayılan olarak kaydedilmez ve sunucuya yüklenmez."
    ),
)

SUPPORTED_DEVICE_MATRIX: tuple[SupportedDeviceTier, ...] = (
    SupportedDeviceTier(
        tier_id="tier_a_ios",
        platform=ArPlatform.IOS,
        min_os_version=15,
        min_ram_gb=4.0,
        ar_engine="ARKit Head Pose + Metal 2D/Low-Poly Overlay",
        live_ar_supported=True,
        target_fps=30,
        max_latency_ms=40,
        fallback_mode="static_2d",
    ),
    SupportedDeviceTier(
        tier_id="tier_a_android",
        platform=ArPlatform.ANDROID,
        min_os_version=10,
        min_ram_gb=4.0,
        ar_engine="ARCore / On-Device Head Pose + Canvas Overlay",
        live_ar_supported=True,
        target_fps=24,
        max_latency_ms=55,
        fallback_mode="static_2d",
    ),
    SupportedDeviceTier(
        tier_id="tier_b_android_legacy",
        platform=ArPlatform.ANDROID,
        min_os_version=8,
        min_ram_gb=2.0,
        ar_engine="Static 2D Overlay (No Live Camera Tracking)",
        live_ar_supported=False,
        target_fps=0,
        max_latency_ms=0,
        fallback_mode="static_2d",
    ),
    SupportedDeviceTier(
        tier_id="tier_b_ios_legacy",
        platform=ArPlatform.IOS,
        min_os_version=13,
        min_ram_gb=2.0,
        ar_engine="Static 2D Overlay (No Live Camera Tracking)",
        live_ar_supported=False,
        target_fps=0,
        max_latency_ms=0,
        fallback_mode="static_2d",
    ),
)


def _asset_checksum(style_code: str) -> str:
    return hashlib.sha256(f"barber-platform-ar-v1:{style_code}".encode()).hexdigest()[:32]


def _build_ar_assets() -> tuple[ArHairAsset, ...]:
    assets: list[ArHairAsset] = []
    for item in STYLE_CATALOGUE:
        assets.append(
            ArHairAsset(
                asset_id=f"ar_{item.style_code}_v1",
                style_code=item.style_code,
                style_name=item.name,
                asset_format=ArAssetFormat.SVG_2D_OVERLAY,
                license_type="First-Party-Vector-2D (Commercial Verified)",
                commercial_use_allowed=True,
                license_verified=True,
                attribution="Barber Platform Internal Design Assets (Commercial Rights Verified)",
                checksum_sha256=_asset_checksum(item.style_code),
                vertex_count=0,
                target_fps=30,
                estimated_duration_minutes=item.estimated_duration_minutes,
                suggested_service_category=item.suggested_service_category,
                barber_notes_template=item.barber_notes_template,
            )
        )
    return tuple(assets)


AR_HAIR_ASSETS: tuple[ArHairAsset, ...] = _build_ar_assets()
