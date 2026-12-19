from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.age_group import AgeGroup
from app.db.models.application import Application


class AgeGroupRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_all(self, *, active_only: bool = False) -> list[AgeGroup]:
        stmt = select(AgeGroup).order_by(AgeGroup.id.asc())
        if active_only:
            stmt = stmt.where(AgeGroup.is_active.is_(True))
        result = await self._session.scalars(stmt)
        return list(result.all())

    async def get_by_id(self, age_group_id: int) -> AgeGroup | None:
        return await self._session.get(AgeGroup, age_group_id)

    async def get_by_code(self, code: str) -> AgeGroup | None:
        stmt = select(AgeGroup).where(func.lower(AgeGroup.code) == code.lower())
        return await self._session.scalar(stmt)

    async def get_by_name(self, name: str) -> AgeGroup | None:
        stmt = select(AgeGroup).where(func.lower(AgeGroup.name) == name.lower())
        return await self._session.scalar(stmt)

    async def count_applications(self, age_group_id: int) -> int:
        stmt = select(func.count(Application.id)).where(Application.age_group_id == age_group_id)
        return int(await self._session.scalar(stmt) or 0)

    async def create(self, age_group: AgeGroup) -> AgeGroup:
        self._session.add(age_group)
        await self._session.flush()
        await self._session.refresh(age_group)
        return age_group

    async def delete(self, age_group: AgeGroup) -> None:
        await self._session.delete(age_group)
        await self._session.flush()
