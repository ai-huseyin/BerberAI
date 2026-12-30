"""Authoritative Identity & Access service for Phase 03."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from urllib.parse import urlencode
from uuid import UUID, uuid4

from fastapi import status
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.api_standards import AppAPIError
from app.core.config import AppEnv, Settings
from app.modules.identity.models import (
    AccountDeletionRequest,
    MfaEnrollment,
    OidcAuthState,
    OtpChallenge,
    PlatformRole,
    RotatedRefreshToken,
    User,
    UserCredential,
    UserIdentity,
    UserSession,
)
from app.modules.identity.oidc import OidcTokenVerifier
from app.modules.identity.rate_limit import (
    RateLimitRule,
    SlidingWindowRateLimiter,
    SmsAbuseMonitor,
)
from app.modules.identity.schemas import (
    AccountDeleteResponse,
    AccountRecoveryRequestResponse,
    MfaEnrollResponse,
    OidcProvider,
    OidcStartResponse,
    OtpPurpose,
    OtpRequestResponse,
    RegisterRole,
    SessionSummaryResponse,
    StepUpResponse,
    TokenPairResponse,
)
from app.modules.identity.security import (
    TokenBlacklist,
    compute_pkce_s256,
    constant_time_equals,
    create_access_token,
    generate_opaque_token,
    generate_otp_code,
    generate_totp_secret,
    hash_password,
    hmac_hash,
    mask_email,
    mask_phone,
    normalize_e164_phone,
    normalize_email,
    verify_password,
    verify_totp_code,
)
from app.modules.identity.sms import SmsSender

IP_OTP_RULE = RateLimitRule(scope="otp_ip", limit=10, window_seconds=300)
IP_OTP_HOURLY_RULE = RateLimitRule(scope="otp_ip_1h", limit=20, window_seconds=3600)
PHONE_OTP_RULE = RateLimitRule(scope="otp_phone", limit=3, window_seconds=3600)
DEVICE_OTP_RULE = RateLimitRule(scope="otp_device", limit=5, window_seconds=300)
ACCOUNT_OTP_RULE = RateLimitRule(scope="otp_account", limit=5, window_seconds=300)
LOGIN_IP_RULE = RateLimitRule(scope="login_ip", limit=15, window_seconds=300)


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


class IdentityService:
    """Service layer encapsulating OTP, OIDC, password, session, MFA, and account lifecycle."""

    def __init__(
        self,
        *,
        db: Session,
        settings: Settings,
        rate_limiter: SlidingWindowRateLimiter,
        sms_sender: SmsSender,
        sms_monitor: SmsAbuseMonitor,
        oidc_verifier: OidcTokenVerifier,
        token_blacklist: TokenBlacklist | None = None,
    ) -> None:
        self._db = db
        self._settings = settings
        self._rate_limiter = rate_limiter
        self._sms_sender = sms_sender
        self._sms_monitor = sms_monitor
        self._oidc_verifier = oidc_verifier
        self._token_blacklist = token_blacklist

    def request_otp(
        self,
        *,
        raw_phone: str,
        device_id: str,
        ip_address: str,
        purpose: OtpPurpose = OtpPurpose.LOGIN,
        user_id: UUID | None = None,
        now: datetime | None = None,
    ) -> OtpRequestResponse:
        current = now or datetime.now(UTC)
        e164 = normalize_e164_phone(raw_phone)
        phone_hash = hmac_hash(self._settings.otp_hmac_secret, e164)
        ip_hash = hmac_hash(self._settings.otp_hmac_secret, ip_address)

        self._rate_limiter.check_and_record(key=ip_hash, rule=IP_OTP_RULE, now=current)
        self._rate_limiter.check_and_record(key=ip_hash, rule=IP_OTP_HOURLY_RULE, now=current)
        self._rate_limiter.check_and_record(key=phone_hash, rule=PHONE_OTP_RULE, now=current)
        self._rate_limiter.check_and_record(key=device_id, rule=DEVICE_OTP_RULE, now=current)
        if user_id is not None:
            self._rate_limiter.check_and_record(
                key=str(user_id), rule=ACCOUNT_OTP_RULE, now=current
            )

        latest = self._db.scalar(
            select(OtpChallenge)
            .where(
                OtpChallenge.phone_hash == phone_hash,
                OtpChallenge.purpose == purpose.value,
                OtpChallenge.consumed_at.is_(None),
            )
            .order_by(OtpChallenge.created_at.desc())
        )
        if latest is not None and _as_utc(latest.resend_available_at) > current:
            raise AppAPIError(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                code="OTP_RESEND_COOLDOWN",
                message="Please wait before requesting another verification code.",
            )

        code = generate_otp_code()
        code_hash = hmac_hash(self._settings.otp_hmac_secret, f"{phone_hash}:{code}")
        expires_at = current + timedelta(seconds=self._settings.otp_ttl_seconds)
        resend_at = current + timedelta(seconds=self._settings.otp_resend_cooldown_seconds)

        challenge = OtpChallenge(
            phone_hash=phone_hash,
            masked_phone=mask_phone(e164),
            purpose=purpose.value,
            code_hash=code_hash,
            attempts_used=0,
            max_attempts=self._settings.otp_max_attempts,
            resend_available_at=resend_at,
            expires_at=expires_at,
            user_id=user_id,
            ip_hash=ip_hash,
            device_id=device_id,
            created_at=current,
        )
        self._db.add(challenge)
        self._db.flush()

        self._sms_sender.send_otp(e164_phone=e164, code=code, purpose=purpose.value)
        self._sms_monitor.record_sms_sent(now=current)
        self._db.commit()

        return OtpRequestResponse(
            challenge_id=challenge.id,
            masked_phone=challenge.masked_phone,
            expires_at=expires_at,
            resend_available_at=resend_at,
            dev_otp_code=code if self._settings.app_env == AppEnv.DEVELOPMENT else None,
        )

    def _consume_otp_challenge(
        self,
        *,
        challenge_id: UUID,
        code: str,
        expected_purpose: OtpPurpose,
        now: datetime | None = None,
    ) -> OtpChallenge:
        current = now or datetime.now(UTC)
        challenge = self._db.scalar(select(OtpChallenge).where(OtpChallenge.id == challenge_id))
        if (
            challenge is None
            or challenge.purpose != expected_purpose.value
            or challenge.consumed_at is not None
        ):
            raise AppAPIError(
                status_code=status.HTTP_401_UNAUTHORIZED,
                code="INVALID_OTP",
                message="Invalid or expired verification code.",
            )

        if _as_utc(challenge.expires_at) <= current:
            raise AppAPIError(
                status_code=status.HTTP_401_UNAUTHORIZED,
                code="OTP_EXPIRED",
                message="Verification code has expired.",
            )

        if challenge.attempts_used >= challenge.max_attempts:
            raise AppAPIError(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                code="OTP_ATTEMPTS_EXCEEDED",
                message="Maximum verification attempts exceeded.",
            )

        expected_hash = hmac_hash(self._settings.otp_hmac_secret, f"{challenge.phone_hash}:{code}")
        if not constant_time_equals(expected_hash, challenge.code_hash):
            challenge.attempts_used += 1
            self._db.commit()
            raise AppAPIError(
                status_code=status.HTTP_401_UNAUTHORIZED,
                code="INVALID_OTP",
                message="Invalid or expired verification code.",
            )

        challenge.consumed_at = current
        self._db.flush()
        return challenge

    def verify_otp_and_login(
        self,
        *,
        challenge_id: UUID,
        code: str,
        device_id: str,
        device_name: str,
        display_name: str | None,
        ip_address: str,
        user_agent: str | None,
        now: datetime | None = None,
    ) -> TokenPairResponse:
        current = now or datetime.now(UTC)
        challenge = self._consume_otp_challenge(
            challenge_id=challenge_id,
            code=code,
            expected_purpose=OtpPurpose.LOGIN,
            now=current,
        )

        identity = self._db.scalar(
            select(UserIdentity).where(
                UserIdentity.provider == "phone_otp",
                UserIdentity.identifier_hash == challenge.phone_hash,
            )
        )
        if identity is None:
            user = User(
                display_name=(display_name or "Barber User").strip()[:120],
                status="active",
            )
            self._db.add(user)
            self._db.flush()
            identity = UserIdentity(
                user_id=user.id,
                provider="phone_otp",
                identifier_hash=challenge.phone_hash,
                masked_identifier=challenge.masked_phone,
                verified_at=current,
                created_at=current,
            )
            self._db.add(identity)
        else:
            existing_user = self._db.scalar(select(User).where(User.id == identity.user_id))
            if existing_user is None or existing_user.status != "active":
                raise AppAPIError(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    code="INVALID_CREDENTIALS",
                    message="Authentication failed.",
                )
            user = existing_user

        return self._issue_session_tokens(
            user_id=user.id,
            device_id=device_id,
            device_name=device_name,
            ip_address=ip_address,
            user_agent=user_agent,
            now=current,
        )

    def set_password(self, *, user_id: UUID, password: str, now: datetime | None = None) -> None:
        current = now or datetime.now(UTC)
        pw_hash = hash_password(password)
        existing = self._db.scalar(select(UserCredential).where(UserCredential.user_id == user_id))
        if existing is None:
            self._db.add(UserCredential(user_id=user_id, password_hash=pw_hash, updated_at=current))
        else:
            existing.password_hash = pw_hash
            existing.updated_at = current
        self._db.commit()

    def login_with_password(
        self,
        *,
        raw_phone: str,
        password: str,
        device_id: str,
        device_name: str,
        ip_address: str,
        user_agent: str | None,
        now: datetime | None = None,
    ) -> TokenPairResponse:
        current = now or datetime.now(UTC)
        ip_hash = hmac_hash(self._settings.otp_hmac_secret, ip_address)
        self._rate_limiter.check_and_record(key=ip_hash, rule=LOGIN_IP_RULE, now=current)

        try:
            e164 = normalize_e164_phone(raw_phone)
        except AppAPIError as exc:
            raise AppAPIError(
                status_code=status.HTTP_401_UNAUTHORIZED,
                code="INVALID_CREDENTIALS",
                message="Invalid phone or password.",
            ) from exc

        phone_hash = hmac_hash(self._settings.otp_hmac_secret, e164)
        identity = self._db.scalar(
            select(UserIdentity).where(
                UserIdentity.provider == "phone_otp",
                UserIdentity.identifier_hash == phone_hash,
            )
        )
        if identity is None:
            raise AppAPIError(
                status_code=status.HTTP_401_UNAUTHORIZED,
                code="INVALID_CREDENTIALS",
                message="Invalid phone or password.",
            )

        user = self._db.scalar(select(User).where(User.id == identity.user_id))
        cred = self._db.scalar(
            select(UserCredential).where(UserCredential.user_id == identity.user_id)
        )
        if (
            user is None
            or user.status != "active"
            or cred is None
            or not verify_password(password, cred.password_hash)
        ):
            raise AppAPIError(
                status_code=status.HTTP_401_UNAUTHORIZED,
                code="INVALID_CREDENTIALS",
                message="Invalid phone or password.",
            )

        return self._issue_session_tokens(
            user_id=user.id,
            device_id=device_id,
            device_name=device_name,
            ip_address=ip_address,
            user_agent=user_agent,
            now=current,
        )

    def register_with_email(
        self,
        *,
        raw_email: str,
        password: str,
        display_name: str,
        role: RegisterRole,
        device_id: str,
        device_name: str,
        ip_address: str,
        user_agent: str | None,
        now: datetime | None = None,
    ) -> TokenPairResponse:
        current = now or datetime.now(UTC)
        ip_hash = hmac_hash(self._settings.otp_hmac_secret, ip_address)
        self._rate_limiter.check_and_record(key=ip_hash, rule=LOGIN_IP_RULE, now=current)

        email = normalize_email(raw_email)
        email_hash = hmac_hash(self._settings.otp_hmac_secret, f"email:{email}")

        existing = self._db.scalar(
            select(UserIdentity).where(
                UserIdentity.provider == "email",
                UserIdentity.identifier_hash == email_hash,
            )
        )
        if existing is not None:
            raise AppAPIError(
                status_code=status.HTTP_409_CONFLICT,
                code="EMAIL_ALREADY_REGISTERED",
                message="An account with this email already exists.",
            )

        pw_hash = hash_password(password)
        user = User(
            display_name=display_name.strip()[:120] or "Barber User",
            status="active",
        )
        self._db.add(user)
        self._db.flush()

        self._db.add(
            UserIdentity(
                user_id=user.id,
                provider="email",
                identifier_hash=email_hash,
                masked_identifier=mask_email(email)[:64],
                verified_at=current,
                created_at=current,
            )
        )
        self._db.add(
            UserCredential(
                user_id=user.id,
                password_hash=pw_hash,
                updated_at=current,
            )
        )
        self._db.add(
            PlatformRole(
                user_id=user.id,
                role=role.value,
                created_at=current,
            )
        )
        self._db.flush()

        return self._issue_session_tokens(
            user_id=user.id,
            device_id=device_id,
            device_name=device_name,
            ip_address=ip_address,
            user_agent=user_agent,
            now=current,
        )

    def login_with_email(
        self,
        *,
        raw_email: str,
        password: str,
        device_id: str,
        device_name: str,
        ip_address: str,
        user_agent: str | None,
        now: datetime | None = None,
    ) -> TokenPairResponse:
        current = now or datetime.now(UTC)
        ip_hash = hmac_hash(self._settings.otp_hmac_secret, ip_address)
        self._rate_limiter.check_and_record(key=ip_hash, rule=LOGIN_IP_RULE, now=current)

        try:
            email = normalize_email(raw_email)
        except AppAPIError as exc:
            raise AppAPIError(
                status_code=status.HTTP_401_UNAUTHORIZED,
                code="INVALID_CREDENTIALS",
                message="Invalid email or password.",
            ) from exc

        email_hash = hmac_hash(self._settings.otp_hmac_secret, f"email:{email}")
        identity = self._db.scalar(
            select(UserIdentity).where(
                UserIdentity.provider == "email",
                UserIdentity.identifier_hash == email_hash,
            )
        )
        if identity is None:
            raise AppAPIError(
                status_code=status.HTTP_401_UNAUTHORIZED,
                code="INVALID_CREDENTIALS",
                message="Invalid email or password.",
            )

        user = self._db.scalar(select(User).where(User.id == identity.user_id))
        cred = self._db.scalar(
            select(UserCredential).where(UserCredential.user_id == identity.user_id)
        )
        if (
            user is None
            or user.status != "active"
            or cred is None
            or not verify_password(password, cred.password_hash)
        ):
            raise AppAPIError(
                status_code=status.HTTP_401_UNAUTHORIZED,
                code="INVALID_CREDENTIALS",
                message="Invalid email or password.",
            )

        return self._issue_session_tokens(
            user_id=user.id,
            device_id=device_id,
            device_name=device_name,
            ip_address=ip_address,
            user_agent=user_agent,
            now=current,
        )

    def start_oidc(
        self,
        *,
        provider: OidcProvider,
        redirect_uri: str,
        code_challenge: str,
        link_user_id: UUID | None = None,
        now: datetime | None = None,
    ) -> OidcStartResponse:
        current = now or datetime.now(UTC)
        state = generate_opaque_token(24)
        nonce = generate_opaque_token(24)
        state_hash = hmac_hash(self._settings.otp_hmac_secret, state)
        expires_at = current + timedelta(minutes=10)

        record = OidcAuthState(
            provider=provider.value,
            state_hash=state_hash,
            nonce=nonce,
            code_challenge=code_challenge,
            redirect_uri=redirect_uri,
            link_user_id=link_user_id,
            expires_at=expires_at,
            created_at=current,
        )
        self._db.add(record)
        self._db.commit()

        base_url = (
            "https://accounts.google.com/o/oauth2/v2/auth"
            if provider == OidcProvider.GOOGLE
            else "https://appleid.apple.com/auth/authorize"
        )
        client_id = (
            self._settings.oidc_google_client_id
            if provider == OidcProvider.GOOGLE
            else self._settings.oidc_apple_client_id
        )
        query = urlencode(
            {
                "client_id": client_id,
                "redirect_uri": redirect_uri,
                "response_type": "code",
                "scope": "openid email profile",
                "state": state,
                "nonce": nonce,
                "code_challenge": code_challenge,
                "code_challenge_method": "S256",
            }
        )
        return OidcStartResponse(
            provider=provider,
            state=state,
            nonce=nonce,
            authorization_url=f"{base_url}?{query}",
            expires_at=expires_at,
        )

    def complete_oidc(
        self,
        *,
        provider: OidcProvider,
        state: str,
        authorization_code: str,
        code_verifier: str,
        device_id: str,
        device_name: str,
        ip_address: str,
        user_agent: str | None,
        now: datetime | None = None,
    ) -> TokenPairResponse:
        current = now or datetime.now(UTC)
        state_hash = hmac_hash(self._settings.otp_hmac_secret, state)
        auth_state = self._db.scalar(
            select(OidcAuthState).where(
                OidcAuthState.state_hash == state_hash,
                OidcAuthState.provider == provider.value,
            )
        )
        if (
            auth_state is None
            or auth_state.consumed_at is not None
            or _as_utc(auth_state.expires_at) <= current
        ):
            raise AppAPIError(
                status_code=status.HTTP_401_UNAUTHORIZED,
                code="INVALID_OIDC_STATE",
                message="Invalid or expired OIDC state.",
            )

        if not constant_time_equals(compute_pkce_s256(code_verifier), auth_state.code_challenge):
            raise AppAPIError(
                status_code=status.HTTP_401_UNAUTHORIZED,
                code="INVALID_PKCE",
                message="PKCE verification failed.",
            )

        auth_state.consumed_at = current
        self._db.flush()

        try:
            claims = self._oidc_verifier.exchange_and_verify(
                provider=provider.value,
                authorization_code=authorization_code,
                code_verifier=code_verifier,
                redirect_uri=auth_state.redirect_uri,
                expected_nonce=auth_state.nonce,
            )
        except ValueError as exc:
            self._db.commit()
            raise AppAPIError(
                status_code=status.HTTP_401_UNAUTHORIZED,
                code="INVALID_OIDC_TOKEN",
                message="OIDC verification failed.",
            ) from exc

        if not claims.email_verified:
            self._db.commit()
            raise AppAPIError(
                status_code=status.HTTP_403_FORBIDDEN,
                code="OIDC_EMAIL_UNVERIFIED",
                message="Verified email is required for social sign-in.",
            )

        sub_hash = hmac_hash(self._settings.otp_hmac_secret, f"{provider.value}:{claims.subject}")
        existing_identity = self._db.scalar(
            select(UserIdentity).where(
                UserIdentity.provider == provider.value,
                UserIdentity.identifier_hash == sub_hash,
            )
        )

        if auth_state.link_user_id is not None:
            if (
                existing_identity is not None
                and existing_identity.user_id != auth_state.link_user_id
            ):
                raise AppAPIError(
                    status_code=status.HTTP_409_CONFLICT,
                    code="IDENTITY_ALREADY_LINKED",
                    message="This social identity is already linked to another account.",
                )
            user = self._db.scalar(select(User).where(User.id == auth_state.link_user_id))
            if user is None or user.status != "active":
                raise AppAPIError(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    code="INVALID_CREDENTIALS",
                    message="Account is not active.",
                )
            if existing_identity is None:
                self._db.add(
                    UserIdentity(
                        user_id=user.id,
                        provider=provider.value,
                        identifier_hash=sub_hash,
                        masked_identifier=(claims.email or claims.subject)[:64],
                        verified_at=current,
                        created_at=current,
                    )
                )
        else:
            if existing_identity is not None:
                existing_user = self._db.scalar(
                    select(User).where(User.id == existing_identity.user_id)
                )
                if existing_user is None or existing_user.status != "active":
                    raise AppAPIError(
                        status_code=status.HTTP_401_UNAUTHORIZED,
                        code="INVALID_CREDENTIALS",
                        message="Authentication failed.",
                    )
                user = existing_user
            else:
                user = User(
                    display_name=(claims.display_name or "Social User").strip()[:120],
                    status="active",
                )
                self._db.add(user)
                self._db.flush()
                self._db.add(
                    UserIdentity(
                        user_id=user.id,
                        provider=provider.value,
                        identifier_hash=sub_hash,
                        masked_identifier=(claims.email or claims.subject)[:64],
                        verified_at=current,
                        created_at=current,
                    )
                )

        if claims.intended_role == "barber":
            has_barber = self._db.scalar(
                select(PlatformRole).where(
                    PlatformRole.user_id == user.id,
                    PlatformRole.role == "barber",
                    PlatformRole.revoked_at.is_(None),
                )
            )
            if has_barber is None:
                self._db.add(
                    PlatformRole(
                        user_id=user.id,
                        role="barber",
                        created_at=current,
                    )
                )
                self._db.flush()

        return self._issue_session_tokens(
            user_id=user.id,
            device_id=device_id,
            device_name=device_name,
            ip_address=ip_address,
            user_agent=user_agent,
            now=current,
        )

    def _issue_session_tokens(
        self,
        *,
        user_id: UUID,
        device_id: str,
        device_name: str,
        ip_address: str,
        user_agent: str | None,
        now: datetime,
    ) -> TokenPairResponse:
        refresh_token = generate_opaque_token(48)
        refresh_hash = hmac_hash(self._settings.otp_hmac_secret, refresh_token)
        family_id = uuid4()
        session = UserSession(
            user_id=user_id,
            device_id=device_id,
            device_name=device_name[:120],
            ip_hash=hmac_hash(self._settings.otp_hmac_secret, ip_address),
            user_agent=user_agent[:256] if user_agent else None,
            token_family_id=family_id,
            refresh_token_hash=refresh_hash,
            expires_at=now + timedelta(days=self._settings.refresh_token_ttl_days),
            last_used_at=now,
            created_at=now,
        )
        self._db.add(session)
        self._db.commit()

        access_token = create_access_token(
            user_id=user_id,
            session_id=session.id,
            secret=self._settings.jwt_secret_key,
            ttl_minutes=self._settings.access_token_ttl_minutes,
            now=now,
        )
        return TokenPairResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            expires_in_seconds=self._settings.access_token_ttl_minutes * 60,
            session_id=session.id,
            user_id=user_id,
        )

    def refresh_tokens(
        self, *, refresh_token: str, now: datetime | None = None
    ) -> TokenPairResponse:
        current = now or datetime.now(UTC)
        token_hash = hmac_hash(self._settings.otp_hmac_secret, refresh_token)

        reused = self._db.scalar(
            select(RotatedRefreshToken).where(RotatedRefreshToken.token_hash == token_hash)
        )
        if reused is not None:
            family_sessions = list(
                self._db.scalars(
                    select(UserSession.id).where(
                        UserSession.token_family_id == reused.token_family_id,
                        UserSession.revoked_at.is_(None),
                    )
                ).all()
            )
            self._db.execute(
                update(UserSession)
                .where(
                    UserSession.token_family_id == reused.token_family_id,
                    UserSession.revoked_at.is_(None),
                )
                .values(revoked_at=current, revoke_reason="refresh_token_reuse_detected")
            )
            self._db.commit()
            if self._token_blacklist is not None:
                ttl = self._settings.access_token_ttl_minutes * 60
                for sid in family_sessions:
                    self._token_blacklist.blacklist_session(session_id=sid, ttl_seconds=ttl)
            raise AppAPIError(
                status_code=status.HTTP_401_UNAUTHORIZED,
                code="TOKEN_REUSE_DETECTED",
                message="Refresh token reuse detected. Session family has been revoked.",
            )

        session = self._db.scalar(
            select(UserSession).where(UserSession.refresh_token_hash == token_hash)
        )
        if (
            session is None
            or session.revoked_at is not None
            or _as_utc(session.expires_at) <= current
        ):
            raise AppAPIError(
                status_code=status.HTTP_401_UNAUTHORIZED,
                code="INVALID_REFRESH_TOKEN",
                message="Invalid or expired refresh token.",
            )

        user = self._db.scalar(select(User).where(User.id == session.user_id))
        if user is None or user.status != "active":
            raise AppAPIError(
                status_code=status.HTTP_401_UNAUTHORIZED,
                code="INVALID_REFRESH_TOKEN",
                message="Account is not active.",
            )

        self._db.add(
            RotatedRefreshToken(
                session_id=session.id,
                token_family_id=session.token_family_id,
                token_hash=token_hash,
                rotated_at=current,
            )
        )
        new_refresh = generate_opaque_token(48)
        session.refresh_token_hash = hmac_hash(self._settings.otp_hmac_secret, new_refresh)
        session.last_used_at = current
        self._db.commit()

        mfa_at = _as_utc(session.mfa_verified_at) if session.mfa_verified_at else None
        access_token = create_access_token(
            user_id=session.user_id,
            session_id=session.id,
            secret=self._settings.jwt_secret_key,
            ttl_minutes=self._settings.access_token_ttl_minutes,
            mfa_verified_at=mfa_at,
            now=current,
        )
        return TokenPairResponse(
            access_token=access_token,
            refresh_token=new_refresh,
            expires_in_seconds=self._settings.access_token_ttl_minutes * 60,
            session_id=session.id,
            user_id=session.user_id,
        )

    def list_sessions(
        self, *, user_id: UUID, current_session_id: UUID
    ) -> list[SessionSummaryResponse]:
        sessions = self._db.scalars(
            select(UserSession)
            .where(UserSession.user_id == user_id)
            .order_by(UserSession.created_at.desc())
        ).all()
        return [
            SessionSummaryResponse(
                id=s.id,
                device_id=s.device_id,
                device_name=s.device_name,
                last_used_at=s.last_used_at,
                expires_at=s.expires_at,
                revoked_at=s.revoked_at,
                mfa_verified_at=s.mfa_verified_at,
                is_current=s.id == current_session_id,
            )
            for s in sessions
        ]

    def revoke_session(
        self,
        *,
        user_id: UUID,
        target_session_id: UUID,
        reason: str = "user_revoked",
        now: datetime | None = None,
        token_jti: str | None = None,
        token_exp: int | None = None,
    ) -> None:
        current = now or datetime.now(UTC)
        session = self._db.scalar(select(UserSession).where(UserSession.id == target_session_id))
        if session is None or session.user_id != user_id:
            raise AppAPIError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="SESSION_NOT_FOUND",
                message="Session not found.",
            )
        if session.revoked_at is None:
            session.revoked_at = current
            session.revoke_reason = reason
            self._db.commit()
        if self._token_blacklist is not None:
            ttl = self._settings.access_token_ttl_minutes * 60
            self._token_blacklist.blacklist_session(session_id=target_session_id, ttl_seconds=ttl)
            if token_jti:
                self._token_blacklist.blacklist_token(
                    jti=token_jti,
                    expires_at_ts=token_exp,
                    ttl_seconds=ttl,
                )

    def revoke_all_sessions(
        self,
        *,
        user_id: UUID,
        reason: str = "logout_all",
        now: datetime | None = None,
    ) -> int:
        current = now or datetime.now(UTC)
        active_ids = list(
            self._db.scalars(
                select(UserSession.id).where(
                    UserSession.user_id == user_id,
                    UserSession.revoked_at.is_(None),
                )
            ).all()
        )
        result = self._db.execute(
            update(UserSession)
            .where(UserSession.user_id == user_id, UserSession.revoked_at.is_(None))
            .values(revoked_at=current, revoke_reason=reason)
        )
        self._db.commit()
        if self._token_blacklist is not None:
            ttl = self._settings.access_token_ttl_minutes * 60
            for sid in active_ids:
                self._token_blacklist.blacklist_session(session_id=sid, ttl_seconds=ttl)
        return int(getattr(result, "rowcount", 0) or 0)

    def enroll_mfa(self, *, user_id: UUID, now: datetime | None = None) -> MfaEnrollResponse:
        current = now or datetime.now(UTC)
        secret = generate_totp_secret()
        recovery_codes = [generate_opaque_token(6) for _ in range(8)]
        hashes = [hmac_hash(self._settings.otp_hmac_secret, c) for c in recovery_codes]

        existing = self._db.scalar(select(MfaEnrollment).where(MfaEnrollment.user_id == user_id))
        if existing is None:
            self._db.add(
                MfaEnrollment(
                    user_id=user_id,
                    totp_secret=secret,
                    is_active=False,
                    recovery_codes_hashes=json.dumps(hashes),
                    created_at=current,
                )
            )
        else:
            existing.totp_secret = secret
            existing.is_active = False
            existing.verified_at = None
            existing.recovery_codes_hashes = json.dumps(hashes)
        self._db.commit()

        uri = f"otpauth://totp/BarberPlatform:{user_id}?secret={secret}&issuer=BarberPlatform"
        return MfaEnrollResponse(
            totp_secret=secret,
            provisioning_uri=uri,
            recovery_codes=recovery_codes,
        )

    def verify_mfa_and_step_up(
        self,
        *,
        user_id: UUID,
        session_id: UUID,
        code: str,
        activate: bool = False,
        now: datetime | None = None,
    ) -> StepUpResponse:
        current = now or datetime.now(UTC)
        enrollment = self._db.scalar(select(MfaEnrollment).where(MfaEnrollment.user_id == user_id))
        if enrollment is None or (not activate and not enrollment.is_active):
            raise AppAPIError(
                status_code=status.HTTP_403_FORBIDDEN,
                code="MFA_NOT_ENROLLED",
                message="MFA enrollment is required.",
            )

        if not verify_totp_code(enrollment.totp_secret, code, now=current):
            raise AppAPIError(
                status_code=status.HTTP_401_UNAUTHORIZED,
                code="INVALID_MFA_CODE",
                message="Invalid MFA verification code.",
            )

        if activate:
            enrollment.is_active = True
            enrollment.verified_at = current

        session = self._db.scalar(select(UserSession).where(UserSession.id == session_id))
        if session is None or session.revoked_at is not None:
            raise AppAPIError(
                status_code=status.HTTP_401_UNAUTHORIZED,
                code="SESSION_REVOKED",
                message="Session is no longer active.",
            )
        session.mfa_verified_at = current
        self._db.commit()

        access_token = create_access_token(
            user_id=user_id,
            session_id=session_id,
            secret=self._settings.jwt_secret_key,
            ttl_minutes=self._settings.access_token_ttl_minutes,
            mfa_verified_at=current,
            now=current,
        )
        return StepUpResponse(
            access_token=access_token,
            mfa_verified_at=current,
            step_up_valid_seconds=self._settings.step_up_ttl_seconds,
        )

    def request_phone_change(
        self,
        *,
        user_id: UUID,
        new_phone: str,
        device_id: str,
        ip_address: str,
        now: datetime | None = None,
    ) -> OtpRequestResponse:
        e164 = normalize_e164_phone(new_phone)
        phone_hash = hmac_hash(self._settings.otp_hmac_secret, e164)
        conflict = self._db.scalar(
            select(UserIdentity).where(
                UserIdentity.provider == "phone_otp",
                UserIdentity.identifier_hash == phone_hash,
                UserIdentity.user_id != user_id,
            )
        )
        if conflict is not None:
            raise AppAPIError(
                status_code=status.HTTP_409_CONFLICT,
                code="PHONE_ALREADY_IN_USE",
                message="This phone number is already linked to another account.",
            )
        return self.request_otp(
            raw_phone=e164,
            device_id=device_id,
            ip_address=ip_address,
            purpose=OtpPurpose.PHONE_CHANGE,
            user_id=user_id,
            now=now,
        )

    def confirm_phone_change(
        self,
        *,
        user_id: UUID,
        challenge_id: UUID,
        code: str,
        now: datetime | None = None,
    ) -> str:
        current = now or datetime.now(UTC)
        challenge = self._consume_otp_challenge(
            challenge_id=challenge_id,
            code=code,
            expected_purpose=OtpPurpose.PHONE_CHANGE,
            now=current,
        )
        if challenge.user_id != user_id:
            raise AppAPIError(
                status_code=status.HTTP_403_FORBIDDEN,
                code="FORBIDDEN",
                message="Challenge does not belong to the authenticated user.",
            )

        existing = self._db.scalar(
            select(UserIdentity).where(
                UserIdentity.user_id == user_id,
                UserIdentity.provider == "phone_otp",
            )
        )
        if existing is None:
            self._db.add(
                UserIdentity(
                    user_id=user_id,
                    provider="phone_otp",
                    identifier_hash=challenge.phone_hash,
                    masked_identifier=challenge.masked_phone,
                    verified_at=current,
                    created_at=current,
                )
            )
        else:
            existing.identifier_hash = challenge.phone_hash
            existing.masked_identifier = challenge.masked_phone
            existing.verified_at = current
        self._db.commit()
        return challenge.masked_phone

    def request_account_recovery(
        self,
        *,
        raw_phone: str,
        device_id: str,
        ip_address: str,
        now: datetime | None = None,
    ) -> AccountRecoveryRequestResponse:
        e164 = normalize_e164_phone(raw_phone)
        phone_hash = hmac_hash(self._settings.otp_hmac_secret, e164)
        identity = self._db.scalar(
            select(UserIdentity).where(
                UserIdentity.provider == "phone_otp",
                UserIdentity.identifier_hash == phone_hash,
            )
        )
        if identity is None:
            return AccountRecoveryRequestResponse(accepted=True, challenge_id=None)

        resp = self.request_otp(
            raw_phone=e164,
            device_id=device_id,
            ip_address=ip_address,
            purpose=OtpPurpose.ACCOUNT_RECOVERY,
            user_id=identity.user_id,
            now=now,
        )
        return AccountRecoveryRequestResponse(accepted=True, challenge_id=resp.challenge_id)

    def confirm_account_recovery(
        self,
        *,
        challenge_id: UUID,
        code: str,
        new_password: str | None,
        device_id: str,
        device_name: str,
        ip_address: str,
        user_agent: str | None,
        now: datetime | None = None,
    ) -> TokenPairResponse:
        current = now or datetime.now(UTC)
        challenge = self._consume_otp_challenge(
            challenge_id=challenge_id,
            code=code,
            expected_purpose=OtpPurpose.ACCOUNT_RECOVERY,
            now=current,
        )
        if challenge.user_id is None:
            raise AppAPIError(
                status_code=status.HTTP_401_UNAUTHORIZED,
                code="INVALID_OTP",
                message="Recovery challenge is invalid.",
            )
        user = self._db.scalar(select(User).where(User.id == challenge.user_id))
        if user is None or user.status != "active":
            raise AppAPIError(
                status_code=status.HTTP_401_UNAUTHORIZED,
                code="INVALID_CREDENTIALS",
                message="Account is not active.",
            )

        if new_password is not None:
            pw_hash = hash_password(new_password)
            cred = self._db.scalar(select(UserCredential).where(UserCredential.user_id == user.id))
            if cred is None:
                self._db.add(
                    UserCredential(user_id=user.id, password_hash=pw_hash, updated_at=current)
                )
            else:
                cred.password_hash = pw_hash
                cred.updated_at = current

        self.revoke_all_sessions(user_id=user.id, reason="account_recovery", now=current)
        return self._issue_session_tokens(
            user_id=user.id,
            device_id=device_id,
            device_name=device_name,
            ip_address=ip_address,
            user_agent=user_agent,
            now=current,
        )

    def request_account_deletion(
        self,
        *,
        user_id: UUID,
        reason: str | None,
        now: datetime | None = None,
    ) -> AccountDeleteResponse:
        current = now or datetime.now(UTC)
        req = AccountDeletionRequest(
            user_id=user_id,
            status="pending",
            reason=reason,
            requested_at=current,
        )
        self._db.add(req)
        self._db.commit()
        return AccountDeleteResponse(request_id=req.id, status=req.status, anonymized_at=None)

    def execute_account_deletion(
        self,
        *,
        user_id: UUID,
        request_id: UUID,
        now: datetime | None = None,
    ) -> AccountDeleteResponse:
        """Anonymize personal profile & remove auth identities while preserving legal records."""
        current = now or datetime.now(UTC)
        req = self._db.scalar(
            select(AccountDeletionRequest).where(
                AccountDeletionRequest.id == request_id,
                AccountDeletionRequest.user_id == user_id,
            )
        )
        if req is None:
            raise AppAPIError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="DELETION_REQUEST_NOT_FOUND",
                message="Account deletion request not found.",
            )

        user = self._db.scalar(select(User).where(User.id == user_id))
        if user is None:
            raise AppAPIError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="USER_NOT_FOUND",
                message="User not found.",
            )

        user.display_name = f"Deleted User {str(user.id)[:8]}"
        user.avatar_url = None
        user.status = "deleted"
        user.is_anonymized = True
        user.anonymized_at = current
        user.deleted_at = current

        for identity in self._db.scalars(
            select(UserIdentity).where(UserIdentity.user_id == user_id)
        ).all():
            self._db.delete(identity)

        cred = self._db.scalar(select(UserCredential).where(UserCredential.user_id == user_id))
        if cred is not None:
            self._db.delete(cred)

        mfa = self._db.scalar(select(MfaEnrollment).where(MfaEnrollment.user_id == user_id))
        if mfa is not None:
            self._db.delete(mfa)

        self._db.execute(
            update(UserSession)
            .where(UserSession.user_id == user_id, UserSession.revoked_at.is_(None))
            .values(revoked_at=current, revoke_reason="account_deleted")
        )

        req.status = "completed"
        req.completed_at = current
        self._db.commit()
        return AccountDeleteResponse(
            request_id=req.id,
            status=req.status,
            anonymized_at=user.anonymized_at,
        )

    def get_user_roles_and_mfa(self, *, user_id: UUID) -> tuple[list[str], bool]:
        roles = list(
            self._db.scalars(
                select(PlatformRole.role).where(
                    PlatformRole.user_id == user_id,
                    PlatformRole.revoked_at.is_(None),
                )
            ).all()
        )
        mfa = self._db.scalar(
            select(MfaEnrollment).where(
                MfaEnrollment.user_id == user_id,
                MfaEnrollment.is_active.is_(True),
            )
        )
        return roles, mfa is not None
