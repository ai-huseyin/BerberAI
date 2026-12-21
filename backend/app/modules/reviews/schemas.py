"""Pydantic schemas for Phase 08 reviews, NLP moderation, reports, blocks, and appeals."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ReviewStatus(StrEnum):
    """Persisted review lifecycle statuses."""

    PENDING_MODERATION = "pending_moderation"
    PUBLISHED = "published"
    FLAGGED_FOR_REVIEW = "flagged_for_review"
    REJECTED = "rejected"
    HIDDEN = "hidden"


class ReviewReportReason(StrEnum):
    """Supported reasons for reporting a review."""

    PROFANITY = "profanity"
    HARASSMENT = "harassment"
    SPAM = "spam"
    FAKE_REVIEW = "fake_review"
    PII_LEAK = "pii_leak"
    OTHER = "other"


class AdminReviewModerationDecision(StrEnum):
    """Human moderator decisions on a queued review."""

    APPROVED = "approved"
    REJECTED = "rejected"
    HIDDEN = "hidden"


class AdminReportResolutionDecision(StrEnum):
    """Human moderator decisions on a review report."""

    RESOLVED_ACTION_TAKEN = "resolved_action_taken"
    DISMISSED = "dismissed"


class AdminAppealDecision(StrEnum):
    """Human moderator decisions on a review appeal."""

    UPHELD = "upheld"
    REJECTED = "rejected"


class ReviewCreateRequest(BaseModel):
    """Customer request to create a review for a completed booking."""

    booking_id: UUID
    rating: int = Field(ge=1, le=5)
    comment_text: str | None = Field(default=None, max_length=1000)


class ReviewCommentEditRequest(BaseModel):
    """Customer request to edit & resubmit comment text (separate from rating)."""

    comment_text: str | None = Field(default=None, max_length=1000)


class ReviewAuthorResponse(BaseModel):
    """Author-facing review representation including moderation status and guidance."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    shop_id: UUID
    booking_id: UUID
    staff_profile_id: UUID
    rating: int
    comment_text: str | None
    author_pseudonym: str
    status: str
    moderation_decision: str
    moderation_reason_code: str | None = None
    nlp_score: Decimal | None = None
    created_at: datetime
    updated_at: datetime


class PublicReviewItem(BaseModel):
    """Publicly visible review item without exposing customer_user_id."""

    id: UUID
    shop_id: UUID
    staff_profile_id: UUID
    rating: int
    comment_text: str | None
    author_pseudonym: str
    created_at: datetime


class ShopReviewsResponse(BaseModel):
    """Public shop review summary and published review list."""

    shop_id: UUID
    average_rating: Decimal | None
    total_published_reviews: int
    items: list[PublicReviewItem]


class ReviewReportCreateRequest(BaseModel):
    """Authenticated user request to report a review."""

    reason: ReviewReportReason
    details: str | None = Field(default=None, max_length=500)


class ReviewReportResponse(BaseModel):
    """Review report response."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    shop_id: UUID
    review_id: UUID
    reason: str
    details: str | None
    status: str
    resolution_note: str | None
    resolved_at: datetime | None
    created_at: datetime


class UserBlockRequest(BaseModel):
    """Optional reason when blocking a review author."""

    reason: str | None = Field(default=None, max_length=240)


class UserBlockResponse(BaseModel):
    """Opaque block confirmation without leaking internal user identifiers."""

    id: UUID
    shop_id: UUID | None
    reason: str | None
    created_at: datetime


class ReviewAppealCreateRequest(BaseModel):
    """Author appeal request against flagged/rejected/hidden review."""

    reason: str = Field(min_length=5, max_length=500)


class ReviewAppealResponse(BaseModel):
    """Review appeal representation."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    shop_id: UUID
    review_id: UUID
    reason: str
    status: str
    resolution_note: str | None
    decided_at: datetime | None
    created_at: datetime


class AdminModerationQueueItem(BaseModel):
    """Internal moderation queue item for platform_admin + MFA."""

    id: UUID
    shop_id: UUID
    booking_id: UUID
    staff_profile_id: UUID
    rating: int
    comment_text: str | None
    author_pseudonym: str
    status: str
    latest_reason_code: str | None
    latest_nlp_score: Decimal | None
    created_at: datetime


class AdminReviewModerateRequest(BaseModel):
    """Admin decision on a queued review."""

    decision: AdminReviewModerationDecision
    reason_code: str | None = Field(default=None, max_length=64)


class AdminReportResolveRequest(BaseModel):
    """Admin decision on a review report."""

    decision: AdminReportResolutionDecision
    resolution_note: str | None = Field(default=None, max_length=500)
    hide_review: bool = False


class AdminAppealDecideRequest(BaseModel):
    """Admin decision on a review appeal."""

    decision: AdminAppealDecision
    resolution_note: str | None = Field(default=None, max_length=500)


class ReviewPolicyResponse(BaseModel):
    """Public moderation SLA, retention, support, and anonymity notice."""

    anonymity_notice: str
    moderation_sla_hours: dict[str, int]
    retention_days: dict[str, int]
    support_contact: str
