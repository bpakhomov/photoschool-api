from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError
from app.db.base import AccessSource
from app.db.models.branch import Branch
from app.repositories.branch_repo import BranchRepository
from app.schemas.branch import BranchCreateRequest, BranchResponse, BranchUpdateRequest


class BranchService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._branches = BranchRepository(session)

    async def list_branches(self, *, active_only: bool = False) -> list[BranchResponse]:
        branches = await self._branches.list_all(active_only=active_only)
        return [BranchResponse.model_validate(item) for item in branches]

    async def get_branch(self, branch_id: int) -> BranchResponse:
        branch = await self._get_or_raise(branch_id)
        return BranchResponse.model_validate(branch)

    async def create_branch(
        self,
        data: BranchCreateRequest,
        *,
        actor_id: int | None,
        source: AccessSource,
    ) -> BranchResponse:
        code = data.code.strip()
        name = data.name.strip()
        if await self._branches.get_by_code(code) is not None:
            raise ConflictError(f"Branch code '{code}' already exists")
        if await self._branches.get_by_name(name) is not None:
            raise ConflictError(f"Branch '{name}' already exists")

        branch = Branch(
            code=code,
            name=name,
            sheet_name=data.sheet_name.strip(),
            address=data.address,
            phone=data.phone,
            description=data.description,
            is_active=data.is_active,
            created_by_id=actor_id,
            created_via=source,
        )
        created = await self._branches.create(branch)
        await self._session.commit()
        return BranchResponse.model_validate(created)

    async def update_branch(
        self,
        branch_id: int,
        data: BranchUpdateRequest,
        *,
        actor_id: int | None,
        source: AccessSource,
    ) -> BranchResponse:
        branch = await self._get_or_raise(branch_id)
        code = data.code.strip()
        name = data.name.strip()
        existing_code = await self._branches.get_by_code(code)
        if existing_code is not None and existing_code.id != branch.id:
            raise ConflictError(f"Branch code '{code}' already exists")
        existing = await self._branches.get_by_name(name)
        if existing is not None and existing.id != branch.id:
            raise ConflictError(f"Branch '{name}' already exists")

        branch.code = code
        branch.name = name
        branch.sheet_name = data.sheet_name.strip()
        branch.address = data.address
        branch.phone = data.phone
        branch.description = data.description
        branch.is_active = data.is_active
        branch.updated_by_id = actor_id
        branch.updated_via = source

        await self._session.flush()
        await self._session.refresh(branch)
        await self._session.commit()
        return BranchResponse.model_validate(branch)

    async def delete_branch(self, branch_id: int) -> None:
        branch = await self._get_or_raise(branch_id)
        linked_count = await self._branches.count_applications(branch.id)
        if linked_count > 0:
            raise ConflictError(
                f"Cannot delete branch '{branch.name}': {linked_count} applications reference it"
            )
        await self._branches.delete(branch)
        await self._session.commit()

    async def _get_or_raise(self, branch_id: int) -> Branch:
        branch = await self._branches.get_by_id(branch_id)
        if branch is None:
            raise NotFoundError(f"Branch {branch_id} not found")
        return branch
