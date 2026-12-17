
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
from typing import Literal

from pydantic import Field, SecretStr, field_validator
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

    # --------------------------------------------------------
    # PYDANTIC SETTINGS CONFIGURATION
    # --------------------------------------------------------

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
        validate_default=True,
    )


# ============================================================
# SINGLETON SETTINGS INSTANCE
# ============================================================

@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings."""

    return Settings()


settings = get_settings()
