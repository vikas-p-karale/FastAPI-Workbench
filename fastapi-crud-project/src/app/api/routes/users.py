from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.exceptions import ResourceConflictError, ResourceNotFoundError
from app.schemas.user import UserCreate, UserRead, UserUpdate
from app.services.user import UserService
from app.shared.helpers.response_helpers import success_response

router = APIRouter(prefix="/users", tags=["users"])
DatabaseSession = Annotated[AsyncSession, Depends(get_db)]


@router.post(
    "",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_user(payload: UserCreate, session: DatabaseSession) -> UserRead:
    service = UserService(session)
    try:
        user = await service.create_user(
            {
                **payload.model_dump(exclude={"password"}),
                "password": payload.password.get_secret_value(),
            }
        )
    except ResourceConflictError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error),
        ) from error
    return UserRead.model_validate(user)


@router.get("", response_model=list[UserRead])
async def list_users(
    session: DatabaseSession,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 100,
) -> list[UserRead]:
    users = await UserService(session).get_many(offset=offset, limit=limit)
    return [UserRead.model_validate(user) for user in users]


@router.get("/{user_id}", response_model=UserRead)
async def get_user(user_id: int, session: DatabaseSession) -> UserRead:
    try:
        user = await UserService(session).get(user_id)
    except ResourceNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        ) from error
    return UserRead.model_validate(user)


@router.put("/{user_id}", response_model=UserRead)
@router.patch("/{user_id}", response_model=UserRead)
async def update_user(
    user_id: int,
    payload: UserUpdate,
    session: DatabaseSession,
) -> UserRead:
    data = payload.model_dump(exclude_unset=True, exclude={"password"})
    if payload.password is not None:
        data["password"] = payload.password.get_secret_value()

    try:
        user = await UserService(session).update_user(user_id, data)
    except ResourceNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        ) from error
    except ResourceConflictError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error),
        ) from error
    return UserRead.model_validate(user)


@router.delete(
    "/{user_id}",
)
async def delete_user(
    user_id: int,
    session: DatabaseSession,
) -> dict[str, object]:
    try:
        await UserService(session).delete(user_id)
    except ResourceNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        ) from error
    return success_response(message="User deleted successfully")
