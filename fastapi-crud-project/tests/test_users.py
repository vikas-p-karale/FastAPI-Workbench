from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
from pydantic import ValidationError

from app.core.security import hash_password, verify_password
from app.repositories.user import UserRepository
from app.schemas.user import UserRead, UserUpdate
from app.services.user import UserService


def test_password_hash_is_salted_and_verifiable() -> None:
    first_hash = hash_password("strong-password")
    second_hash = hash_password("strong-password")

    assert first_hash != second_hash
    assert verify_password("strong-password", first_hash)
    assert not verify_password("wrong-password", first_hash)
    assert not verify_password("strong-password", "invalid-hash")


def test_user_update_requires_valid_non_null_fields() -> None:
    with pytest.raises(ValidationError):
        UserUpdate()
    with pytest.raises(ValidationError):
        UserUpdate(city=None)
    with pytest.raises(ValidationError):
        UserUpdate(email="not-an-email")

    assert UserUpdate(city="Toronto").city == "Toronto"


def test_user_response_does_not_expose_password_hash() -> None:
    timestamp = datetime.now(UTC)
    user = SimpleNamespace(
        id=1,
        first_name="Ada",
        last_name="Lovelace",
        address="1 Main Street",
        city="London",
        contact_no="555-0100",
        email="ada@example.com",
        hashed_password=hash_password("strong-password"),
        is_active=True,
        created_at=timestamp,
        updated_at=timestamp,
    )

    response = UserRead.model_validate(user).model_dump()

    assert "hashed_password" not in response
    assert "password" not in response


@pytest.mark.asyncio
async def test_create_user_persists_only_a_password_hash() -> None:
    service = UserService(AsyncMock())
    with patch.object(
        UserRepository,
        "create",
        new_callable=AsyncMock,
    ) as create:
        await service.create_user(
            {
                "first_name": "Ada",
                "last_name": "Lovelace",
                "address": "1 Main Street",
                "city": "London",
                "contact_no": "555-0100",
                "email": "ada@example.com",
                "password": "strong-password",
                "is_active": True,
            }
        )

    assert create.await_args is not None
    saved_data = create.await_args.args[0]
    assert "password" not in saved_data
    assert verify_password("strong-password", saved_data["hashed_password"])


@pytest.mark.asyncio
async def test_update_user_hashes_a_replaced_password() -> None:
    service = UserService(AsyncMock())
    with patch.object(
        UserRepository,
        "update",
        new_callable=AsyncMock,
    ) as update:
        await service.update_user(1, {"password": "replacement-password"})

    assert update.await_args is not None
    saved_data = update.await_args.args[1]
    assert "password" not in saved_data
    assert verify_password(
        "replacement-password",
        saved_data["hashed_password"],
    )
