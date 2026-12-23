"""Stateless recommendation and non-PII quality feedback service for Phase 13."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from datetime import UTC, datetime

from fastapi import HTTPException, status

from app.core.config import get_settings
from app.modules.shops.media import SignatureMalwareScanner, validate_and_sanitize_media
from app.modules.style_assistant.catalogue import STYLE_CATALOGUE, STYLE_PRIVACY_NOTICE
from app.modules.style_assistant.schemas import (
    StyleCatalogueItem,
    StyleCatalogueResponse,
    StyleFeedbackRequest,
    StyleFeedbackResponse,
    StylePhotoAnalysisResponse,
    StyleQualityMetricsResponse,
    StyleRecommendationItem,
    StyleRecommendationRequest,
    StyleRecommendationResponse,
)


@dataclass
class _FeedbackRecord:
    style_code: str
    input_mode: str
    helpful: bool
    issue_category: str
    hair_texture: str | None
    lighting_condition: str | None
    on_device_latency_ms: int | None
    recorded_at: datetime = field(default_factory=lambda: datetime.now(UTC))


_FEEDBACK_STORE: list[_FeedbackRecord] = []


def clear_feedback_store() -> None:
    """Reset in-memory aggregate feedback store (used in tests)."""
    _FEEDBACK_STORE.clear()


class StyleAssistantService:
    """Provides style catalogue, manual matching, and non-PII quality feedback."""

    def get_catalogue(self) -> StyleCatalogueResponse:
        items = list(STYLE_CATALOGUE)
        return StyleCatalogueResponse(
            items=items,
            total=len(items),
            privacy_notice=STYLE_PRIVACY_NOTICE,
        )

    def recommend_manual(self, payload: StyleRecommendationRequest) -> StyleRecommendationResponse:
        scored: list[tuple[float, StyleCatalogueItem, list[str]]] = []

        for item in STYLE_CATALOGUE:
            score = 0.0
            weights = 0.0
            reasons: list[str] = []

            if payload.hair_texture is not None:
                weights += 0.40
                if payload.hair_texture in item.suitable_hair_textures:
                    score += 0.40
                    reasons.append(f"{payload.hair_texture.value} saç dokusuyla uyumlu")

            if payload.face_shape is not None:
                weights += 0.30
                if payload.face_shape in item.suitable_face_shapes:
                    score += 0.30
                    reasons.append(f"{payload.face_shape.value} yüz oranıyla dengeli")

            if payload.preferred_length is not None:
                weights += 0.15
                if payload.preferred_length == item.hair_length:
                    score += 0.15
                    reasons.append(f"{payload.preferred_length.value} uzunluk tercihine uygun")

            if payload.maintenance_level is not None:
                weights += 0.15
                if payload.maintenance_level == item.maintenance_level:
                    score += 0.15
                    reasons.append(f"{payload.maintenance_level.value} bakım seviyesine uygun")

            normalized = round(score / weights, 2) if weights > 0 else 0.75
            if not reasons:
                reasons.append("Genel katalog önerisi")
            scored.append((normalized, item, reasons))

        scored.sort(key=lambda entry: (-entry[0], entry[1].estimated_duration_minutes))

        recommendations = [
            StyleRecommendationItem(
                style=item,
                match_score=score,
                match_reasons=reasons,
                advisory_note=(
                    "Önerilen model bir başlangıç fikridir; saç yapınıza göre "
                    "berberinizle netleştirebilirsiniz."
                ),
            )
            for score, item, reasons in scored[: payload.limit]
        ]

        return StyleRecommendationResponse(
            recommendations=recommendations,
            input_mode="manual",
            privacy_notice=STYLE_PRIVACY_NOTICE,
        )

    def record_feedback(self, payload: StyleFeedbackRequest) -> StyleFeedbackResponse:
        valid_codes = {item.style_code for item in STYLE_CATALOGUE}
        if payload.style_code not in valid_codes:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Belirtilen saç modeli katalogda bulunamadı.",
            )

        record = _FeedbackRecord(
            style_code=payload.style_code,
            input_mode=payload.input_mode,
            helpful=payload.helpful,
            issue_category=payload.issue_category.value,
            hair_texture=payload.hair_texture.value if payload.hair_texture else None,
            lighting_condition=payload.lighting_condition,
            on_device_latency_ms=payload.on_device_latency_ms,
        )
        _FEEDBACK_STORE.append(record)

        return StyleFeedbackResponse(
            recorded=True,
            style_code=record.style_code,
            input_mode=payload.input_mode,
            helpful=record.helpful,
            recorded_at=record.recorded_at,
        )

    def analyze_photo_stateless(
        self,
        *,
        image_bytes: bytes,
        declared_mime_type: str,
        hair_texture: str | None = None,
    ) -> StylePhotoAnalysisResponse:
        """Validate magic bytes/size/malware, strip EXIF, recommend, and discard bytes."""
        settings = get_settings()
        sanitized, verified_mime, _ext = validate_and_sanitize_media(
            data=image_bytes,
            declared_mime_type=declared_mime_type,
            media_type="gallery",
            max_image_bytes=settings.media_max_image_bytes,
            max_doc_bytes=settings.media_max_doc_bytes,
            scanner=SignatureMalwareScanner(),
        )
        sanitized_len = len(sanitized)
        # Explicitly discard image bytes immediately after stateless validation/stripping.
        del sanitized

        req = StyleRecommendationRequest(limit=3)
        recommendations = self.recommend_manual(req)
        return StylePhotoAnalysisResponse(
            verified_mime_type=verified_mime,
            exif_stripped=True,
            photo_stored=False,
            server_photo_retention_seconds=0,
            sanitized_byte_size=sanitized_len,
            recommendations=recommendations,
        )

    def get_quality_metrics(self) -> StyleQualityMetricsResponse:
        total = len(_FEEDBACK_STORE)
        if total == 0:
            return StyleQualityMetricsResponse(
                total_feedback_count=0,
                helpful_count=0,
                helpful_rate=0.0,
                by_issue_category={},
                by_hair_texture_total={},
                avg_on_device_latency_ms=None,
            )

        helpful_count = sum(1 for item in _FEEDBACK_STORE if item.helpful)
        issue_counts = Counter(
            item.issue_category for item in _FEEDBACK_STORE if item.issue_category != "none"
        )
        texture_counts = Counter(
            item.hair_texture for item in _FEEDBACK_STORE if item.hair_texture is not None
        )
        latencies = [
            item.on_device_latency_ms
            for item in _FEEDBACK_STORE
            if item.on_device_latency_ms is not None
        ]
        avg_latency = round(sum(latencies) / len(latencies), 2) if latencies else None

        return StyleQualityMetricsResponse(
            total_feedback_count=total,
            helpful_count=helpful_count,
            helpful_rate=round(helpful_count / total, 4),
            by_issue_category=dict(issue_counts),
            by_hair_texture_total=dict(texture_counts),
            avg_on_device_latency_ms=avg_latency,
        )
