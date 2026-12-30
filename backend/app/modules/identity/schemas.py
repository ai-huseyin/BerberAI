"""Pydantic schemas for Phase 03 Identity & Access API."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from uuid import UUID

from pydantic import BaseModel, Field


class OtpPurpose(StrEnum):
    LOGIN = "login"
    PHONE_CHANGE = "phone_change"
    ACCOUNT_RECOVERY = "account_recovery"


class OidcProvider(StrEnum):
    GOOGLE = "google"
    APPLE = "apple"


class RegisterRole(StrEnum):
    CUSTOMER = "customer"
    BARBER = "barber"


class EmailRegisterPayload(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=8, max_length=128)
    display_name: str = Field(min_length=1, max_length=120)
    role: RegisterRole = RegisterRole.CUSTOMER
    device_id: str = Field(default="web-device-1", min_length=1, max_length=128)
    device_name: str = Field(default="Web / Mobile", min_length=1, max_length=120)


class EmailLoginPayload(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=128)
    device_id: str = Field(default="web-device-1", min_length=1, max_length=128)
    device_name: str = Field(default="Web / Mobile", min_length=1, max_length=120)


class OtpRequestPayload(BaseModel):
    phone: str = Field(min_length=7, max_length=32)
    device_id: str = Field(min_length=1, max_length=128)
    device_name: str = Field(default="Mobile Device", min_length=1, max_length=120)
    purpose: OtpPurpose = OtpPurpose.LOGIN


class OtpRequestResponse(BaseModel):
    challenge_id: UUID
    masked_phone: str
    expires_at: datetime
    resend_available_at: datetime
    dev_otp_code: str | None = None


class OtpVerifyPayload(BaseModel):
    challenge_id: UUID
    code: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")
    device_id: str = Field(min_length=1, max_length=128)
    device_name: str = Field(default="Mobile Device", min_length=1, max_length=120)
    display_name: str | None = Field(default=None, min_length=1, max_length=120)


class PasswordSetPayload(BaseModel):
    password: str = Field(min_length=8, max_length=128)


class PasswordLoginPayload(BaseModel):
    phone: str = Field(min_length=7, max_length=32)
    password: str = Field(min_length=1, max_length=128)
    device_id: str = Field(min_length=1, max_length=128)
    device_name: str = Field(default="Mobile Device", min_length=1, max_length=120)


class OidcStartPayload(BaseModel):
    redirect_uri: str = Field(min_length=1, max_length=512)
    code_challenge: str = Field(min_length=43, max_length=128)


class OidcStartResponse(BaseModel):
    provider: OidcProvider
    state: str
    nonce: str
    authorization_url: str
    expires_at: datetime


class OidcCallbackPayload(BaseModel):
    state: str = Field(min_length=16, max_length=256)
    authorization_code: str = Field(min_length=1, max_length=512)
    code_verifier: str = Field(min_length=43, max_length=128)
    device_id: str = Field(min_length=1, max_length=128)
    device_name: str = Field(default="Mobile Device", min_length=1, max_length=120)


class TokenPairResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"  # noqa: S105
    expires_in_seconds: int
    session_id: UUID
    user_id: UUID


class RefreshTokenPayload(BaseModel):
    refresh_token: str = Field(min_length=16, max_length=512)


class SessionSummaryResponse(BaseModel):
    id: UUID
    device_id: str
    device_name: str
    last_used_at: datetime
    expires_at: datetime
    revoked_at: datetime | None = None
    mfa_verified_at: datetime | None = None
    is_current: bool = False


class MfaEnrollResponse(BaseModel):
    totp_secret: str
    provisioning_uri: str
    recovery_codes: list[str]


class MfaVerifyPayload(BaseModel):
    code: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")


class StepUpResponse(BaseModel):
    access_token: str
    mfa_verified_at: datetime
    step_up_valid_seconds: int


class PhoneChangeRequestPayload(BaseModel):
    new_phone: str = Field(min_length=7, max_length=32)
    device_id: str = Field(min_length=1, max_length=128)


class PhoneChangeConfirmPayload(BaseModel):
    challenge_id: UUID
    code: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")


class AccountRecoveryRequestPayload(BaseModel):
    phone: str = Field(min_length=7, max_length=32)
    device_id: str = Field(min_length=1, max_length=128)


class AccountRecoveryRequestResponse(BaseModel):
    accepted: bool = True
    message: str = "If an account matches, a recovery verification code has been sent."
    challenge_id: UUID | None = None


class AccountRecoveryConfirmPayload(BaseModel):
    challenge_id: UUID
    code: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")
    new_password: str | None = Field(default=None, min_length=8, max_length=128)
    device_id: str = Field(min_length=1, max_length=128)
    device_name: str = Field(default="Recovery Device", min_length=1, max_length=120)


class AccountDeleteRequestPayload(BaseModel):
    reason: str | None = Field(default=None, max_length=256)


class AccountDeleteResponse(BaseModel):
    request_id: UUID
    status: str
    anonymized_at: datetime | None = None


class UserProfileResponse(BaseModel):
    id: UUID
    display_name: str
    status: str
    platform_roles: list[str]
    mfa_enabled: bool
