"""Pydantic schemas for Phase 13 AI Style Assistant (no photo or biometric storage)."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class FaceShape(StrEnum):
    """Supported coarse face shape categories for non-biometric style matching."""

    OVAL = "oval"
    ROUND = "round"
    SQUARE = "square"
    HEART = "heart"
    DIAMOND = "diamond"
    OBLONG = "oblong"


class HairTexture(StrEnum):
    """Supported hair texture categories."""

    STRAIGHT = "straight"
    WAVY = "wavy"
    CURLY = "curly"
    COILY = "coily"


class HairLength(StrEnum):
    """Target hair length categories."""

    SHORT = "short"
    MEDIUM = "medium"
    LONG = "long"


class MaintenanceLevel(StrEnum):
    """Daily styling effort required."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class StyleCatalogueItem(BaseModel):
    """Curated hair style entry in the platform catalogue."""

    style_code: str = Field(min_length=2, max_length=64)
    name: str = Field(min_length=2, max_length=120)
    short_description: str = Field(min_length=4, max_length=280)
    suitable_face_shapes: list[FaceShape] = Field(min_length=1)
    suitable_hair_textures: list[HairTexture] = Field(min_length=1)
    hair_length: HairLength
    maintenance_level: MaintenanceLevel
    estimated_duration_minutes: int = Field(ge=10, le=180)
    suggested_service_category: str = Field(min_length=2, max_length=64)
    barber_notes_template: str = Field(min_length=4, max_length=240)
    tags: list[str] = Field(default_factory=list)


class StylePrivacyNotice(BaseModel):
    """Machine-readable privacy & limitation notice returned with catalogue/recommendations."""

    purpose: str
    data_processed: str
    server_photo_retention_seconds: int = Field(default=0, ge=0, le=0)
    face_recognition_enabled: bool = False
    sensitive_attribute_inference_enabled: bool = False
    disclaimer: str


class StyleCatalogueResponse(BaseModel):
    """Full hair style catalogue with privacy and limitation notice."""

    items: list[StyleCatalogueItem]
    total: int = Field(ge=0)
    privacy_notice: StylePrivacyNotice


class StyleRecommendationRequest(BaseModel):
    """Manual / non-PII preference request. Rejects extra fields such as photos or biometrics."""

    model_config = ConfigDict(extra="forbid")

    face_shape: FaceShape | None = None
    hair_texture: HairTexture | None = None
    preferred_length: HairLength | None = None
    maintenance_level: MaintenanceLevel | None = None
    limit: int = Field(default=5, ge=1, le=12)


class StyleRecommendationItem(BaseModel):
    """Single advisory recommendation item."""

    style: StyleCatalogueItem
    match_score: float = Field(ge=0.0, le=1.0)
    match_reasons: list[str] = Field(default_factory=list)
    advisory_note: str


class StyleRecommendationResponse(BaseModel):
    """Advisory recommendations with explicit non-authoritative disclaimer."""

    recommendations: list[StyleRecommendationItem]
    input_mode: Literal["manual"] = "manual"
    privacy_notice: StylePrivacyNotice


class FeedbackIssueCategory(StrEnum):
    """Non-sensitive quality/error categories for style recommendation feedback."""

    NONE = "none"
    LIGHTING_ISSUE = "lighting_issue"
    TEXTURE_MISMATCH = "texture_mismatch"
    FACE_SHAPE_MISMATCH = "face_shape_mismatch"
    CAMERA_QUALITY = "camera_quality"
    NOT_MY_STYLE = "not_my_style"
    OTHER = "other"


class StyleFeedbackRequest(BaseModel):
    """Aggregate quality feedback payload (strictly no photos, biometrics, or sensitive traits)."""

    model_config = ConfigDict(extra="forbid")

    style_code: str = Field(min_length=2, max_length=64)
    input_mode: Literal["manual", "on_device"]
    helpful: bool
    issue_category: FeedbackIssueCategory = FeedbackIssueCategory.NONE
    hair_texture: HairTexture | None = None
    lighting_condition: Literal["low", "normal", "bright"] | None = None
    on_device_latency_ms: int | None = Field(default=None, ge=0, le=60000)


class StyleFeedbackResponse(BaseModel):
    """Confirmation for recorded non-PII quality feedback."""

    recorded: bool = True
    style_code: str
    input_mode: Literal["manual", "on_device"]
    helpful: bool
    recorded_at: datetime


class StyleQualityMetricsResponse(BaseModel):
    """Aggregate quality and error metrics for monitoring recommendation accuracy."""

    total_feedback_count: int = Field(ge=0)
    helpful_count: int = Field(ge=0)
    helpful_rate: float = Field(ge=0.0, le=1.0)
    by_issue_category: dict[str, int] = Field(default_factory=dict)
    by_hair_texture_total: dict[str, int] = Field(default_factory=dict)
    avg_on_device_latency_ms: float | None = Field(default=None, ge=0.0)


class StylePhotoAnalysisRequest(BaseModel):
    """Stateless face-photo analysis request (base64 payload, never persisted)."""

    model_config = ConfigDict(extra="forbid")

    image_base64: str = Field(min_length=4, max_length=10_000_000)
    declared_mime_type: str = Field(min_length=5, max_length=64)


class StylePhotoAnalysisResponse(BaseModel):
    """Stateless face-photo validation & style hint response (zero server retention)."""

    verified_mime_type: str
    exif_stripped: bool = True
    photo_stored: bool = False
    server_photo_retention_seconds: int = Field(default=0, ge=0, le=0)
    sanitized_byte_size: int = Field(ge=1)
    recommendations: StyleRecommendationResponse
