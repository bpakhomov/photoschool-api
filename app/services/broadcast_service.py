from __future__ import annotations

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.age_group import AgeGroup
from app.db.models.application import Application
from app.db.models.role import Role
from app.db.models.user import User
from app.schemas.broadcast import MaxBroadcastRequest, MaxBroadcastStubResponse


class BroadcastService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def plan_max_broadcast(self, data: MaxBroadcastRequest) -> MaxBroadcastStubResponse:
        recipient_count = await self._count_recipients(data)
        preview = data.message[:120] + ("..." if len(data.message) > 120 else "")
        return MaxBroadcastStubResponse(
            recipient_count=recipient_count,
            message_preview=preview,
            format=data.format,
            filters={
                "target_roles": [role.value for role in data.target_roles],
                "branch_id": data.branch_id,
                "age_group": data.age_group,
                "status": data.status.value if data.status else None,
                "explicit_chat_ids_count": (
                    len(data.max_chat_ids) if data.max_chat_ids is not None else None
                ),
            },
        )

    async def _count_recipients(self, data: MaxBroadcastRequest) -> int:
        if data.max_chat_ids is not None:
            return len(set(data.max_chat_ids))

        role_names = [role.value for role in data.target_roles]
        stmt = (
            select(func.count(func.distinct(User.max_chat_id)))
            .join(User.role)
            .where(
                User.is_active.is_(True),
                User.max_chat_id.is_not(None),
                Role.name.in_(role_names),
            )
        )

        if data.branch_id is not None or data.age_group is not None or data.status is not None:
            stmt = stmt.join(Application, Application.user_id == User.id)
            if data.branch_id is not None:
                stmt = stmt.where(Application.branch_id == data.branch_id)
            if data.age_group is not None:
                if data.age_group.isdigit():
                    stmt = stmt.where(Application.age_group_id == int(data.age_group))
                else:
                    stmt = stmt.join(Application.age_group_ref).where(
                        or_(
                            func.lower(AgeGroup.code) == data.age_group.lower(),
                            func.lower(AgeGroup.name) == data.age_group.lower(),
                        )
                    )
            if data.status is not None:
                stmt = stmt.where(Application.status == data.status)

        return int(await self._session.scalar(stmt) or 0)
