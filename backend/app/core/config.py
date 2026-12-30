"""Environment configuration and validation for Barber Platform backend."""

from decimal import Decimal
from enum import StrEnum
from functools import lru_cache

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class AppEnv(StrEnum):
    """Supported isolated runtime environments."""

    DEVELOPMENT = "development"
    TEST = "test"
    STAGING = "staging"
    PRODUCTION = "production"


_INSECURE_SECRET_PREFIXES = ("dev-only-", "change-me-", "example-")


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "barber-platform-api"
    app_env: AppEnv = AppEnv.DEVELOPMENT
    debug: bool = False
    database_url: str = Field(
        default="postgresql+psycopg://barber:barber@localhost:5432/barber_dev"
    )
    redis_url: str = Field(default="redis://localhost:6379/0")
    jwt_secret_key: str = Field(default="dev-only-not-for-production")
    otp_hmac_secret: str = Field(default="dev-only-otp-hmac-secret")
    media_signing_secret: str = Field(default="dev-only-media-signing-secret")
    access_token_ttl_minutes: int = Field(default=15, ge=1, le=60)
    refresh_token_ttl_days: int = Field(default=30, ge=1, le=90)
    otp_ttl_seconds: int = Field(default=180, ge=60, le=900)
    otp_resend_cooldown_seconds: int = Field(default=60, ge=10, le=300)
    otp_max_attempts: int = Field(default=3, ge=1, le=10)
    step_up_ttl_seconds: int = Field(default=600, ge=60, le=1800)
    admin_session_max_age_seconds: int = Field(default=3600, ge=300, le=14400)
    export_signed_url_ttl_seconds: int = Field(default=900, ge=60, le=3600)
    export_rate_limit_per_15m: int = Field(default=5, ge=1, le=100)
    sms_abuse_threshold_per_hour: int = Field(default=100, ge=1)
    api_rate_limit_enabled: bool = Field(default=True)
    api_rate_limit_per_minute: int = Field(default=600, ge=10, le=10000)
    rate_limit_ban_threshold: int = Field(default=5, ge=2, le=50)
    rate_limit_ban_seconds: int = Field(default=300, ge=30, le=3600)
    cors_allowed_origins: list[str] = Field(
        default_factory=lambda: [
            "https://verdant-dieffenbachia-b26dc9.netlify.app",
            "http://localhost:8080",
            "http://127.0.0.1:8080",
            "http://localhost:3000",
            "http://127.0.0.1:3000",
            "http://localhost:3003",
            "http://127.0.0.1:3003",
        ]
    )
    data_encryption_key: str = Field(default="dev-only-aes256-encryption-key-32b")
    media_max_image_bytes: int = Field(default=5 * 1024 * 1024, ge=1024)
    media_max_doc_bytes: int = Field(default=10 * 1024 * 1024, ge=1024)
    media_signed_url_ttl_seconds: int = Field(default=900, ge=60, le=86400)
    staff_invite_ttl_hours: int = Field(default=72, ge=1, le=720)
    booking_reminder_lead_minutes: int = Field(default=120, ge=1, le=1440)
    notification_worker_max_retries: int = Field(default=5, ge=1, le=20)
    notification_worker_base_backoff_seconds: int = Field(default=30, ge=1, le=3600)
    waitlist_default_offer_ttl_minutes: int = Field(default=15, ge=1, le=240)
    oidc_google_client_id: str = Field(default="barber-platform-google-dev")
    oidc_apple_client_id: str = Field(default="com.barberplatform.app")
    payments_live_enabled: bool = Field(default=False)
    payments_live_approval_token: str | None = Field(default=None)
    payment_webhook_secret: str = Field(default="dev-only-payment-webhook-secret")
    payment_webhook_tolerance_seconds: int = Field(default=300, ge=30, le=3600)
    payment_checkout_ttl_minutes: int = Field(default=10, ge=1, le=60)
    payment_deposit_rate: Decimal = Field(
        default=Decimal("0.20"), ge=Decimal("0.01"), le=Decimal("1.00")
    )
    payment_platform_commission_rate: Decimal = Field(
        default=Decimal("0.05"), ge=Decimal("0.00"), le=Decimal("0.50")
    )
    payment_psp_fee_rate: Decimal = Field(
        default=Decimal("0.02"), ge=Decimal("0.00"), le=Decimal("0.20")
    )
    feature_ai_style_assistant_enabled: bool = Field(default=True)
    feature_ar_try_on_enabled: bool = Field(default=True)
    feature_waitlist_auto_offer_enabled: bool = Field(default=True)
    feature_synthetic_ops_checks_enabled: bool = Field(default=True)

    @model_validator(mode="after")
    def validate_non_dev_safety(self) -> "Settings":
        """Prevent non-dev environments from booting with dev secrets or debug mode."""
        if self.app_env in (AppEnv.STAGING, AppEnv.PRODUCTION):
            if self.debug:
                raise ValueError("DEBUG must be false in staging and production")
            for secret_name, secret_val in (
                ("jwt_secret_key", self.jwt_secret_key),
                ("otp_hmac_secret", self.otp_hmac_secret),
                ("media_signing_secret", self.media_signing_secret),
            ):
                if secret_val.startswith(_INSECURE_SECRET_PREFIXES) or len(secret_val) < 32:
                    raise ValueError(
                        f"{secret_name} must be a strong non-placeholder secret in {self.app_env}"
                    )
            if self.app_env == AppEnv.PRODUCTION and (
                self.data_encryption_key.startswith(_INSECURE_SECRET_PREFIXES)
                or len(self.data_encryption_key) < 32
            ):
                raise ValueError(
                    "data_encryption_key must be a strong non-placeholder secret in production"
                )
            if "*" in self.cors_allowed_origins or any(
                origin.strip() == "*" for origin in self.cors_allowed_origins
            ):
                raise ValueError(
                    f"cors_allowed_origins must not contain wildcard '*' in {self.app_env}"
                )
        if self.payments_live_enabled:
            if self.app_env != AppEnv.PRODUCTION:
                raise ValueError("payments_live_enabled can only be true in production")
            if not self.payments_live_approval_token or len(self.payments_live_approval_token) < 16:
                raise ValueError(
                    "payments_live_approval_token is required when payments_live_enabled=true"
                )
            if (
                self.payment_webhook_secret.startswith(_INSECURE_SECRET_PREFIXES)
                or len(self.payment_webhook_secret) < 32
            ):
                raise ValueError("payment_webhook_secret must be a strong secret for live payments")
        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
