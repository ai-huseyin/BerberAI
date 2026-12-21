"""Domain service for Phase 08 reviews, NLP moderation, reports, blocks, and appeals."""

from __future__ import annotations

import hashlib
import logging
from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID

from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.api_standards import AppAPIError
from app.db.base import utc_now
from app.modules.admin.models import AuditLog
from app.modules.bookings.models import Booking
from app.modules.identity.models import User
from app.modules.reviews.models import (
    Review,
    ReviewAppeal,
    ReviewModeration,
    ReviewReport,
    UserBlock,
)
from app.modules.reviews.nlp import ModerationDecision, evaluate_review_text
from app.modules.reviews.schemas import (
    AdminAppealDecideRequest,
    AdminAppealDecision,
    AdminModerationQueueItem,
    AdminReportResolutionDecision,
    AdminReportResolveRequest,
    AdminReviewModerateRequest,
    AdminReviewModerationDecision,
    PublicReviewItem,
    ReviewAppealCreateRequest,
    ReviewAppealResponse,
    ReviewAuthorResponse,
    ReviewCommentEditRequest,
    ReviewCreateRequest,
    ReviewPolicyResponse,
    ReviewReportCreateRequest,
    ReviewReportResponse,
    ShopReviewsResponse,
    UserBlockResponse,
)

logger = logging.getLogger("barber.reviews")

_NLP_TO_REVIEW_STATUS: dict[ModerationDecision, str] = {
    ModerationDecision.APPROVED: "published",
    ModerationDecision.REVIEW_REQUIRED: "flagged_for_review",
    ModerationDecision.REJECTED: "rejected",
}

_NLP_TO_MODERATION_DECISION: dict[ModerationDecision, str] = {
    ModerationDecision.APPROVED: "auto_approved",
    ModerationDecision.REVIEW_REQUIRED: "flagged",
    ModerationDecision.REJECTED: "rejected",
}

_REVIEW_STATUS_TO_DECISION: dict[str, str] = {
    "published": ModerationDecision.APPROVED.value,
    "flagged_for_review": ModerationDecision.REVIEW_REQUIRED.value,
    "rejected": ModerationDecision.REJECTED.value,
    "hidden": ModerationDecision.REJECTED.value,
    "pending_moderation": ModerationDecision.REVIEW_REQUIRED.value,
}


def build_author_pseudonym(user: User | None, user_id: UUID) -> str:
    """Build a non-PII pseudonymous display label for public review views."""
    if user and user.display_name and not user.is_anonymized:
        parts = [p for p in user.display_name.strip().split() if p]
        if len(parts) >= 2:
            return f"{parts[0]} {parts[-1][0].upper()}."
        if len(parts) == 1 and len(parts[0]) >= 2:
            return f"{parts[0][0].upper()}***"
    digest = hashlib.sha256(str(user_id).encode("utf-8")).hexdigest()[:4].upper()
    return f"Müşteri #{digest}"


class ReviewService:
    """Authoritative backend service for reviews and layered moderation."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def _record_audit(
        self,
        *,
        actor_user_id: UUID | None,
        shop_id: UUID | None,
        action: str,
        entity_type: str,
        entity_id: UUID | str,
        correlation_id: str,
        before_state: dict[str, object] | None = None,
        after_state: dict[str, object] | None = None,
    ) -> None:
        # Privacy rule: never store raw comment_text in audit logs.
        self.db.add(
            AuditLog(
                actor_user_id=actor_user_id,
                shop_id=shop_id,
                action=action,
                entity_type=entity_type,
                entity_id=str(entity_id),
                correlation_id=correlation_id,
                before_state=before_state,
                after_state=after_state,
            )
        )

    def get_policy(self) -> ReviewPolicyResponse:
        return ReviewPolicyResponse(
            anonymity_notice=(
                "Herkese açık yorumlarda adınız yerine takma ad (pseudonym) gösterilir. "
                "Tam anonimlik vaat edilmez; güvenlik, kötüye kullanım denetimi ve yasal "
                "yükümlülükler kapsamında yetkili platform moderatörleri görev bazlı ve "
                "denetim izli (audit log) olarak iç inceleme kayıtlarına erişebilir."
            ),
            moderation_sla_hours={
                "flagged_review_triage": 24,
                "high_severity_report": 4,
                "standard_report": 24,
                "appeal_decision": 48,
            },
            retention_days={
                "moderation_decision_records": 730,
                "audit_logs": 730,
                "resolved_reports_and_appeals": 365,
            },
            support_contact="destek@barberplatform.local",
        )

    def create_review(
        self,
        customer_user_id: UUID,
        payload: ReviewCreateRequest,
        *,
        correlation_id: str,
    ) -> ReviewAuthorResponse:
        booking = self.db.scalar(select(Booking).where(Booking.id == payload.booking_id))
        if booking is None:
            raise AppAPIError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="BOOKING_NOT_FOUND",
                message="Booking not found.",
            )
        if booking.customer_user_id != customer_user_id:
            raise AppAPIError(
                status_code=status.HTTP_403_FORBIDDEN,
                code="FORBIDDEN",
                message="You can only review your own bookings.",
            )
        if booking.status != "completed":
            raise AppAPIError(
                status_code=status.HTTP_409_CONFLICT,
                code="BOOKING_NOT_COMPLETED",
                message="Reviews can only be submitted for completed bookings.",
            )

        existing = self.db.scalar(select(Review).where(Review.booking_id == booking.id))
        if existing is not None:
            raise AppAPIError(
                status_code=status.HTTP_409_CONFLICT,
                code="REVIEW_ALREADY_EXISTS",
                message="A review already exists for this booking.",
            )

        user = self.db.scalar(select(User).where(User.id == customer_user_id))
        pseudonym = build_author_pseudonym(user, customer_user_id)
        cleaned_comment = payload.comment_text.strip() if payload.comment_text else None
        if cleaned_comment == "":
            cleaned_comment = None

        eval_result = evaluate_review_text(cleaned_comment)
        review_status = _NLP_TO_REVIEW_STATUS[eval_result.decision]
        mod_decision = _NLP_TO_MODERATION_DECISION[eval_result.decision]

        review = Review(
            shop_id=booking.shop_id,
            booking_id=booking.id,
            customer_user_id=customer_user_id,
            staff_profile_id=booking.staff_profile_id,
            rating=payload.rating,
            comment_text=cleaned_comment,
            author_pseudonym=pseudonym,
            status=review_status,
        )
        self.db.add(review)
        self.db.flush()

        self.db.add(
            ReviewModeration(
                shop_id=booking.shop_id,
                review_id=review.id,
                decision=mod_decision,
                reason_code=eval_result.reason_code,
                nlp_score=eval_result.nlp_score,
                moderator_user_id=None,
            )
        )
        self._record_audit(
            actor_user_id=customer_user_id,
            shop_id=booking.shop_id,
            action="review.created",
            entity_type="review",
            entity_id=review.id,
            correlation_id=correlation_id,
            after_state={
                "status": review.status,
                "rating": review.rating,
                "has_comment": cleaned_comment is not None,
                "moderation_decision": eval_result.decision.value,
                "reason_code": eval_result.reason_code,
            },
        )
        logger.info(
            "review_moderated review_id=%s decision=%s reason=%s correlation_id=%s",
            review.id,
            eval_result.decision.value,
            eval_result.reason_code,
            correlation_id,
        )
        self.db.commit()
        self.db.refresh(review)

        return ReviewAuthorResponse(
            id=review.id,
            shop_id=review.shop_id,
            booking_id=review.booking_id,
            staff_profile_id=review.staff_profile_id,
            rating=review.rating,
            comment_text=review.comment_text,
            author_pseudonym=review.author_pseudonym,
            status=review.status,
            moderation_decision=eval_result.decision.value,
            moderation_reason_code=eval_result.reason_code,
            nlp_score=eval_result.nlp_score,
            created_at=review.created_at,
            updated_at=review.updated_at,
        )

    def edit_review_comment(
        self,
        customer_user_id: UUID,
        review_id: UUID,
        payload: ReviewCommentEditRequest,
        *,
        correlation_id: str,
    ) -> ReviewAuthorResponse:
        review = self.db.scalar(select(Review).where(Review.id == review_id))
        if review is None:
            raise AppAPIError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="REVIEW_NOT_FOUND",
                message="Review not found.",
            )
        if review.customer_user_id != customer_user_id:
            raise AppAPIError(
                status_code=status.HTTP_403_FORBIDDEN,
                code="FORBIDDEN",
                message="You can only edit your own review.",
            )
        if review.status == "hidden":
            raise AppAPIError(
                status_code=status.HTTP_409_CONFLICT,
                code="REVIEW_HIDDEN",
                message="Hidden reviews cannot be edited directly; submit an appeal.",
            )

        before_status = review.status
        cleaned_comment = payload.comment_text.strip() if payload.comment_text else None
        if cleaned_comment == "":
            cleaned_comment = None

        eval_result = evaluate_review_text(cleaned_comment)
        review.comment_text = cleaned_comment
        review.status = _NLP_TO_REVIEW_STATUS[eval_result.decision]

        self.db.add(
            ReviewModeration(
                shop_id=review.shop_id,
                review_id=review.id,
                decision=_NLP_TO_MODERATION_DECISION[eval_result.decision],
                reason_code=eval_result.reason_code,
                nlp_score=eval_result.nlp_score,
                moderator_user_id=None,
            )
        )
        self._record_audit(
            actor_user_id=customer_user_id,
            shop_id=review.shop_id,
            action="review.comment_resubmitted",
            entity_type="review",
            entity_id=review.id,
            correlation_id=correlation_id,
            before_state={"status": before_status},
            after_state={
                "status": review.status,
                "has_comment": cleaned_comment is not None,
                "moderation_decision": eval_result.decision.value,
                "reason_code": eval_result.reason_code,
            },
        )
        logger.info(
            "review_resubmitted review_id=%s decision=%s reason=%s correlation_id=%s",
            review.id,
            eval_result.decision.value,
            eval_result.reason_code,
            correlation_id,
        )
        self.db.commit()
        self.db.refresh(review)

        return ReviewAuthorResponse(
            id=review.id,
            shop_id=review.shop_id,
            booking_id=review.booking_id,
            staff_profile_id=review.staff_profile_id,
            rating=review.rating,
            comment_text=review.comment_text,
            author_pseudonym=review.author_pseudonym,
            status=review.status,
            moderation_decision=eval_result.decision.value,
            moderation_reason_code=eval_result.reason_code,
            nlp_score=eval_result.nlp_score,
            created_at=review.created_at,
            updated_at=review.updated_at,
        )

    def list_my_reviews(self, customer_user_id: UUID) -> list[ReviewAuthorResponse]:
        reviews = self.db.scalars(
            select(Review)
            .where(Review.customer_user_id == customer_user_id)
            .order_by(Review.created_at.desc())
        ).all()
        items: list[ReviewAuthorResponse] = []
        for rev in reviews:
            latest_mod = self.db.scalar(
                select(ReviewModeration)
                .where(ReviewModeration.review_id == rev.id)
                .order_by(ReviewModeration.decided_at.desc())
            )
            items.append(
                ReviewAuthorResponse(
                    id=rev.id,
                    shop_id=rev.shop_id,
                    booking_id=rev.booking_id,
                    staff_profile_id=rev.staff_profile_id,
                    rating=rev.rating,
                    comment_text=rev.comment_text,
                    author_pseudonym=rev.author_pseudonym,
                    status=rev.status,
                    moderation_decision=_REVIEW_STATUS_TO_DECISION.get(
                        rev.status, ModerationDecision.REVIEW_REQUIRED.value
                    ),
                    moderation_reason_code=latest_mod.reason_code if latest_mod else None,
                    nlp_score=latest_mod.nlp_score if latest_mod else None,
                    created_at=rev.created_at,
                    updated_at=rev.updated_at,
                )
            )
        return items

    def list_shop_public_reviews(
        self,
        shop_id: UUID,
        *,
        viewer_user_id: UUID | None = None,
    ) -> ShopReviewsResponse:
        blocked_ids: set[UUID] = set()
        if viewer_user_id is not None:
            blocked_ids = set(
                self.db.scalars(
                    select(UserBlock.blocked_user_id).where(
                        UserBlock.blocker_user_id == viewer_user_id
                    )
                ).all()
            )

        stmt = (
            select(Review)
            .where(Review.shop_id == shop_id, Review.status == "published")
            .order_by(Review.created_at.desc())
        )
        if blocked_ids:
            stmt = stmt.where(Review.customer_user_id.not_in(blocked_ids))

        reviews = list(self.db.scalars(stmt).all())
        avg_rating: Decimal | None = None
        if reviews:
            avg_val = sum(r.rating for r in reviews) / Decimal(len(reviews))
            avg_rating = avg_val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        return ShopReviewsResponse(
            shop_id=shop_id,
            average_rating=avg_rating,
            total_published_reviews=len(reviews),
            items=[
                PublicReviewItem(
                    id=r.id,
                    shop_id=r.shop_id,
                    staff_profile_id=r.staff_profile_id,
                    rating=r.rating,
                    comment_text=r.comment_text,
                    author_pseudonym=r.author_pseudonym,
                    created_at=r.created_at,
                )
                for r in reviews
            ],
        )

    def create_report(
        self,
        reporter_user_id: UUID,
        review_id: UUID,
        payload: ReviewReportCreateRequest,
        *,
        correlation_id: str,
    ) -> ReviewReportResponse:
        review = self.db.scalar(select(Review).where(Review.id == review_id))
        if review is None:
            raise AppAPIError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="REVIEW_NOT_FOUND",
                message="Review not found.",
            )
        report = ReviewReport(
            shop_id=review.shop_id,
            review_id=review.id,
            reporter_user_id=reporter_user_id,
            reason=payload.reason.value,
            details=payload.details.strip() if payload.details else None,
            status="open",
        )
        self.db.add(report)
        self.db.flush()
        self._record_audit(
            actor_user_id=reporter_user_id,
            shop_id=review.shop_id,
            action="review.reported",
            entity_type="review_report",
            entity_id=report.id,
            correlation_id=correlation_id,
            after_state={"review_id": str(review.id), "reason": report.reason},
        )
        self.db.commit()
        self.db.refresh(report)
        return ReviewReportResponse.model_validate(report)

    def block_review_author(
        self,
        blocker_user_id: UUID,
        review_id: UUID,
        *,
        reason: str | None,
        correlation_id: str,
    ) -> UserBlockResponse:
        review = self.db.scalar(select(Review).where(Review.id == review_id))
        if review is None:
            raise AppAPIError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="REVIEW_NOT_FOUND",
                message="Review not found.",
            )
        if review.customer_user_id == blocker_user_id:
            raise AppAPIError(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                code="CANNOT_BLOCK_SELF",
                message="You cannot block yourself.",
            )

        existing = self.db.scalar(
            select(UserBlock).where(
                UserBlock.blocker_user_id == blocker_user_id,
                UserBlock.blocked_user_id == review.customer_user_id,
            )
        )
        if existing is not None:
            return UserBlockResponse(
                id=existing.id,
                shop_id=existing.shop_id,
                reason=existing.reason,
                created_at=existing.created_at,
            )

        block = UserBlock(
            blocker_user_id=blocker_user_id,
            blocked_user_id=review.customer_user_id,
            shop_id=review.shop_id,
            reason=reason.strip() if reason else None,
        )
        self.db.add(block)
        self.db.flush()
        self._record_audit(
            actor_user_id=blocker_user_id,
            shop_id=review.shop_id,
            action="user.blocked_from_review",
            entity_type="user_block",
            entity_id=block.id,
            correlation_id=correlation_id,
            after_state={"review_id": str(review.id)},
        )
        self.db.commit()
        self.db.refresh(block)
        return UserBlockResponse(
            id=block.id,
            shop_id=block.shop_id,
            reason=block.reason,
            created_at=block.created_at,
        )

    def list_my_blocks(self, blocker_user_id: UUID) -> list[UserBlockResponse]:
        blocks = self.db.scalars(
            select(UserBlock)
            .where(UserBlock.blocker_user_id == blocker_user_id)
            .order_by(UserBlock.created_at.desc())
        ).all()
        return [
            UserBlockResponse(
                id=b.id,
                shop_id=b.shop_id,
                reason=b.reason,
                created_at=b.created_at,
            )
            for b in blocks
        ]

    def unblock(
        self,
        blocker_user_id: UUID,
        block_id: UUID,
        *,
        correlation_id: str,
    ) -> None:
        block = self.db.scalar(select(UserBlock).where(UserBlock.id == block_id))
        if block is None or block.blocker_user_id != blocker_user_id:
            raise AppAPIError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="BLOCK_NOT_FOUND",
                message="Block record not found.",
            )
        self._record_audit(
            actor_user_id=blocker_user_id,
            shop_id=block.shop_id,
            action="user.unblocked",
            entity_type="user_block",
            entity_id=block.id,
            correlation_id=correlation_id,
        )
        self.db.delete(block)
        self.db.commit()

    def create_appeal(
        self,
        appellant_user_id: UUID,
        review_id: UUID,
        payload: ReviewAppealCreateRequest,
        *,
        correlation_id: str,
    ) -> ReviewAppealResponse:
        review = self.db.scalar(select(Review).where(Review.id == review_id))
        if review is None:
            raise AppAPIError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="REVIEW_NOT_FOUND",
                message="Review not found.",
            )
        if review.customer_user_id != appellant_user_id:
            raise AppAPIError(
                status_code=status.HTTP_403_FORBIDDEN,
                code="FORBIDDEN",
                message="Only the review author can appeal this moderation decision.",
            )
        if review.status not in {"flagged_for_review", "rejected", "hidden"}:
            raise AppAPIError(
                status_code=status.HTTP_409_CONFLICT,
                code="APPEAL_NOT_ALLOWED",
                message="Only flagged, rejected, or hidden reviews can be appealed.",
            )

        appeal = ReviewAppeal(
            shop_id=review.shop_id,
            review_id=review.id,
            appellant_user_id=appellant_user_id,
            reason=payload.reason.strip(),
            status="open",
        )
        self.db.add(appeal)
        self.db.flush()
        self._record_audit(
            actor_user_id=appellant_user_id,
            shop_id=review.shop_id,
            action="review.appealed",
            entity_type="review_appeal",
            entity_id=appeal.id,
            correlation_id=correlation_id,
            after_state={"review_id": str(review.id), "status": "open"},
        )
        self.db.commit()
        self.db.refresh(appeal)
        return ReviewAppealResponse.model_validate(appeal)

    def list_moderation_queue(
        self, *, status_filter: str | None = "flagged_for_review"
    ) -> list[AdminModerationQueueItem]:
        stmt = select(Review).order_by(Review.created_at.asc())
        if status_filter:
            stmt = stmt.where(Review.status == status_filter)
        reviews = self.db.scalars(stmt).all()
        items: list[AdminModerationQueueItem] = []
        for rev in reviews:
            latest_mod = self.db.scalar(
                select(ReviewModeration)
                .where(ReviewModeration.review_id == rev.id)
                .order_by(ReviewModeration.decided_at.desc())
            )
            items.append(
                AdminModerationQueueItem(
                    id=rev.id,
                    shop_id=rev.shop_id,
                    booking_id=rev.booking_id,
                    staff_profile_id=rev.staff_profile_id,
                    rating=rev.rating,
                    comment_text=rev.comment_text,
                    author_pseudonym=rev.author_pseudonym,
                    status=rev.status,
                    latest_reason_code=latest_mod.reason_code if latest_mod else None,
                    latest_nlp_score=latest_mod.nlp_score if latest_mod else None,
                    created_at=rev.created_at,
                )
            )
        return items

    def admin_moderate_review(
        self,
        admin_user_id: UUID,
        review_id: UUID,
        payload: AdminReviewModerateRequest,
        *,
        correlation_id: str,
    ) -> AdminModerationQueueItem:
        review = self.db.scalar(select(Review).where(Review.id == review_id))
        if review is None:
            raise AppAPIError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="REVIEW_NOT_FOUND",
                message="Review not found.",
            )
        before_status = review.status
        if payload.decision == AdminReviewModerationDecision.APPROVED:
            review.status = "published"
            mod_decision = "approved"
        elif payload.decision == AdminReviewModerationDecision.REJECTED:
            review.status = "rejected"
            mod_decision = "rejected"
        else:
            review.status = "hidden"
            mod_decision = "rejected"

        reason_code = payload.reason_code or f"admin_{payload.decision.value}"
        self.db.add(
            ReviewModeration(
                shop_id=review.shop_id,
                review_id=review.id,
                decision=mod_decision,
                reason_code=reason_code,
                nlp_score=None,
                moderator_user_id=admin_user_id,
            )
        )
        self._record_audit(
            actor_user_id=admin_user_id,
            shop_id=review.shop_id,
            action="admin.review.moderated",
            entity_type="review",
            entity_id=review.id,
            correlation_id=correlation_id,
            before_state={"status": before_status},
            after_state={"status": review.status, "reason_code": reason_code},
        )
        self.db.commit()
        self.db.refresh(review)

        latest_mod = self.db.scalar(
            select(ReviewModeration)
            .where(ReviewModeration.review_id == review.id)
            .order_by(ReviewModeration.decided_at.desc())
        )
        return AdminModerationQueueItem(
            id=review.id,
            shop_id=review.shop_id,
            booking_id=review.booking_id,
            staff_profile_id=review.staff_profile_id,
            rating=review.rating,
            comment_text=review.comment_text,
            author_pseudonym=review.author_pseudonym,
            status=review.status,
            latest_reason_code=latest_mod.reason_code if latest_mod else None,
            latest_nlp_score=latest_mod.nlp_score if latest_mod else None,
            created_at=review.created_at,
        )

    def list_review_reports(
        self, *, status_filter: str | None = None
    ) -> list[ReviewReportResponse]:
        stmt = select(ReviewReport).order_by(ReviewReport.created_at.desc())
        if status_filter:
            stmt = stmt.where(ReviewReport.status == status_filter)
        reports = self.db.scalars(stmt).all()
        return [ReviewReportResponse.model_validate(r) for r in reports]

    def resolve_review_report(
        self,
        admin_user_id: UUID,
        report_id: UUID,
        payload: AdminReportResolveRequest,
        *,
        correlation_id: str,
    ) -> ReviewReportResponse:
        report = self.db.scalar(select(ReviewReport).where(ReviewReport.id == report_id))
        if report is None:
            raise AppAPIError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="REVIEW_REPORT_NOT_FOUND",
                message="Review report not found.",
            )
        before_status = report.status
        report.status = payload.decision.value
        report.resolution_note = payload.resolution_note
        report.resolved_by_user_id = admin_user_id
        report.resolved_at = utc_now()

        if (
            payload.decision == AdminReportResolutionDecision.RESOLVED_ACTION_TAKEN
            and payload.hide_review
        ):
            review = self.db.scalar(select(Review).where(Review.id == report.review_id))
            if review is not None:
                review.status = "hidden"
                self.db.add(
                    ReviewModeration(
                        shop_id=review.shop_id,
                        review_id=review.id,
                        decision="rejected",
                        reason_code="report_action_hidden",
                        moderator_user_id=admin_user_id,
                    )
                )

        self._record_audit(
            actor_user_id=admin_user_id,
            shop_id=report.shop_id,
            action="admin.review_report.resolved",
            entity_type="review_report",
            entity_id=report.id,
            correlation_id=correlation_id,
            before_state={"status": before_status},
            after_state={"status": report.status, "hide_review": payload.hide_review},
        )
        self.db.commit()
        self.db.refresh(report)
        return ReviewReportResponse.model_validate(report)

    def list_review_appeals(
        self, *, status_filter: str | None = None
    ) -> list[ReviewAppealResponse]:
        stmt = select(ReviewAppeal).order_by(ReviewAppeal.created_at.desc())
        if status_filter:
            stmt = stmt.where(ReviewAppeal.status == status_filter)
        appeals = self.db.scalars(stmt).all()
        return [ReviewAppealResponse.model_validate(a) for a in appeals]

    def decide_review_appeal(
        self,
        admin_user_id: UUID,
        appeal_id: UUID,
        payload: AdminAppealDecideRequest,
        *,
        correlation_id: str,
    ) -> ReviewAppealResponse:
        appeal = self.db.scalar(select(ReviewAppeal).where(ReviewAppeal.id == appeal_id))
        if appeal is None:
            raise AppAPIError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="REVIEW_APPEAL_NOT_FOUND",
                message="Review appeal not found.",
            )
        before_status = appeal.status
        appeal.status = payload.decision.value
        appeal.resolution_note = payload.resolution_note
        appeal.decided_by_user_id = admin_user_id
        appeal.decided_at = utc_now()

        review = self.db.scalar(select(Review).where(Review.id == appeal.review_id))
        if review is not None:
            if payload.decision == AdminAppealDecision.UPHELD:
                review.status = "published"
                self.db.add(
                    ReviewModeration(
                        shop_id=review.shop_id,
                        review_id=review.id,
                        decision="approved",
                        reason_code="appeal_upheld",
                        moderator_user_id=admin_user_id,
                    )
                )
            else:
                self.db.add(
                    ReviewModeration(
                        shop_id=review.shop_id,
                        review_id=review.id,
                        decision="rejected",
                        reason_code="appeal_rejected",
                        moderator_user_id=admin_user_id,
                    )
                )

        self._record_audit(
            actor_user_id=admin_user_id,
            shop_id=appeal.shop_id,
            action="admin.review_appeal.decided",
            entity_type="review_appeal",
            entity_id=appeal.id,
            correlation_id=correlation_id,
            before_state={"status": before_status},
            after_state={"status": appeal.status},
        )
        self.db.commit()
        self.db.refresh(appeal)
        return ReviewAppealResponse.model_validate(appeal)
