from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError
from app.db.base import AccessSource
from app.db.models.age_group import AgeGroup
from app.repositories.age_group_repo import AgeGroupRepository
from app.schemas.age_group import AgeGroupCreateRequest, AgeGroupResponse, AgeGroupUpdateRequest


class AgeGroupService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._age_groups = AgeGroupRepository(session)

    async def list_age_groups(self, *, active_only: bool = False) -> list[AgeGroupResponse]:
        items = await self._age_groups.list_all(active_only=active_only)
        return [AgeGroupResponse.model_validate(item) for item in items]

    async def get_age_group(self, age_group_id: int) -> AgeGroupResponse:
        item = await self._get_or_raise(age_group_id)
        return AgeGroupResponse.model_validate(item)

    async def create_age_group(
        self,
        data: AgeGroupCreateRequest,
        *,
        actor_id: int | None,
        source: AccessSource,
    ) -> AgeGroupResponse:
        code = data.code.strip()
        name = data.name.strip()
        if await self._age_groups.get_by_code(code) is not None:
            raise ConflictError(f"Age group code '{code}' already exists")
        if await self._age_groups.get_by_name(name) is not None:
            raise ConflictError(f"Age group '{name}' already exists")

        age_group = AgeGroup(
            code=code,
            name=name,
            min_age=data.min_age,
            max_age=data.max_age,
            description=data.description,
            is_active=data.is_active,
            created_by_id=actor_id,
            created_via=source,
        )
        created = await self._age_groups.create(age_group)
        await self._session.commit()
        return AgeGroupResponse.model_validate(created)

    async def update_age_group(
        self,
        age_group_id: int,
        data: AgeGroupUpdateRequest,
        *,
        actor_id: int | None,
        source: AccessSource,
    ) -> AgeGroupResponse:
        age_group = await self._get_or_raise(age_group_id)
        code = data.code.strip()
        name = data.name.strip()
        existing_code = await self._age_groups.get_by_code(code)
        if existing_code is not None and existing_code.id != age_group.id:
            raise ConflictError(f"Age group code '{code}' already exists")
        existing_name = await self._age_groups.get_by_name(name)
        if existing_name is not None and existing_name.id != age_group.id:
            raise ConflictError(f"Age group '{name}' already exists")

        age_group.code = code
        age_group.name = name
        age_group.min_age = data.min_age
        age_group.max_age = data.max_age
        age_group.description = data.description
        age_group.is_active = data.is_active
        age_group.updated_by_id = actor_id
        age_group.updated_via = source

        await self._session.flush()
        await self._session.refresh(age_group)
        await self._session.commit()
        return AgeGroupResponse.model_validate(age_group)

    async def delete_age_group(self, age_group_id: int) -> None:
        age_group = await self._get_or_raise(age_group_id)
        linked_count = await self._age_groups.count_applications(age_group.id)
        if linked_count > 0:
            raise ConflictError(
                f"Cannot delete age group '{age_group.name}': "
                f"{linked_count} applications reference it"
            )
        await self._age_groups.delete(age_group)
        await self._session.commit()

    async def _get_or_raise(self, age_group_id: int) -> AgeGroup:
        age_group = await self._age_groups.get_by_id(age_group_id)
        if age_group is None:
            raise NotFoundError(f"Age group {age_group_id} not found")
        return age_group
