from __future__ import annotations

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.db.base import RoleName
from app.db.models.application import Application
from app.db.models.role import Role
from app.db.models.user import User

MANAGER_ROLES = (RoleName.MASTER_MANAGER.value, RoleName.MANAGER.value)


class UserRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_role_by_name(self, name: str) -> Role | None:
        stmt = select(Role).where(Role.name == name)
        return await self._session.scalar(stmt)

    async def get_by_id(self, user_id: int) -> User | None:
        stmt = select(User).options(joinedload(User.role)).where(User.id == user_id)
        return await self._session.scalar(stmt)

    async def get_by_login(self, login: str) -> User | None:
        stmt = select(User).options(joinedload(User.role)).where(User.login == login)
        return await self._session.scalar(stmt)

    async def get_by_max_id(self, max_id: int) -> User | None:
        stmt = select(User).options(joinedload(User.role)).where(User.max_id == max_id)
        return await self._session.scalar(stmt)

    async def list_managers(self) -> list[User]:
        stmt = (
            select(User)
            .join(User.role)
            .options(joinedload(User.role))
            .where(Role.name.in_(MANAGER_ROLES))
            .order_by(User.id.asc())
        )
        result = await self._session.scalars(stmt)
        return list(result.all())

    async def list_max_recipients(self) -> list[User]:
        stmt = (
            select(User)
            .join(User.role)
            .options(joinedload(User.role))
            .where(
                Role.name.in_(MANAGER_ROLES),
                User.is_active.is_(True),
                User.max_id.is_not(None),
                User.max_chat_id.is_not(None),
            )
            .order_by(User.id.asc())
        )
        result = await self._session.scalars(stmt)
        return list(result.all())

    async def count_active_master_managers(self) -> int:
        stmt = (
            select(func.count(User.id))
            .join(User.role)
            .where(
                Role.name == RoleName.MASTER_MANAGER.value,
                User.is_active.is_(True),
            )
        )
        return int(await self._session.scalar(stmt) or 0)

    async def create(self, user: User) -> User:
        self._session.add(user)
        await self._session.flush()
        await self._session.refresh(user, attribute_names=["role"])
        return user

    async def delete(self, user: User) -> None:
        await self._session.delete(user)
        await self._session.flush()

    async def reassign_applications(self, *, from_user_id: int, to_user_id: int) -> None:
        stmt = (
            update(Application)
            .where(Application.user_id == from_user_id)
            .values(user_id=to_user_id)
        )
        await self._session.execute(stmt)
