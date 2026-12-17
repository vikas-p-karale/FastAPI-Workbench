import pytest
from pydantic import SecretStr, ValidationError

from app.core.config import Settings

VALID_DATABASE_URL = "postgresql+asyncpg://postgres:secret@localhost:5432/test_db"
VALID_REDIS_URL = "redis://localhost:6379/0"
VALID_SECRET = "x" * 32


def test_database_url_requires_asyncpg_driver() -> None:
    with pytest.raises(ValidationError):
        Settings(
            DATABASE_URL=SecretStr("postgresql://postgres:secret@localhost/test_db"),
            REDIS_URL=SecretStr(VALID_REDIS_URL),
            SECRET_KEY=SecretStr(VALID_SECRET),
        )


def test_redis_url_requires_supported_scheme() -> None:
    with pytest.raises(ValidationError):
        Settings(
            DATABASE_URL=SecretStr(VALID_DATABASE_URL),
            REDIS_URL=SecretStr("http://localhost:6379"),
            SECRET_KEY=SecretStr(VALID_SECRET),
        )


def test_secret_key_requires_minimum_length() -> None:
    with pytest.raises(ValidationError):
        Settings(
            DATABASE_URL=SecretStr(VALID_DATABASE_URL),
            REDIS_URL=SecretStr(VALID_REDIS_URL),
            SECRET_KEY=SecretStr("too-short"),
        )


def test_production_rejects_debug_mode() -> None:
    with pytest.raises(ValidationError):
        Settings(
            APP_ENV="production",
            DEBUG=True,
            DATABASE_URL=SecretStr(VALID_DATABASE_URL),
            REDIS_URL=SecretStr(VALID_REDIS_URL),
            SECRET_KEY=SecretStr(VALID_SECRET),
        )


def test_valid_settings_load() -> None:
    settings = Settings(
        APP_ENV="testing",
        DATABASE_URL=SecretStr(VALID_DATABASE_URL),
        REDIS_URL=SecretStr(VALID_REDIS_URL),
        SECRET_KEY=SecretStr(VALID_SECRET),
    )

    assert settings.APP_NAME == "enterprise-api"
    assert settings.APP_ENV == "testing"
