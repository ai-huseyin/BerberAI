"""Domain service for Phase 04 shop lifecycle, staff invitations, media, and moderation."""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import re
import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID

from fastapi import status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.api_standards import AppAPIError
from app.core.config import Settings
from app.modules.admin.models import AuditLog
from app.modules.identity.models import UserIdentity
from app.modules.identity.security import hmac_hash, mask_phone, normalize_e164_phone
from app.modules.shops.media import (
    MalwareScanner,
    ObjectStorage,
    build_safe_storage_key,
    create_signed_media_url,
    validate_and_sanitize_media,
)
from app.modules.shops.models import (
    Shop,
    ShopMedia,
    ShopMembership,
    ShopReport,
    StaffInvitation,
    StaffProfile,
)
from app.modules.shops.permissions import (
    ShopPermission,
    assert_shop_permission,
    has_shop_permission,
)
from app.modules.shops.schemas import (
    AdminShopApprovalRequest,
    AdminShopReportResolveRequest,
    MyShopMembershipResponse,
    PublicMediaItem,
    PublicStaffSummary,
    ShopCreateRequest,
    ShopInternalResponse,
    ShopLocationUpdateRequest,
    ShopMediaResponse,
    ShopMediaUploadRequest,
    ShopMemberResponse,
    ShopPublicDetail,
    ShopPublicSummary,
    ShopReportCreateRequest,
    ShopReportResponse,
    ShopUpdateRequest,
    StaffInviteAcceptRequest,
    StaffInviteCreateRequest,
    StaffInviteCreateResponse,
    StaffProfileUpdateRequest,
)

_TR_CHAR_MAP = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosucgiosu")


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def _slugify(name: str) -> str:
    ascii_name = name.translate(_TR_CHAR_MAP).lower()
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_name).strip("-")
    return slug[:140] or "barber-shop"


def _hash_invite_token(token: str, secret: str) -> str:
    return hmac.new(secret.encode("utf-8"), token.encode("utf-8"), hashlib.sha256).hexdigest()


class ShopService:
    """Authoritative server-side service for shops, staff, media, and moderation."""

    def __init__(
        self,
        *,
        db: Session,
        settings: Settings,
        storage: ObjectStorage,
        malware_scanner: MalwareScanner,
    ) -> None:
        self.db = db
        self.settings = settings
        self.storage = storage
        self.malware_scanner = malware_scanner

    def _audit(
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

    def _get_shop_or_404(self, shop_id: UUID) -> Shop:
        shop = self.db.scalar(select(Shop).where(Shop.id == shop_id))
        if shop is None:
            raise AppAPIError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="SHOP_NOT_FOUND",
                message="Shop not found.",
            )
        return shop

    def _unique_slug(self, name: str) -> str:
        base = _slugify(name)
        existing = self.db.scalar(select(Shop.id).where(Shop.slug == base))
        if existing is None:
            return base
        return f"{base}-{secrets.token_hex(3)}"

    def _to_internal_response(self, shop: Shop) -> ShopInternalResponse:
        return ShopInternalResponse(
            id=shop.id,
            owner_user_id=shop.owner_user_id,
            name=shop.name,
            slug=shop.slug,
            description=shop.description,
            business_model=shop.business_model,
            approval_status=shop.approval_status,
            booking_approval_mode=shop.booking_approval_mode,
            timezone=shop.timezone,
            currency=shop.currency,
            address_line=shop.address_line,
            city=shop.city,
            district=shop.district,
            contact_phone=shop.contact_phone,
            contact_email=shop.contact_email,
            latitude=shop.latitude,
            longitude=shop.longitude,
            location_source=shop.location_source,
            default_buffer_minutes=shop.default_buffer_minutes,
            is_active=shop.is_active,
            created_at=shop.created_at,
            updated_at=shop.updated_at,
        )

    def create_shop(
        self,
        *,
        owner_user_id: UUID,
        payload: ShopCreateRequest,
        correlation_id: str,
    ) -> ShopInternalResponse:
        now = datetime.now(UTC)
        shop = Shop(
            owner_user_id=owner_user_id,
            name=payload.name.strip(),
            slug=self._unique_slug(payload.name),
            description=payload.description.strip() if payload.description else None,
            business_model=payload.business_model,
            approval_status="draft",
            booking_approval_mode=payload.booking_approval_mode,
            timezone=payload.timezone,
            address_line=payload.address_line.strip(),
            city=payload.city.strip(),
            district=payload.district.strip(),
            contact_phone=payload.contact_phone.strip() if payload.contact_phone else None,
            contact_email=payload.contact_email.strip() if payload.contact_email else None,
            latitude=payload.latitude,
            longitude=payload.longitude,
            location_source=payload.location_source,
            is_active=True,
        )
        self.db.add(shop)
        self.db.flush()

        membership = ShopMembership(
            shop_id=shop.id,
            user_id=owner_user_id,
            role="owner",
            status="active",
            invited_by=owner_user_id,
            joined_at=now,
        )
        self.db.add(membership)
        self._audit(
            actor_user_id=owner_user_id,
            shop_id=shop.id,
            action="shop.created",
            entity_type="shop",
            entity_id=shop.id,
            correlation_id=correlation_id,
            after_state={"approval_status": shop.approval_status, "slug": shop.slug},
        )
        self.db.commit()
        self.db.refresh(shop)
        return self._to_internal_response(shop)

    def get_internal_shop(
        self, *, shop_id: UUID, membership: ShopMembership
    ) -> ShopInternalResponse:
        assert_shop_permission(membership.role, ShopPermission.SHOP_READ_INTERNAL)
        shop = self._get_shop_or_404(shop_id)
        return self._to_internal_response(shop)

    def submit_for_review(
        self,
        *,
        shop_id: UUID,
        membership: ShopMembership,
        correlation_id: str,
    ) -> ShopInternalResponse:
        assert_shop_permission(membership.role, ShopPermission.SHOP_SUBMIT_FOR_REVIEW)
        shop = self._get_shop_or_404(shop_id)
        if not shop.is_active or shop.approval_status in ("suspended", "closed"):
            raise AppAPIError(
                status_code=status.HTTP_409_CONFLICT,
                code="INVALID_SHOP_STATE",
                message="Suspended or closed shops cannot be submitted for review.",
            )
        prev = shop.approval_status
        shop.approval_status = "pending_review"
        self._audit(
            actor_user_id=membership.user_id,
            shop_id=shop.id,
            action="shop.submitted_for_review",
            entity_type="shop",
            entity_id=shop.id,
            correlation_id=correlation_id,
            before_state={"approval_status": prev},
            after_state={"approval_status": "pending_review"},
        )
        self.db.commit()
        self.db.refresh(shop)
        return self._to_internal_response(shop)

    def update_shop_profile(
        self,
        *,
        shop_id: UUID,
        membership: ShopMembership,
        payload: ShopUpdateRequest,
        correlation_id: str,
    ) -> ShopInternalResponse:
        assert_shop_permission(membership.role, ShopPermission.SHOP_UPDATE_PROFILE)
        shop = self._get_shop_or_404(shop_id)
        if not shop.is_active or shop.approval_status == "closed":
            raise AppAPIError(
                status_code=status.HTTP_409_CONFLICT,
                code="SHOP_CLOSED",
                message="Closed shops cannot be modified.",
            )
        if payload.name is not None:
            shop.name = payload.name.strip()
        if payload.description is not None:
            shop.description = payload.description.strip()
        if payload.business_model is not None:
            shop.business_model = payload.business_model
        if payload.booking_approval_mode is not None:
            shop.booking_approval_mode = payload.booking_approval_mode
        if payload.timezone is not None:
            shop.timezone = payload.timezone
        if payload.contact_phone is not None:
            shop.contact_phone = payload.contact_phone.strip()
        if payload.contact_email is not None:
            shop.contact_email = payload.contact_email.strip()

        self._audit(
            actor_user_id=membership.user_id,
            shop_id=shop.id,
            action="shop.profile_updated",
            entity_type="shop",
            entity_id=shop.id,
            correlation_id=correlation_id,
        )
        self.db.commit()
        self.db.refresh(shop)
        return self._to_internal_response(shop)

    def update_shop_location(
        self,
        *,
        shop_id: UUID,
        membership: ShopMembership,
        payload: ShopLocationUpdateRequest,
        correlation_id: str,
    ) -> ShopInternalResponse:
        assert_shop_permission(membership.role, ShopPermission.SHOP_UPDATE_LOCATION)
        shop = self._get_shop_or_404(shop_id)
        if not shop.is_active or shop.approval_status == "closed":
            raise AppAPIError(
                status_code=status.HTTP_409_CONFLICT,
                code="SHOP_CLOSED",
                message="Closed shops cannot be modified.",
            )
        shop.address_line = payload.address_line.strip()
        shop.city = payload.city.strip()
        shop.district = payload.district.strip()
        shop.latitude = payload.latitude
        shop.longitude = payload.longitude
        shop.location_source = payload.location_source
        self._audit(
            actor_user_id=membership.user_id,
            shop_id=shop.id,
            action="shop.location_updated",
            entity_type="shop",
            entity_id=shop.id,
            correlation_id=correlation_id,
            after_state={"location_source": payload.location_source, "city": shop.city},
        )
        self.db.commit()
        self.db.refresh(shop)
        return self._to_internal_response(shop)

    def list_public_shops(
        self,
        *,
        page: int,
        page_size: int,
        city: str | None = None,
        district: str | None = None,
    ) -> tuple[list[ShopPublicSummary], int]:
        stmt = select(Shop).where(
            Shop.approval_status == "approved",
            Shop.is_active.is_(True),
            Shop.deleted_at.is_(None),
        )
        if city:
            stmt = stmt.where(func.lower(Shop.city) == city.strip().lower())
        if district:
            stmt = stmt.where(func.lower(Shop.district) == district.strip().lower())

        total = int(self.db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
        rows = self.db.scalars(
            stmt.order_by(Shop.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
        ).all()

        items = [
            ShopPublicSummary(
                id=s.id,
                name=s.name,
                slug=s.slug,
                business_model=s.business_model,  # type: ignore[arg-type]
                timezone=s.timezone,
                city=s.city,
                district=s.district,
                latitude=s.latitude,
                longitude=s.longitude,
                location_source=s.location_source,  # type: ignore[arg-type]
                distance_meters=None,
            )
            for s in rows
        ]
        return items, total

    def get_public_shop(self, *, shop_id: UUID) -> ShopPublicDetail:
        shop = self.db.scalar(
            select(Shop).where(
                Shop.id == shop_id,
                Shop.approval_status == "approved",
                Shop.is_active.is_(True),
                Shop.deleted_at.is_(None),
            )
        )
        if shop is None:
            raise AppAPIError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="SHOP_NOT_FOUND",
                message="Shop not found.",
            )

        media_rows = self.db.scalars(
            select(ShopMedia)
            .where(
                ShopMedia.shop_id == shop.id,
                ShopMedia.is_public.is_(True),
                ShopMedia.media_type.in_(("cover", "gallery")),
            )
            .order_by(ShopMedia.sort_order.asc(), ShopMedia.created_at.asc())
        ).all()
        media_items: list[PublicMediaItem] = []
        for m in media_rows:
            signed_url, expires_at = create_signed_media_url(
                storage_key=m.storage_key,
                secret=self.settings.media_signing_secret,
                ttl_seconds=self.settings.media_signed_url_ttl_seconds,
            )
            media_items.append(
                PublicMediaItem(
                    id=m.id,
                    media_type=m.media_type,  # type: ignore[arg-type]
                    mime_type=m.mime_type,
                    sort_order=m.sort_order,
                    signed_url=signed_url,
                    expires_at=expires_at,
                )
            )

        staff_rows = self.db.scalars(
            select(StaffProfile)
            .join(ShopMembership, StaffProfile.membership_id == ShopMembership.id)
            .where(
                StaffProfile.shop_id == shop.id,
                StaffProfile.is_bookable.is_(True),
                ShopMembership.status == "active",
            )
            .order_by(StaffProfile.display_name.asc())
        ).all()
        staff_items = [
            PublicStaffSummary(
                id=st.id,
                display_name=st.display_name,
                bio=st.bio,
                photo_url=st.photo_url,
            )
            for st in staff_rows
        ]

        return ShopPublicDetail(
            id=shop.id,
            name=shop.name,
            slug=shop.slug,
            business_model=shop.business_model,  # type: ignore[arg-type]
            timezone=shop.timezone,
            city=shop.city,
            district=shop.district,
            latitude=shop.latitude,
            longitude=shop.longitude,
            location_source=shop.location_source,  # type: ignore[arg-type]
            distance_meters=None,
            description=shop.description,
            address_line=shop.address_line,
            contact_phone=shop.contact_phone,
            media=media_items,
            staff=staff_items,
        )

    def upload_media(
        self,
        *,
        shop_id: UUID,
        membership: ShopMembership,
        payload: ShopMediaUploadRequest,
        correlation_id: str,
    ) -> ShopMediaResponse:
        assert_shop_permission(membership.role, ShopPermission.MEDIA_UPLOAD)
        shop = self._get_shop_or_404(shop_id)
        try:
            raw_bytes = base64.b64decode(payload.content_base64, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise AppAPIError(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                code="INVALID_BASE64",
                message="Media payload must be valid base64.",
            ) from exc

        clean_bytes, verified_mime, ext = validate_and_sanitize_media(
            data=raw_bytes,
            declared_mime_type=payload.content_type,
            media_type=payload.media_type,
            max_image_bytes=self.settings.media_max_image_bytes,
            max_doc_bytes=self.settings.media_max_doc_bytes,
            scanner=self.malware_scanner,
        )

        storage_key = build_safe_storage_key(shop.id, payload.media_type, ext)
        self.storage.put_object(storage_key, clean_bytes, content_type=verified_mime)

        # Verification documents are strictly private regardless of client flag.
        is_public = False if payload.media_type == "verification_doc" else payload.is_public

        media = ShopMedia(
            shop_id=shop.id,
            media_type=payload.media_type,
            storage_key=storage_key,
            mime_type=verified_mime,
            sort_order=payload.sort_order,
            is_public=is_public,
        )
        self.db.add(media)
        self._audit(
            actor_user_id=membership.user_id,
            shop_id=shop.id,
            action="shop.media_uploaded",
            entity_type="shop_media",
            entity_id=media.id,
            correlation_id=correlation_id,
            after_state={"media_type": payload.media_type, "mime_type": verified_mime},
        )
        self.db.commit()
        self.db.refresh(media)

        signed_url, expires_at = create_signed_media_url(
            storage_key=media.storage_key,
            secret=self.settings.media_signing_secret,
            ttl_seconds=self.settings.media_signed_url_ttl_seconds,
        )
        return ShopMediaResponse(
            id=media.id,
            shop_id=media.shop_id,
            media_type=media.media_type,
            mime_type=media.mime_type,
            sort_order=media.sort_order,
            is_public=media.is_public,
            signed_url=signed_url,
            expires_at=expires_at,
            created_at=media.created_at,
        )

    def create_staff_invitation(
        self,
        *,
        shop_id: UUID,
        membership: ShopMembership,
        payload: StaffInviteCreateRequest,
        correlation_id: str,
    ) -> StaffInviteCreateResponse:
        if payload.role == "manager":
            assert_shop_permission(membership.role, ShopPermission.INVITE_MANAGER)
        else:
            assert_shop_permission(membership.role, ShopPermission.INVITE_STAFF)

        shop = self._get_shop_or_404(shop_id)
        if not shop.is_active or shop.approval_status == "closed":
            raise AppAPIError(
                status_code=status.HTTP_409_CONFLICT,
                code="SHOP_CLOSED",
                message="Cannot invite staff to a closed shop.",
            )

        target_phone_hash: str | None = None
        masked_phone: str | None = None
        if payload.target_phone:
            normalized = normalize_e164_phone(payload.target_phone)
            target_phone_hash = hmac_hash(self.settings.otp_hmac_secret, normalized)
            masked_phone = mask_phone(normalized)

        raw_token = secrets.token_urlsafe(24)
        token_hash = _hash_invite_token(raw_token, self.settings.otp_hmac_secret)
        expires_at = datetime.now(UTC) + timedelta(hours=self.settings.staff_invite_ttl_hours)

        invitation = StaffInvitation(
            shop_id=shop.id,
            invited_by_user_id=membership.user_id,
            role=payload.role,
            target_phone_hash=target_phone_hash,
            masked_phone=masked_phone,
            token_hash=token_hash,
            expires_at=expires_at,
        )
        self.db.add(invitation)
        self._audit(
            actor_user_id=membership.user_id,
            shop_id=shop.id,
            action="shop.staff_invited",
            entity_type="staff_invitation",
            entity_id=invitation.id,
            correlation_id=correlation_id,
            after_state={"role": payload.role},
        )
        self.db.commit()
        self.db.refresh(invitation)

        return StaffInviteCreateResponse(
            invitation_id=invitation.id,
            shop_id=shop.id,
            role=invitation.role,
            invite_token=raw_token,
            invite_link=f"/invites/accept?token={raw_token}",
            expires_at=invitation.expires_at,
            masked_phone=invitation.masked_phone,
        )

    def accept_staff_invitation(
        self,
        *,
        user_id: UUID,
        payload: StaffInviteAcceptRequest,
        correlation_id: str,
    ) -> ShopMemberResponse:
        token_hash = _hash_invite_token(payload.invite_token, self.settings.otp_hmac_secret)
        invitation = self.db.scalar(
            select(StaffInvitation).where(StaffInvitation.token_hash == token_hash)
        )
        if invitation is None:
            raise AppAPIError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="INVITE_NOT_FOUND",
                message="Invitation token is invalid.",
            )
        if invitation.revoked_at is not None:
            raise AppAPIError(
                status_code=status.HTTP_409_CONFLICT,
                code="INVITE_REVOKED",
                message="Invitation has been revoked.",
            )
        if invitation.accepted_at is not None:
            raise AppAPIError(
                status_code=status.HTTP_409_CONFLICT,
                code="INVITE_ALREADY_USED",
                message="Invitation has already been used.",
            )
        now = datetime.now(UTC)
        if _as_utc(invitation.expires_at) <= now:
            raise AppAPIError(
                status_code=status.HTTP_410_GONE,
                code="INVITE_EXPIRED",
                message="Invitation has expired.",
            )

        if invitation.target_phone_hash is not None:
            phone_identity = self.db.scalar(
                select(UserIdentity).where(
                    UserIdentity.user_id == user_id,
                    UserIdentity.provider == "phone_otp",
                )
            )
            if (
                phone_identity is None
                or phone_identity.identifier_hash != invitation.target_phone_hash
            ):
                raise AppAPIError(
                    status_code=status.HTTP_403_FORBIDDEN,
                    code="INVITE_PHONE_MISMATCH",
                    message="This invitation is restricted to a different phone number.",
                )

        existing_membership = self.db.scalar(
            select(ShopMembership).where(
                ShopMembership.shop_id == invitation.shop_id,
                ShopMembership.user_id == user_id,
            )
        )
        if existing_membership is not None:
            if existing_membership.status == "active":
                raise AppAPIError(
                    status_code=status.HTTP_409_CONFLICT,
                    code="ALREADY_SHOP_MEMBER",
                    message="User is already an active member of this shop.",
                )
            existing_membership.role = invitation.role
            existing_membership.status = "active"
            existing_membership.joined_at = now
            existing_membership.invited_by = invitation.invited_by_user_id
            membership = existing_membership
        else:
            membership = ShopMembership(
                shop_id=invitation.shop_id,
                user_id=user_id,
                role=invitation.role,
                status="active",
                invited_by=invitation.invited_by_user_id,
                joined_at=now,
            )
            self.db.add(membership)
            self.db.flush()

        staff_profile = self.db.scalar(
            select(StaffProfile).where(StaffProfile.membership_id == membership.id)
        )
        if staff_profile is None:
            staff_profile = StaffProfile(
                shop_id=invitation.shop_id,
                membership_id=membership.id,
                user_id=user_id,
                display_name=payload.display_name.strip(),
                is_bookable=(invitation.role == "staff"),
                can_auto_approve=True,
            )
            self.db.add(staff_profile)
            self.db.flush()
        else:
            staff_profile.display_name = payload.display_name.strip()
            staff_profile.is_bookable = invitation.role == "staff"

        invitation.accepted_by_user_id = user_id
        invitation.accepted_at = now

        self._audit(
            actor_user_id=user_id,
            shop_id=invitation.shop_id,
            action="shop.invitation_accepted",
            entity_type="shop_membership",
            entity_id=membership.id,
            correlation_id=correlation_id,
            after_state={"role": membership.role},
        )
        self.db.commit()
        self.db.refresh(membership)
        self.db.refresh(staff_profile)

        return ShopMemberResponse(
            membership_id=membership.id,
            shop_id=membership.shop_id,
            user_id=membership.user_id,
            role=membership.role,
            status=membership.status,
            joined_at=membership.joined_at,
            staff_profile_id=staff_profile.id,
            display_name=staff_profile.display_name,
            bio=staff_profile.bio,
            photo_url=staff_profile.photo_url,
            is_bookable=staff_profile.is_bookable,
            can_auto_approve=staff_profile.can_auto_approve,
            commission_rate=staff_profile.commission_rate,
        )

    def list_my_memberships(self, *, user_id: UUID) -> list[MyShopMembershipResponse]:
        rows = self.db.execute(
            select(ShopMembership, Shop)
            .join(Shop, ShopMembership.shop_id == Shop.id)
            .where(ShopMembership.user_id == user_id)
            .order_by(ShopMembership.created_at.desc())
        ).all()
        return [
            MyShopMembershipResponse(
                membership_id=m.id,
                shop_id=s.id,
                shop_name=s.name,
                shop_slug=s.slug,
                role=m.role,
                status=m.status,
                joined_at=m.joined_at,
            )
            for m, s in rows
        ]

    def list_shop_members(
        self,
        *,
        shop_id: UUID,
        caller_membership: ShopMembership,
    ) -> list[ShopMemberResponse]:
        assert_shop_permission(caller_membership.role, ShopPermission.MEMBER_LIST)
        can_view_financials = has_shop_permission(
            caller_membership.role, ShopPermission.STAFF_VIEW_FINANCIALS
        )
        rows = self.db.execute(
            select(ShopMembership, StaffProfile)
            .outerjoin(StaffProfile, StaffProfile.membership_id == ShopMembership.id)
            .where(ShopMembership.shop_id == shop_id)
            .order_by(ShopMembership.created_at.asc())
        ).all()
        return [
            ShopMemberResponse(
                membership_id=m.id,
                shop_id=m.shop_id,
                user_id=m.user_id,
                role=m.role,
                status=m.status,
                joined_at=m.joined_at,
                staff_profile_id=st.id if st else None,
                display_name=st.display_name if st else None,
                bio=st.bio if st else None,
                photo_url=st.photo_url if st else None,
                is_bookable=st.is_bookable if st else None,
                can_auto_approve=st.can_auto_approve if st else None,
                commission_rate=(
                    st.commission_rate
                    if st and (can_view_financials or m.user_id == caller_membership.user_id)
                    else None
                ),
            )
            for m, st in rows
        ]

    def update_staff_profile(
        self,
        *,
        shop_id: UUID,
        staff_profile_id: UUID,
        caller_membership: ShopMembership,
        payload: StaffProfileUpdateRequest,
        correlation_id: str,
    ) -> ShopMemberResponse:
        staff = self.db.scalar(
            select(StaffProfile).where(
                StaffProfile.id == staff_profile_id,
                StaffProfile.shop_id == shop_id,
            )
        )
        if staff is None:
            raise AppAPIError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="STAFF_PROFILE_NOT_FOUND",
                message="Staff profile not found in this shop.",
            )

        is_self = staff.user_id == caller_membership.user_id
        if is_self:
            assert_shop_permission(caller_membership.role, ShopPermission.STAFF_UPDATE_SELF)
        else:
            assert_shop_permission(caller_membership.role, ShopPermission.STAFF_UPDATE_ANY)

        if payload.commission_rate is not None:
            assert_shop_permission(caller_membership.role, ShopPermission.STAFF_VIEW_FINANCIALS)
            staff.commission_rate = payload.commission_rate

        if payload.is_bookable is not None or payload.can_auto_approve is not None:
            assert_shop_permission(caller_membership.role, ShopPermission.STAFF_UPDATE_ANY)
            if payload.is_bookable is not None:
                staff.is_bookable = payload.is_bookable
            if payload.can_auto_approve is not None:
                staff.can_auto_approve = payload.can_auto_approve

        if payload.display_name is not None:
            staff.display_name = payload.display_name.strip()
        if payload.bio is not None:
            staff.bio = payload.bio.strip()
        if payload.photo_url is not None:
            staff.photo_url = payload.photo_url.strip()

        target_membership = self.db.scalar(
            select(ShopMembership).where(ShopMembership.id == staff.membership_id)
        )
        assert target_membership is not None

        self._audit(
            actor_user_id=caller_membership.user_id,
            shop_id=shop_id,
            action="shop.staff_profile_updated",
            entity_type="staff_profile",
            entity_id=staff.id,
            correlation_id=correlation_id,
        )
        self.db.commit()
        self.db.refresh(staff)

        can_view_financials = has_shop_permission(
            caller_membership.role, ShopPermission.STAFF_VIEW_FINANCIALS
        )
        return ShopMemberResponse(
            membership_id=target_membership.id,
            shop_id=target_membership.shop_id,
            user_id=target_membership.user_id,
            role=target_membership.role,
            status=target_membership.status,
            joined_at=target_membership.joined_at,
            staff_profile_id=staff.id,
            display_name=staff.display_name,
            bio=staff.bio,
            photo_url=staff.photo_url,
            is_bookable=staff.is_bookable,
            can_auto_approve=staff.can_auto_approve,
            commission_rate=(staff.commission_rate if (can_view_financials or is_self) else None),
        )

    def leave_shop(
        self,
        *,
        shop_id: UUID,
        membership: ShopMembership,
        correlation_id: str,
    ) -> dict[str, str]:
        if membership.role == "owner":
            raise AppAPIError(
                status_code=status.HTTP_409_CONFLICT,
                code="OWNER_CANNOT_LEAVE",
                message="Shop owner must transfer ownership or close the shop before leaving.",
            )
        membership.status = "left"
        staff = self.db.scalar(
            select(StaffProfile).where(StaffProfile.membership_id == membership.id)
        )
        if staff is not None:
            staff.is_bookable = False

        self._audit(
            actor_user_id=membership.user_id,
            shop_id=shop_id,
            action="shop.member_left",
            entity_type="shop_membership",
            entity_id=membership.id,
            correlation_id=correlation_id,
        )
        self.db.commit()
        return {"status": "left"}

    def set_member_status(
        self,
        *,
        shop_id: UUID,
        target_membership_id: UUID,
        caller_membership: ShopMembership,
        new_status: str,
        correlation_id: str,
    ) -> ShopMemberResponse:
        target = self.db.scalar(
            select(ShopMembership).where(
                ShopMembership.id == target_membership_id,
                ShopMembership.shop_id == shop_id,
            )
        )
        if target is None:
            raise AppAPIError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="MEMBERSHIP_NOT_FOUND",
                message="Shop membership not found.",
            )
        if target.role == "owner":
            raise AppAPIError(
                status_code=status.HTTP_403_FORBIDDEN,
                code="CANNOT_MODIFY_OWNER",
                message="Shop owner membership cannot be suspended.",
            )
        if target.role == "manager":
            assert_shop_permission(caller_membership.role, ShopPermission.MEMBER_SUSPEND_MANAGER)
        else:
            assert_shop_permission(caller_membership.role, ShopPermission.MEMBER_SUSPEND_STAFF)

        target.status = new_status
        staff = self.db.scalar(select(StaffProfile).where(StaffProfile.membership_id == target.id))
        if staff is not None and new_status == "suspended":
            staff.is_bookable = False

        self._audit(
            actor_user_id=caller_membership.user_id,
            shop_id=shop_id,
            action=f"shop.member_{new_status}",
            entity_type="shop_membership",
            entity_id=target.id,
            correlation_id=correlation_id,
        )
        self.db.commit()
        self.db.refresh(target)

        return ShopMemberResponse(
            membership_id=target.id,
            shop_id=target.shop_id,
            user_id=target.user_id,
            role=target.role,
            status=target.status,
            joined_at=target.joined_at,
            staff_profile_id=staff.id if staff else None,
            display_name=staff.display_name if staff else None,
            bio=staff.bio if staff else None,
            photo_url=staff.photo_url if staff else None,
            is_bookable=staff.is_bookable if staff else None,
            can_auto_approve=staff.can_auto_approve if staff else None,
            commission_rate=None,
        )

    def transfer_ownership(
        self,
        *,
        shop_id: UUID,
        owner_membership: ShopMembership,
        target_user_id: UUID,
        correlation_id: str,
    ) -> ShopInternalResponse:
        assert_shop_permission(owner_membership.role, ShopPermission.SHOP_TRANSFER_OWNERSHIP)
        shop = self._get_shop_or_404(shop_id)
        if target_user_id == owner_membership.user_id:
            raise AppAPIError(
                status_code=status.HTTP_409_CONFLICT,
                code="ALREADY_OWNER",
                message="Target user is already the shop owner.",
            )

        target_membership = self.db.scalar(
            select(ShopMembership).where(
                ShopMembership.shop_id == shop_id,
                ShopMembership.user_id == target_user_id,
                ShopMembership.status == "active",
            )
        )
        if target_membership is None:
            raise AppAPIError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="TARGET_MEMBER_NOT_FOUND",
                message="Target user must be an active member of this shop.",
            )

        prev_owner_id = shop.owner_user_id
        shop.owner_user_id = target_user_id
        target_membership.role = "owner"
        owner_membership.role = "manager"

        self._audit(
            actor_user_id=prev_owner_id,
            shop_id=shop.id,
            action="shop.ownership_transferred",
            entity_type="shop",
            entity_id=shop.id,
            correlation_id=correlation_id,
            before_state={"owner_user_id": str(prev_owner_id)},
            after_state={"owner_user_id": str(target_user_id)},
        )
        self.db.commit()
        self.db.refresh(shop)
        return self._to_internal_response(shop)

    def close_shop(
        self,
        *,
        shop_id: UUID,
        owner_membership: ShopMembership,
        reason: str,
        correlation_id: str,
    ) -> ShopInternalResponse:
        assert_shop_permission(owner_membership.role, ShopPermission.SHOP_CLOSE)
        shop = self._get_shop_or_404(shop_id)
        if shop.approval_status == "closed":
            raise AppAPIError(
                status_code=status.HTTP_409_CONFLICT,
                code="SHOP_ALREADY_CLOSED",
                message="Shop is already closed.",
            )
        shop.is_active = False
        shop.approval_status = "closed"
        shop.deleted_at = datetime.now(UTC)

        staff_list = self.db.scalars(
            select(StaffProfile).where(StaffProfile.shop_id == shop.id)
        ).all()
        for st in staff_list:
            st.is_bookable = False

        self._audit(
            actor_user_id=owner_membership.user_id,
            shop_id=shop.id,
            action="shop.closed",
            entity_type="shop",
            entity_id=shop.id,
            correlation_id=correlation_id,
            after_state={"reason": reason},
        )
        self.db.commit()
        self.db.refresh(shop)
        return self._to_internal_response(shop)

    def create_shop_report(
        self,
        *,
        shop_id: UUID,
        reporter_user_id: UUID,
        payload: ShopReportCreateRequest,
        correlation_id: str,
    ) -> ShopReportResponse:
        shop = self._get_shop_or_404(shop_id)
        report = ShopReport(
            shop_id=shop.id,
            reporter_user_id=reporter_user_id,
            reason=payload.reason,
            details=payload.details.strip() if payload.details else None,
            status="open",
        )
        self.db.add(report)
        self._audit(
            actor_user_id=reporter_user_id,
            shop_id=shop.id,
            action="shop.reported",
            entity_type="shop_report",
            entity_id=report.id,
            correlation_id=correlation_id,
            after_state={"reason": payload.reason},
        )
        self.db.commit()
        self.db.refresh(report)
        return ShopReportResponse(
            id=report.id,
            shop_id=report.shop_id,
            reason=report.reason,
            details=report.details,
            status=report.status,
            resolution_note=report.resolution_note,
            created_at=report.created_at,
            reviewed_at=report.reviewed_at,
        )

    def list_shop_reports(self, *, status_filter: str | None = None) -> list[ShopReportResponse]:
        stmt = select(ShopReport).order_by(ShopReport.created_at.desc())
        if status_filter:
            stmt = stmt.where(ShopReport.status == status_filter)
        rows = self.db.scalars(stmt).all()
        return [
            ShopReportResponse(
                id=r.id,
                shop_id=r.shop_id,
                reason=r.reason,
                details=r.details,
                status=r.status,
                resolution_note=r.resolution_note,
                created_at=r.created_at,
                reviewed_at=r.reviewed_at,
            )
            for r in rows
        ]

    def resolve_shop_report(
        self,
        *,
        report_id: UUID,
        admin_user_id: UUID,
        payload: AdminShopReportResolveRequest,
        correlation_id: str,
    ) -> ShopReportResponse:
        report = self.db.scalar(select(ShopReport).where(ShopReport.id == report_id))
        if report is None:
            raise AppAPIError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="REPORT_NOT_FOUND",
                message="Shop report not found.",
            )
        report.status = payload.decision
        report.reviewed_by_user_id = admin_user_id
        report.resolution_note = payload.resolution_note.strip()
        report.reviewed_at = datetime.now(UTC)

        if payload.suspend_shop:
            shop = self._get_shop_or_404(report.shop_id)
            shop.approval_status = "suspended"
            shop.is_active = False

        self._audit(
            actor_user_id=admin_user_id,
            shop_id=report.shop_id,
            action="admin.shop_report_resolved",
            entity_type="shop_report",
            entity_id=report.id,
            correlation_id=correlation_id,
            after_state={"decision": payload.decision, "suspend_shop": payload.suspend_shop},
        )
        self.db.commit()
        self.db.refresh(report)
        return ShopReportResponse(
            id=report.id,
            shop_id=report.shop_id,
            reason=report.reason,
            details=report.details,
            status=report.status,
            resolution_note=report.resolution_note,
            created_at=report.created_at,
            reviewed_at=report.reviewed_at,
        )

    def admin_set_shop_approval(
        self,
        *,
        shop_id: UUID,
        admin_user_id: UUID,
        payload: AdminShopApprovalRequest,
        correlation_id: str,
    ) -> ShopInternalResponse:
        shop = self._get_shop_or_404(shop_id)
        prev = shop.approval_status
        shop.approval_status = payload.approval_status
        shop.is_active = payload.approval_status != "suspended"

        self._audit(
            actor_user_id=admin_user_id,
            shop_id=shop.id,
            action="admin.shop_approval_updated",
            entity_type="shop",
            entity_id=shop.id,
            correlation_id=correlation_id,
            before_state={"approval_status": prev},
            after_state={"approval_status": payload.approval_status, "note": payload.note},
        )
        self.db.commit()
        self.db.refresh(shop)
        return self._to_internal_response(shop)
