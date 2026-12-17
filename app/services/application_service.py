from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestError, NotFoundError
from app.db.base import AccessSource, ApplicationStatus, RoleName
from app.db.models.application import Application
from app.db.models.user import User
from app.repositories.application_repo import ApplicationRepository
from app.repositories.branch_repo import BranchRepository
from app.repositories.user_repo import UserRepository
from app.schemas.application import (
    ApplicationCreateRequest,
    ApplicationFilterQuery,
    ApplicationListResponse,
    ApplicationResponse,
    ApplicationUpdateRequest,
)


class ApplicationService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._applications = ApplicationRepository(session)
        self._branches = BranchRepository(session)
        self._users = UserRepository(session)

    async def list_applications(
        self,
        filters: ApplicationFilterQuery,
    ) -> ApplicationListResponse:
        items, total = await self._applications.list_filtered(
            branch=filters.branch,
            age_group=filters.age_group,
            trial_date=filters.trial_date,
            status=filters.status,
            max_id=filters.max_id,
            limit=filters.limit,
            offset=filters.offset,
        )
        return ApplicationListResponse(
            items=[self.to_response(item) for item in items],
            total=total,
            limit=filters.limit,
            offset=filters.offset,
        )

    async def get_application(self, application_id: int) -> ApplicationResponse:
        application = await self._get_or_raise(application_id)
        return self.to_response(application)

    async def create_application(
        self,
        data: ApplicationCreateRequest,
        *,
        actor_id: int | None,
        source: AccessSource,
    ) -> ApplicationResponse:
        branch = await self._branches.get_by_id(data.branch_id)
        if branch is None:
            raise NotFoundError(f"Branch {data.branch_id} not found")

        resolved_user_id = await self._resolve_applicant_user_id(data)
        now = datetime.now(UTC)

        application = Application(
            branch_id=branch.id,
            user_id=resolved_user_id,
            status=data.status,
            age_group=data.age_group.strip(),
            child_name=data.child_name.strip(),
            child_age=data.child_age,
            parent_name=data.parent_name.strip(),
            parent_phone=data.parent_phone.strip(),
            trial_date=data.trial_date,
            comment=data.comment.strip(),
            created_by_id=actor_id,
            created_via=source,
            status_changed_by_id=actor_id,
            status_changed_at=now,
            status_changed_via=source,
        )
        created = await self._applications.create(application)
        await self._session.commit()
        return self.to_response(created)

    async def update_application(
        self,
        application_id: int,
        data: ApplicationUpdateRequest,
        *,
        actor_id: int | None,
        source: AccessSource,
    ) -> ApplicationResponse:
        application = await self._get_or_raise(application_id)
        branch = await self._branches.get_by_id(data.branch_id)
        if branch is None:
            raise NotFoundError(f"Branch {data.branch_id} not found")

        status_changed = application.status != data.status
        application.branch_id = branch.id
        application.age_group = data.age_group.strip()
        application.child_name = data.child_name.strip()
        application.child_age = data.child_age
        application.parent_name = data.parent_name.strip()
        application.parent_phone = data.parent_phone.strip()
        application.trial_date = data.trial_date
        application.comment = data.comment.strip()
        application.status = data.status
        application.updated_by_id = actor_id
        application.updated_via = source

        if status_changed:
            application.status_changed_by_id = actor_id
            application.status_changed_at = datetime.now(UTC)
            application.status_changed_via = source

        await self._session.flush()
        await self._session.refresh(
            application,
            attribute_names=["branch", "created_by", "updated_at"],
        )
        await self._session.commit()
        return self.to_response(application)

    async def update_status(
        self,
        application_id: int,
        *,
        status: ApplicationStatus,
        actor_id: int | None,
        source: AccessSource,
    ) -> ApplicationResponse:
        application = await self._get_or_raise(application_id)
        application.status = status
        application.updated_by_id = actor_id
        application.updated_via = source
        application.status_changed_by_id = actor_id
        application.status_changed_at = datetime.now(UTC)
        application.status_changed_via = source

        await self._session.flush()
        await self._session.refresh(
            application,
            attribute_names=["branch", "created_by", "updated_at"],
        )
        await self._session.commit()
        return self.to_response(application)

    async def delete_application(self, application_id: int) -> None:
        application = await self._get_or_raise(application_id)
        await self._applications.delete(application)
        await self._session.commit()

    @staticmethod
    def to_response(application: Application) -> ApplicationResponse:
        return ApplicationResponse(
            id=application.id,
            branch_id=application.branch_id,
            branch_name=application.branch.name,
            user_id=application.user_id,
            status=application.status,
            age_group=application.age_group,
            child_name=application.child_name,
            child_age=application.child_age,
            parent_name=application.parent_name,
            parent_phone=application.parent_phone,
            trial_date=application.trial_date,
            comment=application.comment,
            created_by_id=application.created_by_id,
            updated_by_id=application.updated_by_id,
            created_via=application.created_via,
            updated_via=application.updated_via,
            status_changed_by_id=application.status_changed_by_id,
            status_changed_at=application.status_changed_at,
            status_changed_via=application.status_changed_via,
            created_at=application.created_at,
            updated_at=application.updated_at,
        )

    async def _get_or_raise(self, application_id: int) -> Application:
        application = await self._applications.get_by_id(application_id)
        if application is None:
            raise NotFoundError(f"Application {application_id} not found")
        return application

    async def _resolve_applicant_user_id(self, data: ApplicationCreateRequest) -> int | None:
        if data.user_id is not None:
            user = await self._users.get_by_id(data.user_id)
            if user is None:
                raise NotFoundError(f"User {data.user_id} not found")
            return user.id

        if data.applicant_max_id is None:
            return None

        existing = await self._users.get_by_max_id(data.applicant_max_id)
        if existing is not None:
            if data.applicant_max_chat_id is not None:
                existing.max_chat_id = data.applicant_max_chat_id
            if data.applicant_full_name is not None:
                existing.full_name = data.applicant_full_name
            return existing.id

        role = await self._users.get_role_by_name(RoleName.USER.value)
        if role is None:
            raise BadRequestError("Role 'user' does not exist")

        new_user = User(
            role_id=role.id,
            max_id=data.applicant_max_id,
            max_chat_id=data.applicant_max_chat_id,
            full_name=data.applicant_full_name or data.parent_name.strip(),
            is_active=True,
        )
        created_user = await self._users.create(new_user)
        return created_user.id
