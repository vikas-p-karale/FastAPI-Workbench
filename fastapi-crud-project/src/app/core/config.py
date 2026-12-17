
"""
Centralized Application Configuration.

Responsibilities:
- Environment variable management
- Type validation
- Application settings
- Database configuration
- Redis configuration
- Security configuration
- Observability configuration
"""

from functools import lru_cache
from pathlib import Path
from typing import Literal, Self
from urllib.parse import urlparse

from pydantic import Field, SecretStr, ValidationInfo, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central application settings."""

    # --------------------------------------------------------
    # APPLICATION
    # --------------------------------------------------------

    APP_NAME: str = "enterprise-api"
    APP_VERSION: str = "1.0.0"

    APP_ENV: Literal[
        "development",
        "testing",
        "staging",
        "production",
    ] = "development"

    DEBUG: bool = False
    LOG_LEVEL: str = "INFO"

    # --------------------------------------------------------
    # DATABASE
    # --------------------------------------------------------

    DATABASE_URL: SecretStr

    # --------------------------------------------------------
    # REDIS
    # --------------------------------------------------------

    REDIS_URL: SecretStr

    # --------------------------------------------------------
    # SECURITY
    # --------------------------------------------------------

    SECRET_KEY: SecretStr

    ALGORITHM: str = "HS256"

    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(
        default=30,
        gt=0,
    )

    # --------------------------------------------------------
    # OBSERVABILITY
    # --------------------------------------------------------

    SENTRY_DSN: str = ""

    SENTRY_TRACES_SAMPLE_RATE: float = Field(
        default=0.1,
        ge=0.0,
        le=1.0,
    )

    HEALTH_CHECK_TIMEOUT: float = Field(
        default=3.0,
        gt=0,
    )

    # --------------------------------------------------------
    # VALIDATION
    # --------------------------------------------------------

    @field_validator("LOG_LEVEL")
    @classmethod
    def validate_log_level(cls, value: str) -> str:
        value = value.upper()

        allowed_levels = {
            "DEBUG",
            "INFO",
            "WARNING",
            "ERROR",
            "CRITICAL",
        }

        if value not in allowed_levels:
            raise ValueError(
                f"Invalid LOG_LEVEL: {value}"
            )

        return value

    @field_validator("DATABASE_URL", "REDIS_URL")
    @classmethod
    def validate_service_urls(
        cls,
        value: SecretStr,
        info: ValidationInfo,
    ) -> SecretStr:
        raw_value = value.get_secret_value()
        parsed = urlparse(raw_value)

        if info.field_name == "DATABASE_URL":
            if parsed.scheme != "postgresql+asyncpg" or not parsed.hostname:
                raise ValueError(
                    "DATABASE_URL must use the postgresql+asyncpg scheme"
                )

        if info.field_name == "REDIS_URL":
            if parsed.scheme not in {"redis", "rediss"} or not parsed.hostname:
                raise ValueError(
                    "REDIS_URL must use the redis or rediss scheme"
                )

        return value

    @field_validator("ALGORITHM")
    @classmethod
    def validate_algorithm(cls, value: str) -> str:
        allowed_algorithms = {"HS256", "HS384", "HS512"}

        if value not in allowed_algorithms:
            raise ValueError(
                f"ALGORITHM must be one of {sorted(allowed_algorithms)}"
            )

        return value

    @field_validator("SENTRY_DSN")
    @classmethod
    def validate_sentry_dsn(cls, value: str) -> str:
        if not value:
            return value

        parsed = urlparse(value)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise ValueError("SENTRY_DSN must be empty or a valid HTTP(S) URL")

        return value

    @model_validator(mode="after")
    def validate_environment(self) -> Self:
        secret_key = self.SECRET_KEY.get_secret_value()

        if (
            not secret_key
            or secret_key.upper().startswith("CHANGE_ME")
            or secret_key == "YOUR_NEW_SECRET_KEY"
        ):
            raise ValueError("SECRET_KEY must be replaced with a real secret")

        if len(secret_key) < 32:
            raise ValueError("SECRET_KEY must contain at least 32 characters")

        if self.APP_ENV == "production" and self.DEBUG:
            raise ValueError("DEBUG must be false when APP_ENV is production")

        return self

    # --------------------------------------------------------
    # PYDANTIC SETTINGS CONFIGURATION
    # --------------------------------------------------------

    model_config = SettingsConfigDict(
        env_file=(".env", ".env.test"),
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
        validate_default=True,
    )


# ============================================================
# SINGLETON SETTINGS INSTANCE
# ============================================================

@lru_cache(maxsize=1)
def get_settings(env_file: str | Path | None = None) -> Settings:
    """Return cached application settings."""

    if env_file is not None:
        return Settings(_env_file=env_file)  # type: ignore[call-arg]

    return Settings()  # type: ignore[call-arg]


settings = get_settings()
