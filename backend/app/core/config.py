"""Environment configuration and validation for Barber Platform backend."""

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

    @model_validator(mode="after")
    def validate_non_dev_safety(self) -> "Settings":
        """Prevent non-dev environments from booting with dev secrets or debug mode."""
        if self.app_env in (AppEnv.STAGING, AppEnv.PRODUCTION):
            if self.debug:
                raise ValueError("DEBUG must be false in staging and production")
            for secret_name, secret_val in (
                ("jwt_secret_key", self.jwt_secret_key),
                ("otp_hmac_secret", self.otp_hmac_secret),
            ):
                if secret_val.startswith(_INSECURE_SECRET_PREFIXES) or len(secret_val) < 32:
                    raise ValueError(
                        f"{secret_name} must be a strong non-placeholder secret in {self.app_env}"
                    )
        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
