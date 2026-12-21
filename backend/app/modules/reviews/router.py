"""FastAPI routers for Phase 08 reviews, moderation queue, reports, blocks, and appeals."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Request, Response, status
from sqlalchemy.orm import Session

from app.core.api_standards import get_correlation_id
from app.core.config import Settings, get_settings
from app.db.session import get_db_session
from app.modules.identity.dependencies import (
    AuthContext,
    get_auth_context,
    require_platform_roles,
)
from app.modules.reviews.schemas import (
    AdminAppealDecideRequest,
    AdminModerationQueueItem,
    AdminReportResolveRequest,
    AdminReviewModerateRequest,
    ReviewAppealCreateRequest,
    ReviewAppealResponse,
    ReviewAuthorResponse,
    ReviewCommentEditRequest,
    ReviewCreateRequest,
    ReviewPolicyResponse,
    ReviewReportCreateRequest,
    ReviewReportResponse,
    ShopReviewsResponse,
    UserBlockRequest,
    UserBlockResponse,
)
from app.modules.reviews.service import ReviewService

reviews_router = APIRouter(tags=["reviews"])
admin_reviews_router = APIRouter(prefix="/admin", tags=["admin-reviews"])


def get_review_service(
    db: Annotated[Session, Depends(get_db_session)],
) -> ReviewService:
    return ReviewService(db=db)


def get_optional_viewer_id(
    db: Annotated[Session, Depends(get_db_session)],
    settings: Annotated[Settings, Depends(get_settings)],
    authorization: Annotated[str | None, Header()] = None,
) -> UUID | None:
    if not authorization:
        return None
    return get_auth_context(db=db, settings=settings, authorization=authorization).user.id


@reviews_router.get(
    "/reviews/policy",
    response_model=ReviewPolicyResponse,
    summary="Return review anonymity notice, moderation SLA, and retention policy",
)
def get_review_policy(
    service: Annotated[ReviewService, Depends(get_review_service)],
) -> ReviewPolicyResponse:
    return service.get_policy()


@reviews_router.post(
    "/reviews",
    status_code=status.HTTP_201_CREATED,
    response_model=ReviewAuthorResponse,
    summary="Create a review for a completed booking with backend NLP moderation",
)
def create_review(
    payload: ReviewCreateRequest,
    request: Request,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    service: Annotated[ReviewService, Depends(get_review_service)],
) -> ReviewAuthorResponse:
    return service.create_review(
        auth.user.id,
        payload,
        correlation_id=get_correlation_id(request),
    )


@reviews_router.patch(
    "/reviews/{review_id}/comment",
    response_model=ReviewAuthorResponse,
    summary="Edit and resubmit comment text for NLP moderation",
)
def edit_review_comment(
    review_id: UUID,
    payload: ReviewCommentEditRequest,
    request: Request,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    service: Annotated[ReviewService, Depends(get_review_service)],
) -> ReviewAuthorResponse:
    return service.edit_review_comment(
        auth.user.id,
        review_id,
        payload,
        correlation_id=get_correlation_id(request),
    )


@reviews_router.get(
    "/reviews/mine",
    response_model=list[ReviewAuthorResponse],
    summary="List the authenticated customer's reviews and moderation statuses",
)
def list_my_reviews(
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    service: Annotated[ReviewService, Depends(get_review_service)],
) -> list[ReviewAuthorResponse]:
    return service.list_my_reviews(auth.user.id)


@reviews_router.get(
    "/shops/{shop_id}/reviews",
    response_model=ShopReviewsResponse,
    summary="List published shop reviews with pseudonymous authors (filtering blocked users)",
)
def list_shop_reviews(
    shop_id: UUID,
    service: Annotated[ReviewService, Depends(get_review_service)],
    viewer_user_id: Annotated[UUID | None, Depends(get_optional_viewer_id)] = None,
) -> ShopReviewsResponse:
    return service.list_shop_public_reviews(shop_id, viewer_user_id=viewer_user_id)


@reviews_router.post(
    "/reviews/{review_id}/reports",
    status_code=status.HTTP_201_CREATED,
    response_model=ReviewReportResponse,
    summary="Report an abusive, fake, or PII-leaking review",
)
def report_review(
    review_id: UUID,
    payload: ReviewReportCreateRequest,
    request: Request,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    service: Annotated[ReviewService, Depends(get_review_service)],
) -> ReviewReportResponse:
    return service.create_report(
        auth.user.id,
        review_id,
        payload,
        correlation_id=get_correlation_id(request),
    )


@reviews_router.post(
    "/reviews/{review_id}/block-author",
    status_code=status.HTTP_201_CREATED,
    response_model=UserBlockResponse,
    summary="Block the author of a review so their reviews are hidden for you",
)
def block_review_author(
    review_id: UUID,
    request: Request,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    service: Annotated[ReviewService, Depends(get_review_service)],
    payload: UserBlockRequest | None = None,
) -> UserBlockResponse:
    return service.block_review_author(
        auth.user.id,
        review_id,
        reason=payload.reason if payload else None,
        correlation_id=get_correlation_id(request),
    )


@reviews_router.get(
    "/reviews/blocks",
    response_model=list[UserBlockResponse],
    summary="List active user blocks created by the caller",
)
def list_my_blocks(
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    service: Annotated[ReviewService, Depends(get_review_service)],
) -> list[UserBlockResponse]:
    return service.list_my_blocks(auth.user.id)


@reviews_router.delete(
    "/reviews/blocks/{block_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Remove a user block",
)
def delete_my_block(
    block_id: UUID,
    request: Request,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    service: Annotated[ReviewService, Depends(get_review_service)],
) -> Response:
    service.unblock(auth.user.id, block_id, correlation_id=get_correlation_id(request))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@reviews_router.post(
    "/reviews/{review_id}/appeals",
    status_code=status.HTTP_201_CREATED,
    response_model=ReviewAppealResponse,
    summary="Appeal a flagged, rejected, or hidden review moderation decision",
)
def appeal_review(
    review_id: UUID,
    payload: ReviewAppealCreateRequest,
    request: Request,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    service: Annotated[ReviewService, Depends(get_review_service)],
) -> ReviewAppealResponse:
    return service.create_appeal(
        auth.user.id,
        review_id,
        payload,
        correlation_id=get_correlation_id(request),
    )


@admin_reviews_router.get(
    "/reviews/moderation-queue",
    response_model=list[AdminModerationQueueItem],
    summary="List reviews queued for human moderation (platform_admin + MFA)",
)
def admin_list_moderation_queue(
    _admin: Annotated[AuthContext, Depends(require_platform_roles("platform_admin"))],
    service: Annotated[ReviewService, Depends(get_review_service)],
    status_filter: str | None = Query(default="flagged_for_review", alias="status"),
) -> list[AdminModerationQueueItem]:
    return service.list_moderation_queue(status_filter=status_filter)


@admin_reviews_router.post(
    "/reviews/{review_id}/moderate",
    response_model=AdminModerationQueueItem,
    summary="Approve, reject, or hide a review (platform_admin + MFA)",
)
def admin_moderate_review(
    review_id: UUID,
    payload: AdminReviewModerateRequest,
    request: Request,
    admin: Annotated[AuthContext, Depends(require_platform_roles("platform_admin"))],
    service: Annotated[ReviewService, Depends(get_review_service)],
) -> AdminModerationQueueItem:
    return service.admin_moderate_review(
        admin.user.id,
        review_id,
        payload,
        correlation_id=get_correlation_id(request),
    )


@admin_reviews_router.get(
    "/review-reports",
    response_model=list[ReviewReportResponse],
    summary="List review abuse reports (platform_admin + MFA)",
)
def admin_list_review_reports(
    _admin: Annotated[AuthContext, Depends(require_platform_roles("platform_admin"))],
    service: Annotated[ReviewService, Depends(get_review_service)],
    status_filter: str | None = Query(default=None, alias="status"),
) -> list[ReviewReportResponse]:
    return service.list_review_reports(status_filter=status_filter)


@admin_reviews_router.post(
    "/review-reports/{report_id}/resolve",
    response_model=ReviewReportResponse,
    summary="Resolve or dismiss a review report (platform_admin + MFA)",
)
def admin_resolve_review_report(
    report_id: UUID,
    payload: AdminReportResolveRequest,
    request: Request,
    admin: Annotated[AuthContext, Depends(require_platform_roles("platform_admin"))],
    service: Annotated[ReviewService, Depends(get_review_service)],
) -> ReviewReportResponse:
    return service.resolve_review_report(
        admin.user.id,
        report_id,
        payload,
        correlation_id=get_correlation_id(request),
    )


@admin_reviews_router.get(
    "/review-appeals",
    response_model=list[ReviewAppealResponse],
    summary="List review moderation appeals (platform_admin + MFA)",
)
def admin_list_review_appeals(
    _admin: Annotated[AuthContext, Depends(require_platform_roles("platform_admin"))],
    service: Annotated[ReviewService, Depends(get_review_service)],
    status_filter: str | None = Query(default=None, alias="status"),
) -> list[ReviewAppealResponse]:
    return service.list_review_appeals(status_filter=status_filter)


@admin_reviews_router.post(
    "/review-appeals/{appeal_id}/decide",
    response_model=ReviewAppealResponse,
    summary="Uphold or reject a review appeal (platform_admin + MFA)",
)
def admin_decide_review_appeal(
    appeal_id: UUID,
    payload: AdminAppealDecideRequest,
    request: Request,
    admin: Annotated[AuthContext, Depends(require_platform_roles("platform_admin"))],
    service: Annotated[ReviewService, Depends(get_review_service)],
) -> ReviewAppealResponse:
    return service.decide_review_appeal(
        admin.user.id,
        appeal_id,
        payload,
        correlation_id=get_correlation_id(request),
    )
