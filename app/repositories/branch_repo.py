from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.application import Application
from app.db.models.branch import Branch


class BranchRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_all(self, *, active_only: bool = False) -> list[Branch]:
        stmt = select(Branch).order_by(Branch.id.asc())
        if active_only:
            stmt = stmt.where(Branch.is_active.is_(True))
        result = await self._session.scalars(stmt)
        return list(result.all())

    async def get_by_id(self, branch_id: int) -> Branch | None:
        return await self._session.get(Branch, branch_id)

    async def get_by_name(self, name: str) -> Branch | None:
        stmt = select(Branch).where(func.lower(Branch.name) == name.lower())
        return await self._session.scalar(stmt)

    async def get_by_code(self, code: str) -> Branch | None:
        stmt = select(Branch).where(func.lower(Branch.code) == code.lower())
        return await self._session.scalar(stmt)

    async def count_applications(self, branch_id: int) -> int:
        stmt = select(func.count(Application.id)).where(Application.branch_id == branch_id)
        return int(await self._session.scalar(stmt) or 0)

    async def create(self, branch: Branch) -> Branch:
        self._session.add(branch)
        await self._session.flush()
        await self._session.refresh(branch)
        return branch

    async def delete(self, branch: Branch) -> None:
        await self._session.delete(branch)
        await self._session.flush()
