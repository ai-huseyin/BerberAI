"""FastAPI router for Phase 03 Identity, Auth, Sessions, MFA, and Account Lifecycle."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Request, status

from app.modules.identity.dependencies import (
    AuthContext,
    get_auth_context,
    get_identity_service,
    require_platform_roles,
    require_shop_membership,
    require_step_up,
)
from app.modules.identity.schemas import (
    AccountDeleteRequestPayload,
    AccountDeleteResponse,
    AccountRecoveryConfirmPayload,
    AccountRecoveryRequestPayload,
    AccountRecoveryRequestResponse,
    EmailLoginPayload,
    EmailRegisterPayload,
    MfaEnrollResponse,
    MfaVerifyPayload,
    OidcCallbackPayload,
    OidcProvider,
    OidcStartPayload,
    OidcStartResponse,
    OtpRequestPayload,
    OtpRequestResponse,
    OtpVerifyPayload,
    PasswordLoginPayload,
    PasswordSetPayload,
    PhoneChangeConfirmPayload,
    PhoneChangeRequestPayload,
    RefreshTokenPayload,
    SessionSummaryResponse,
    StepUpResponse,
    TokenPairResponse,
    UserProfileResponse,
)
from app.modules.identity.service import IdentityService
from app.modules.shops.models import ShopMembership

auth_router = APIRouter(prefix="/auth", tags=["auth"])

ServiceDep = Annotated[IdentityService, Depends(get_identity_service)]
AuthDep = Annotated[AuthContext, Depends(get_auth_context)]
UserAgentHeader = Annotated[str | None, Header(alias="User-Agent")]


def _client_ip(request: Request) -> str:
    if request.client and request.client.host:
        return request.client.host
    return "127.0.0.1"


@auth_router.post(
    "/otp/request",
    response_model=OtpRequestResponse,
    status_code=status.HTTP_200_OK,
    summary="Request an E.164 SMS OTP challenge",
)
def request_otp(
    payload: OtpRequestPayload,
    request: Request,
    service: ServiceDep,
) -> OtpRequestResponse:
    return service.request_otp(
        raw_phone=payload.phone,
        device_id=payload.device_id,
        ip_address=_client_ip(request),
        purpose=payload.purpose,
    )


@auth_router.post(
    "/otp/verify",
    response_model=TokenPairResponse,
    status_code=status.HTTP_200_OK,
    summary="Verify SMS OTP challenge and issue access + refresh tokens",
)
def verify_otp(
    payload: OtpVerifyPayload,
    request: Request,
    service: ServiceDep,
    user_agent: UserAgentHeader = None,
) -> TokenPairResponse:
    return service.verify_otp_and_login(
        challenge_id=payload.challenge_id,
        code=payload.code,
        device_id=payload.device_id,
        device_name=payload.device_name,
        display_name=payload.display_name,
        ip_address=_client_ip(request),
        user_agent=user_agent,
    )


@auth_router.post(
    "/password/set",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Set or update Argon2id password for the authenticated user",
)
def set_password(
    payload: PasswordSetPayload,
    auth: AuthDep,
    service: ServiceDep,
) -> None:
    service.set_password(user_id=auth.user.id, password=payload.password)


@auth_router.post(
    "/register",
    response_model=TokenPairResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user account with email, password, and role",
)
def register_with_email(
    payload: EmailRegisterPayload,
    request: Request,
    service: ServiceDep,
    user_agent: UserAgentHeader = None,
) -> TokenPairResponse:
    return service.register_with_email(
        raw_email=payload.email,
        password=payload.password,
        display_name=payload.display_name,
        role=payload.role,
        device_id=payload.device_id,
        device_name=payload.device_name,
        ip_address=_client_ip(request),
        user_agent=user_agent,
    )


@auth_router.post(
    "/login",
    response_model=TokenPairResponse,
    status_code=status.HTTP_200_OK,
    summary="Authenticate using email and Argon2id password",
)
def login_with_email(
    payload: EmailLoginPayload,
    request: Request,
    service: ServiceDep,
    user_agent: UserAgentHeader = None,
) -> TokenPairResponse:
    return service.login_with_email(
        raw_email=payload.email,
        password=payload.password,
        device_id=payload.device_id,
        device_name=payload.device_name,
        ip_address=_client_ip(request),
        user_agent=user_agent,
    )


@auth_router.post(
    "/password/login",
    response_model=TokenPairResponse,
    status_code=status.HTTP_200_OK,
    summary="Authenticate using E.164 phone and Argon2id password",
)
def password_login(
    payload: PasswordLoginPayload,
    request: Request,
    service: ServiceDep,
    user_agent: UserAgentHeader = None,
) -> TokenPairResponse:
    return service.login_with_password(
        raw_phone=payload.phone,
        password=payload.password,
        device_id=payload.device_id,
        device_name=payload.device_name,
        ip_address=_client_ip(request),
        user_agent=user_agent,
    )


@auth_router.post(
    "/oidc/{provider}/start",
    response_model=OidcStartResponse,
    status_code=status.HTTP_200_OK,
    summary="Start Google or Apple OIDC login with state, nonce, and PKCE",
)
def oidc_start(
    provider: OidcProvider,
    payload: OidcStartPayload,
    service: ServiceDep,
) -> OidcStartResponse:
    return service.start_oidc(
        provider=provider,
        redirect_uri=payload.redirect_uri,
        code_challenge=payload.code_challenge,
    )


@auth_router.post(
    "/oidc/{provider}/link/start",
    response_model=OidcStartResponse,
    status_code=status.HTTP_200_OK,
    summary="Start authenticated OIDC account linking",
)
def oidc_link_start(
    provider: OidcProvider,
    payload: OidcStartPayload,
    auth: AuthDep,
    service: ServiceDep,
) -> OidcStartResponse:
    return service.start_oidc(
        provider=provider,
        redirect_uri=payload.redirect_uri,
        code_challenge=payload.code_challenge,
        link_user_id=auth.user.id,
    )


@auth_router.post(
    "/oidc/{provider}/callback",
    response_model=TokenPairResponse,
    status_code=status.HTTP_200_OK,
    summary="Complete Google or Apple OIDC callback",
)
def oidc_callback(
    provider: OidcProvider,
    payload: OidcCallbackPayload,
    request: Request,
    service: ServiceDep,
    user_agent: UserAgentHeader = None,
) -> TokenPairResponse:
    return service.complete_oidc(
        provider=provider,
        state=payload.state,
        authorization_code=payload.authorization_code,
        code_verifier=payload.code_verifier,
        device_id=payload.device_id,
        device_name=payload.device_name,
        ip_address=_client_ip(request),
        user_agent=user_agent,
    )


@auth_router.post(
    "/token/refresh",
    response_model=TokenPairResponse,
    status_code=status.HTTP_200_OK,
    summary="Rotate refresh token with reuse detection",
)
def refresh_tokens(
    payload: RefreshTokenPayload,
    service: ServiceDep,
) -> TokenPairResponse:
    return service.refresh_tokens(refresh_token=payload.refresh_token)


@auth_router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Revoke the current device session",
)
def logout(
    auth: AuthDep,
    service: ServiceDep,
) -> None:
    service.revoke_session(
        user_id=auth.user.id,
        target_session_id=auth.session.id,
        reason="logout",
        token_jti=auth.token_jti,
        token_exp=auth.token_exp,
    )


@auth_router.post(
    "/logout-all",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Revoke all active sessions across all devices",
)
def logout_all(
    auth: AuthDep,
    service: ServiceDep,
) -> None:
    service.revoke_all_sessions(user_id=auth.user.id, reason="logout_all")


@auth_router.get(
    "/sessions",
    response_model=list[SessionSummaryResponse],
    status_code=status.HTTP_200_OK,
    summary="List device sessions for the authenticated user",
)
def list_sessions(
    auth: AuthDep,
    service: ServiceDep,
) -> list[SessionSummaryResponse]:
    return service.list_sessions(user_id=auth.user.id, current_session_id=auth.session.id)


@auth_router.delete(
    "/sessions/{session_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Revoke a specific device session owned by the authenticated user",
)
def revoke_session(
    session_id: UUID,
    auth: AuthDep,
    service: ServiceDep,
) -> None:
    service.revoke_session(user_id=auth.user.id, target_session_id=session_id)


@auth_router.post(
    "/mfa/enroll",
    response_model=MfaEnrollResponse,
    status_code=status.HTTP_200_OK,
    summary="Enroll TOTP MFA for the authenticated user",
)
def enroll_mfa(
    auth: AuthDep,
    service: ServiceDep,
) -> MfaEnrollResponse:
    return service.enroll_mfa(user_id=auth.user.id)


@auth_router.post(
    "/mfa/verify",
    response_model=StepUpResponse,
    status_code=status.HTTP_200_OK,
    summary="Activate MFA enrollment using a TOTP code",
)
def verify_mfa(
    payload: MfaVerifyPayload,
    auth: AuthDep,
    service: ServiceDep,
) -> StepUpResponse:
    return service.verify_mfa_and_step_up(
        user_id=auth.user.id,
        session_id=auth.session.id,
        code=payload.code,
        activate=True,
    )


@auth_router.post(
    "/step-up",
    response_model=StepUpResponse,
    status_code=status.HTTP_200_OK,
    summary="Perform MFA step-up authentication for sensitive operations",
)
def step_up_auth(
    payload: MfaVerifyPayload,
    auth: AuthDep,
    service: ServiceDep,
) -> StepUpResponse:
    return service.verify_mfa_and_step_up(
        user_id=auth.user.id,
        session_id=auth.session.id,
        code=payload.code,
        activate=False,
    )


@auth_router.post(
    "/phone/change/request",
    response_model=OtpRequestResponse,
    status_code=status.HTTP_200_OK,
    summary="Request OTP to change verified phone number",
)
def request_phone_change(
    payload: PhoneChangeRequestPayload,
    request: Request,
    auth: AuthDep,
    service: ServiceDep,
) -> OtpRequestResponse:
    return service.request_phone_change(
        user_id=auth.user.id,
        new_phone=payload.new_phone,
        device_id=payload.device_id,
        ip_address=_client_ip(request),
    )


@auth_router.post(
    "/phone/change/confirm",
    status_code=status.HTTP_200_OK,
    summary="Confirm phone number change with OTP code",
)
def confirm_phone_change(
    payload: PhoneChangeConfirmPayload,
    auth: AuthDep,
    service: ServiceDep,
) -> dict[str, str]:
    masked = service.confirm_phone_change(
        user_id=auth.user.id,
        challenge_id=payload.challenge_id,
        code=payload.code,
    )
    return {"masked_phone": masked}


@auth_router.post(
    "/recovery/request",
    response_model=AccountRecoveryRequestResponse,
    status_code=status.HTTP_200_OK,
    summary="Request account recovery without leaking account existence",
)
def request_recovery(
    payload: AccountRecoveryRequestPayload,
    request: Request,
    service: ServiceDep,
) -> AccountRecoveryRequestResponse:
    return service.request_account_recovery(
        raw_phone=payload.phone,
        device_id=payload.device_id,
        ip_address=_client_ip(request),
    )


@auth_router.post(
    "/recovery/confirm",
    response_model=TokenPairResponse,
    status_code=status.HTTP_200_OK,
    summary="Confirm account recovery OTP and revoke old sessions",
)
def confirm_recovery(
    payload: AccountRecoveryConfirmPayload,
    request: Request,
    service: ServiceDep,
    user_agent: UserAgentHeader = None,
) -> TokenPairResponse:
    return service.confirm_account_recovery(
        challenge_id=payload.challenge_id,
        code=payload.code,
        new_password=payload.new_password,
        device_id=payload.device_id,
        device_name=payload.device_name,
        ip_address=_client_ip(request),
        user_agent=user_agent,
    )


@auth_router.post(
    "/account/delete-request",
    response_model=AccountDeleteResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Initiate KVKK account deletion request",
)
def request_account_deletion(
    payload: AccountDeleteRequestPayload,
    auth: AuthDep,
    service: ServiceDep,
) -> AccountDeleteResponse:
    return service.request_account_deletion(user_id=auth.user.id, reason=payload.reason)


@auth_router.post(
    "/account/delete-confirm/{request_id}",
    response_model=AccountDeleteResponse,
    status_code=status.HTTP_200_OK,
    summary="Execute account deletion and anonymize personal profile",
)
def confirm_account_deletion(
    request_id: UUID,
    auth: AuthDep,
    service: ServiceDep,
) -> AccountDeleteResponse:
    return service.execute_account_deletion(user_id=auth.user.id, request_id=request_id)


@auth_router.get(
    "/me",
    response_model=UserProfileResponse,
    status_code=status.HTTP_200_OK,
    summary="Return current authenticated user profile and roles",
)
def get_me(
    auth: AuthDep,
    service: ServiceDep,
) -> UserProfileResponse:
    roles, mfa_enabled = service.get_user_roles_and_mfa(user_id=auth.user.id)
    return UserProfileResponse(
        id=auth.user.id,
        display_name=auth.user.display_name,
        status=auth.user.status,
        platform_roles=roles,
        mfa_enabled=mfa_enabled,
    )


@auth_router.get(
    "/rbac/admin-check",
    status_code=status.HTTP_200_OK,
    summary="Verify platform_admin + active MFA + step-up authentication",
)
def admin_rbac_check(
    auth: Annotated[AuthContext, Depends(require_platform_roles("platform_admin"))],
    _step_up: Annotated[AuthContext, Depends(require_step_up())],
) -> dict[str, str]:
    return {"status": "ok", "user_id": str(auth.user.id)}


@auth_router.get(
    "/rbac/support-check",
    status_code=status.HTTP_200_OK,
    summary="Verify platform support or admin access",
)
def support_rbac_check(
    auth: Annotated[
        AuthContext,
        Depends(require_platform_roles("support", "platform_admin", require_mfa_for_admin=False)),
    ],
) -> dict[str, str]:
    return {"status": "ok", "user_id": str(auth.user.id)}


@auth_router.get(
    "/rbac/shops/{shop_id}/staff-check",
    status_code=status.HTTP_200_OK,
    summary="Verify active shop membership (owner, manager, or staff)",
)
def shop_staff_rbac_check(
    membership: Annotated[
        ShopMembership, Depends(require_shop_membership({"owner", "manager", "staff"}))
    ],
) -> dict[str, str]:
    return {"status": "ok", "role": membership.role, "shop_id": str(membership.shop_id)}


@auth_router.get(
    "/rbac/shops/{shop_id}/owner-sensitive-check",
    status_code=status.HTTP_200_OK,
    summary="Verify shop owner role with MFA step-up authentication",
)
def shop_owner_sensitive_check(
    membership: Annotated[
        ShopMembership,
        Depends(require_shop_membership({"owner"}, require_owner_step_up=True)),
    ],
) -> dict[str, str]:
    return {"status": "ok", "role": membership.role, "shop_id": str(membership.shop_id)}
