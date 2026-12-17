from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ResourceConflictError
from app.core.security import hash_password
from app.models.user import User
from app.repositories.user import UserRepository
from app.services.base import BaseService


class UserService(BaseService[User]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(UserRepository(session))
        self.session = session

    async def create_user(self, data: dict[str, object]) -> User:
        user_data = data.copy()
        password = user_data.pop("password")
        if not isinstance(password, str):
            raise TypeError("password must be a string")
        user_data["hashed_password"] = hash_password(password)
        try:
            return await self.create(user_data)
        except IntegrityError as error:
            await self.session.rollback()
            raise ResourceConflictError("Email address is already in use") from error

    async def update_user(
        self,
        user_id: int,
        data: dict[str, object],
    ) -> User:
        user_data = data.copy()
        password = user_data.pop("password", None)
        if password is not None:
            if not isinstance(password, str):
                raise TypeError("password must be a string")
            user_data["hashed_password"] = hash_password(password)
        try:
            return await self.update(user_id, user_data)
        except IntegrityError as error:
            await self.session.rollback()
            raise ResourceConflictError("Email address is already in use") from error
