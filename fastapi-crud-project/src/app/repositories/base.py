from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.base import Base


class BaseRepository[ModelT: Base]:
    def __init__(self, session: AsyncSession, model: type[ModelT]) -> None:
        self.session = session
        self.model = model

    async def create(self, data: dict[str, object]) -> ModelT:
        instance = self.model(**data)
        self.session.add(instance)
        await self.session.commit()
        await self.session.refresh(instance)
        return instance

    async def get_by_id(self, entity_id: int) -> ModelT | None:
        statement = select(self.model).filter_by(id=entity_id)
        result = await self.session.execute(statement)
        return result.scalar_one_or_none()

    async def get_many(
        self,
        *,
        offset: int = 0,
        limit: int = 100,
    ) -> Sequence[ModelT]:
        statement = (
            select(self.model)
            .offset(offset)
            .limit(limit)
        )
        result = await self.session.execute(statement)
        return result.scalars().all()

    async def update(
        self,
        entity_id: int,
        data: dict[str, object],
    ) -> ModelT | None:
        instance = await self.get_by_id(entity_id)
        if instance is None:
            return None

        for field, value in data.items():
            setattr(instance, field, value)

        await self.session.commit()
        await self.session.refresh(instance)
        return instance

    async def delete(self, entity_id: int) -> ModelT | None:
        instance = await self.get_by_id(entity_id)
        if instance is None:
            return None

        await self.session.delete(instance)
        await self.session.commit()
        return instance