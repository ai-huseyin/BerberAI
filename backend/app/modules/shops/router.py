"""FastAPI routers for Phase 04 shops, staff, invitations, media, and moderation."""

from __future__ import annotations

from functools import lru_cache
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy.orm import Session

from app.core.api_standards import AppAPIError, PaginationMeta
from app.core.config import Settings, get_settings
from app.db.session import get_db_session
from app.modules.identity.dependencies import (
    AuthContext,
    get_auth_context,
    require_platform_roles,
    require_shop_membership,
)
from app.modules.shops.media import (
    InMemoryObjectStorage,
    MalwareScanner,
    ObjectStorage,
    SignatureMalwareScanner,
    verify_signed_media_url,
)
from app.modules.shops.models import ShopMembership
from app.modules.shops.schemas import (
    AdminShopApprovalRequest,
    AdminShopReportResolveRequest,
    MyShopMembershipResponse,
    OwnershipTransferRequest,
    ShopCloseRequest,
    ShopCreateRequest,
    ShopInternalResponse,
    ShopLocationUpdateRequest,
    ShopMediaResponse,
    ShopMediaUploadRequest,
    ShopMemberResponse,
    ShopPublicDetail,
    ShopPublicPage,
    ShopReportCreateRequest,
    ShopReportResponse,
    ShopUpdateRequest,
    StaffInviteAcceptRequest,
    StaffInviteCreateRequest,
    StaffInviteCreateResponse,
    StaffProfileUpdateRequest,
)
from app.modules.shops.service import ShopService

shops_router = APIRouter(prefix="/shops", tags=["shops"])
media_router = APIRouter(prefix="/media", tags=["media"])
admin_shops_router = APIRouter(prefix="/admin", tags=["admin-shops"])


@lru_cache(maxsize=1)
def get_object_storage() -> ObjectStorage:
    return InMemoryObjectStorage()


@lru_cache(maxsize=1)
def get_malware_scanner() -> MalwareScanner:
    return SignatureMalwareScanner()


def get_shop_service(
    db: Annotated[Session, Depends(get_db_session)],
    settings: Annotated[Settings, Depends(get_settings)],
    storage: Annotated[ObjectStorage, Depends(get_object_storage)],
    scanner: Annotated[MalwareScanner, Depends(get_malware_scanner)],
) -> ShopService:
    return ShopService(db=db, settings=settings, storage=storage, malware_scanner=scanner)


def _cid(request: Request) -> str:
    return str(getattr(request.state, "correlation_id", "unknown"))


# --- Public Shop Discovery ---


@shops_router.get(
    "",
    response_model=ShopPublicPage,
    summary="List approved public barber shops",
)
def list_public_shops(
    service: Annotated[ShopService, Depends(get_shop_service)],
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    city: str | None = Query(default=None, max_length=80),
    district: str | None = Query(default=None, max_length=80),
) -> ShopPublicPage:
    items, total = service.list_public_shops(
        page=page,
        page_size=page_size,
        city=city,
        district=district,
    )
    return ShopPublicPage(
        items=items,
        pagination=PaginationMeta(
            total=total,
            page=page,
            page_size=page_size,
            has_next=(page * page_size) < total,
        ),
    )


@shops_router.get(
    "/me/memberships",
    response_model=list[MyShopMembershipResponse],
    summary="List all shop memberships for the current user (supports multi-shop staff)",
)
def list_my_memberships(
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    service: Annotated[ShopService, Depends(get_shop_service)],
) -> list[MyShopMembershipResponse]:
    return service.list_my_memberships(user_id=auth.user.id)


@shops_router.post(
    "/invitations/accept",
    response_model=ShopMemberResponse,
    summary="Accept a single-use, time-limited shop staff/manager invitation",
)
def accept_staff_invitation(
    payload: StaffInviteAcceptRequest,
    request: Request,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    service: Annotated[ShopService, Depends(get_shop_service)],
) -> ShopMemberResponse:
    return service.accept_staff_invitation(
        user_id=auth.user.id,
        payload=payload,
        correlation_id=_cid(request),
    )


@shops_router.get(
    "/{shop_id}",
    response_model=ShopPublicDetail,
    summary="Get customer-facing shop profile (only publishable fields)",
)
def get_public_shop(
    shop_id: UUID,
    service: Annotated[ShopService, Depends(get_shop_service)],
) -> ShopPublicDetail:
    return service.get_public_shop(shop_id=shop_id)


# --- Shop Creation & Management ---


@shops_router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=ShopInternalResponse,
    summary="Create a new barber shop in draft status",
)
def create_shop(
    payload: ShopCreateRequest,
    request: Request,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    service: Annotated[ShopService, Depends(get_shop_service)],
) -> ShopInternalResponse:
    return service.create_shop(
        owner_user_id=auth.user.id,
        payload=payload,
        correlation_id=_cid(request),
    )


@shops_router.get(
    "/{shop_id}/manage",
    response_model=ShopInternalResponse,
    summary="Get internal shop management details (owner/manager only)",
)
def get_internal_shop(
    shop_id: UUID,
    membership: Annotated[ShopMembership, Depends(require_shop_membership({"owner", "manager"}))],
    service: Annotated[ShopService, Depends(get_shop_service)],
) -> ShopInternalResponse:
    return service.get_internal_shop(shop_id=shop_id, membership=membership)


@shops_router.patch(
    "/{shop_id}",
    response_model=ShopInternalResponse,
    summary="Update shop profile details (owner/manager)",
)
def update_shop_profile(
    shop_id: UUID,
    payload: ShopUpdateRequest,
    request: Request,
    membership: Annotated[ShopMembership, Depends(require_shop_membership({"owner", "manager"}))],
    service: Annotated[ShopService, Depends(get_shop_service)],
) -> ShopInternalResponse:
    return service.update_shop_profile(
        shop_id=shop_id,
        membership=membership,
        payload=payload,
        correlation_id=_cid(request),
    )


@shops_router.patch(
    "/{shop_id}/location",
    response_model=ShopInternalResponse,
    summary="Update shop address and GPS/manual-pin coordinates",
)
def update_shop_location(
    shop_id: UUID,
    payload: ShopLocationUpdateRequest,
    request: Request,
    membership: Annotated[ShopMembership, Depends(require_shop_membership({"owner", "manager"}))],
    service: Annotated[ShopService, Depends(get_shop_service)],
) -> ShopInternalResponse:
    return service.update_shop_location(
        shop_id=shop_id,
        membership=membership,
        payload=payload,
        correlation_id=_cid(request),
    )


@shops_router.post(
    "/{shop_id}/submit-review",
    response_model=ShopInternalResponse,
    summary="Submit draft shop for admin review",
)
def submit_shop_for_review(
    shop_id: UUID,
    request: Request,
    membership: Annotated[ShopMembership, Depends(require_shop_membership({"owner"}))],
    service: Annotated[ShopService, Depends(get_shop_service)],
) -> ShopInternalResponse:
    return service.submit_for_review(
        shop_id=shop_id,
        membership=membership,
        correlation_id=_cid(request),
    )


@shops_router.post(
    "/{shop_id}/transfer-ownership",
    response_model=ShopInternalResponse,
    summary="Transfer shop ownership to another active member (requires owner MFA step-up)",
)
def transfer_ownership(
    shop_id: UUID,
    payload: OwnershipTransferRequest,
    request: Request,
    membership: Annotated[
        ShopMembership,
        Depends(require_shop_membership({"owner"}, require_owner_step_up=True)),
    ],
    service: Annotated[ShopService, Depends(get_shop_service)],
) -> ShopInternalResponse:
    return service.transfer_ownership(
        shop_id=shop_id,
        owner_membership=membership,
        target_user_id=payload.target_user_id,
        correlation_id=_cid(request),
    )


@shops_router.post(
    "/{shop_id}/close",
    response_model=ShopInternalResponse,
    summary="Close shop and deactivate staff bookability (requires owner MFA step-up)",
)
def close_shop(
    shop_id: UUID,
    payload: ShopCloseRequest,
    request: Request,
    membership: Annotated[
        ShopMembership,
        Depends(require_shop_membership({"owner"}, require_owner_step_up=True)),
    ],
    service: Annotated[ShopService, Depends(get_shop_service)],
) -> ShopInternalResponse:
    return service.close_shop(
        shop_id=shop_id,
        owner_membership=membership,
        reason=payload.reason,
        correlation_id=_cid(request),
    )


# --- Secure Media Upload & Signed Access ---


@shops_router.post(
    "/{shop_id}/media",
    status_code=status.HTTP_201_CREATED,
    response_model=ShopMediaResponse,
    summary="Upload and sanitize shop photo or verification document",
)
def upload_shop_media(
    shop_id: UUID,
    payload: ShopMediaUploadRequest,
    request: Request,
    membership: Annotated[ShopMembership, Depends(require_shop_membership({"owner", "manager"}))],
    service: Annotated[ShopService, Depends(get_shop_service)],
) -> ShopMediaResponse:
    return service.upload_media(
        shop_id=shop_id,
        membership=membership,
        payload=payload,
        correlation_id=_cid(request),
    )


@media_router.get(
    "/signed/{storage_key:path}",
    summary="Serve object storage media via time-limited HMAC signed URL",
)
def get_signed_media(
    storage_key: str,
    exp: int = Query(...),
    sig: str = Query(..., min_length=64, max_length=64),
    settings: Annotated[Settings, Depends(get_settings)] = ...,  # type: ignore[assignment]
    storage: Annotated[ObjectStorage, Depends(get_object_storage)] = ...,  # type: ignore[assignment]
) -> Response:
    verify_signed_media_url(
        storage_key=storage_key,
        expires_ts=exp,
        signature=sig,
        secret=settings.media_signing_secret,
    )
    obj = storage.get_object(storage_key)
    if obj is None:
        raise AppAPIError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="MEDIA_NOT_FOUND",
            message="Media object not found.",
        )
    data, content_type = obj
    return Response(content=data, media_type=content_type)


# --- Staff Invitations & Memberships ---


@shops_router.post(
    "/{shop_id}/invitations",
    status_code=status.HTTP_201_CREATED,
    response_model=StaffInviteCreateResponse,
    summary="Create a single-use, time-limited invitation for staff or manager",
)
def create_staff_invitation(
    shop_id: UUID,
    payload: StaffInviteCreateRequest,
    request: Request,
    membership: Annotated[ShopMembership, Depends(require_shop_membership({"owner", "manager"}))],
    service: Annotated[ShopService, Depends(get_shop_service)],
) -> StaffInviteCreateResponse:
    return service.create_staff_invitation(
        shop_id=shop_id,
        membership=membership,
        payload=payload,
        correlation_id=_cid(request),
    )


@shops_router.get(
    "/{shop_id}/members",
    response_model=list[ShopMemberResponse],
    summary="List shop members and staff profiles (commission_rate restricted to owner)",
)
def list_shop_members(
    shop_id: UUID,
    membership: Annotated[ShopMembership, Depends(require_shop_membership({"owner", "manager"}))],
    service: Annotated[ShopService, Depends(get_shop_service)],
) -> list[ShopMemberResponse]:
    return service.list_shop_members(shop_id=shop_id, caller_membership=membership)


@shops_router.patch(
    "/{shop_id}/staff/{staff_profile_id}",
    response_model=ShopMemberResponse,
    summary="Update staff profile (self-service for staff, full for owner/manager)",
)
def update_staff_profile(
    shop_id: UUID,
    staff_profile_id: UUID,
    payload: StaffProfileUpdateRequest,
    request: Request,
    membership: Annotated[
        ShopMembership, Depends(require_shop_membership({"owner", "manager", "staff"}))
    ],
    service: Annotated[ShopService, Depends(get_shop_service)],
) -> ShopMemberResponse:
    return service.update_staff_profile(
        shop_id=shop_id,
        staff_profile_id=staff_profile_id,
        caller_membership=membership,
        payload=payload,
        correlation_id=_cid(request),
    )


@shops_router.post(
    "/{shop_id}/memberships/me/leave",
    summary="Leave a shop membership (non-owner)",
)
def leave_shop(
    shop_id: UUID,
    request: Request,
    membership: Annotated[
        ShopMembership, Depends(require_shop_membership({"owner", "manager", "staff"}))
    ],
    service: Annotated[ShopService, Depends(get_shop_service)],
) -> dict[str, str]:
    return service.leave_shop(
        shop_id=shop_id,
        membership=membership,
        correlation_id=_cid(request),
    )


@shops_router.post(
    "/{shop_id}/members/{membership_id}/suspend",
    response_model=ShopMemberResponse,
    summary="Suspend a shop member",
)
def suspend_member(
    shop_id: UUID,
    membership_id: UUID,
    request: Request,
    membership: Annotated[ShopMembership, Depends(require_shop_membership({"owner", "manager"}))],
    service: Annotated[ShopService, Depends(get_shop_service)],
) -> ShopMemberResponse:
    return service.set_member_status(
        shop_id=shop_id,
        target_membership_id=membership_id,
        caller_membership=membership,
        new_status="suspended",
        correlation_id=_cid(request),
    )


@shops_router.post(
    "/{shop_id}/members/{membership_id}/reactivate",
    response_model=ShopMemberResponse,
    summary="Reactivate a suspended shop member",
)
def reactivate_member(
    shop_id: UUID,
    membership_id: UUID,
    request: Request,
    membership: Annotated[ShopMembership, Depends(require_shop_membership({"owner", "manager"}))],
    service: Annotated[ShopService, Depends(get_shop_service)],
) -> ShopMemberResponse:
    return service.set_member_status(
        shop_id=shop_id,
        target_membership_id=membership_id,
        caller_membership=membership,
        new_status="active",
        correlation_id=_cid(request),
    )


# --- Shop Reporting & Admin Moderation ---


@shops_router.post(
    "/{shop_id}/reports",
    status_code=status.HTTP_201_CREATED,
    response_model=ShopReportResponse,
    summary="Report a fake or inaccurate shop profile",
)
def create_shop_report(
    shop_id: UUID,
    payload: ShopReportCreateRequest,
    request: Request,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    service: Annotated[ShopService, Depends(get_shop_service)],
) -> ShopReportResponse:
    return service.create_shop_report(
        shop_id=shop_id,
        reporter_user_id=auth.user.id,
        payload=payload,
        correlation_id=_cid(request),
    )


@admin_shops_router.get(
    "/shop-reports",
    response_model=list[ShopReportResponse],
    summary="List shop moderation reports (platform_admin + MFA)",
)
def list_shop_reports(
    _admin: Annotated[AuthContext, Depends(require_platform_roles("platform_admin"))],
    service: Annotated[ShopService, Depends(get_shop_service)],
    status_filter: str | None = Query(default=None, alias="status"),
) -> list[ShopReportResponse]:
    return service.list_shop_reports(status_filter=status_filter)


@admin_shops_router.post(
    "/shop-reports/{report_id}/resolve",
    response_model=ShopReportResponse,
    summary="Resolve or dismiss a shop report (platform_admin + MFA)",
)
def resolve_shop_report(
    report_id: UUID,
    payload: AdminShopReportResolveRequest,
    request: Request,
    admin: Annotated[AuthContext, Depends(require_platform_roles("platform_admin"))],
    service: Annotated[ShopService, Depends(get_shop_service)],
) -> ShopReportResponse:
    return service.resolve_shop_report(
        report_id=report_id,
        admin_user_id=admin.user.id,
        payload=payload,
        correlation_id=_cid(request),
    )


@admin_shops_router.post(
    "/shops/{shop_id}/approval",
    response_model=ShopInternalResponse,
    summary="Approve, reject, or suspend a shop (platform_admin + MFA)",
)
def admin_set_shop_approval(
    shop_id: UUID,
    payload: AdminShopApprovalRequest,
    request: Request,
    admin: Annotated[AuthContext, Depends(require_platform_roles("platform_admin"))],
    service: Annotated[ShopService, Depends(get_shop_service)],
) -> ShopInternalResponse:
    return service.admin_set_shop_approval(
        shop_id=shop_id,
        admin_user_id=admin.user.id,
        payload=payload,
        correlation_id=_cid(request),
    )
