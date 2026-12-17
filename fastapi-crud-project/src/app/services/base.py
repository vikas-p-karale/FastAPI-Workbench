from collections.abc import Sequence

from app.core.base import Base
from app.core.exceptions import ResourceNotFoundError
from app.repositories.base import BaseRepository


class BaseService[ModelT: Base]:
    def __init__(self, repository: BaseRepository[ModelT]) -> None:
        self.repository = repository

    async def create(self, data: dict[str, object]) -> ModelT:
        return await self.repository.create(data)

    async def get(self, entity_id: int) -> ModelT:
        instance = await self.repository.get_by_id(entity_id)
        if instance is None:
            raise ResourceNotFoundError
        return instance

    async def get_many(
        self,
        *,
        offset: int = 0,
        limit: int = 100,
    ) -> Sequence[ModelT]:
        return await self.repository.get_many(offset=offset, limit=limit)

    async def update(
        self,
        entity_id: int,
        data: dict[str, object],
    ) -> ModelT:
        instance = await self.repository.update(entity_id, data)
        if instance is None:
            raise ResourceNotFoundError
        return instance

    async def delete(self, entity_id: int) -> None:
        instance = await self.repository.delete(entity_id)
        if instance is None:
            raise ResourceNotFoundError