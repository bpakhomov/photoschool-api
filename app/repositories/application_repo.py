from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta

from sqlalchemy import Select, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.db.base import ApplicationStatus
from app.db.models.age_group import AgeGroup
from app.db.models.application import Application
from app.db.models.branch import Branch
from app.db.models.user import User


class ApplicationRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_filtered(
        self,
        *,
        branch: str | None = None,
        age_group: str | None = None,
        trial_date: date | None = None,
        status: ApplicationStatus | None = None,
        max_id: int | None = None,
        created_from: date | None = None,
        created_to: date | None = None,
        limit: int | None = None,
        offset: int = 0,
    ) -> tuple[list[Application], int]:
        base_stmt = select(Application).options(
            joinedload(Application.branch),
            joinedload(Application.age_group_ref),
            joinedload(Application.created_by),
        )
        base_stmt = self._apply_filters(
            base_stmt,
            branch=branch,
            age_group=age_group,
            trial_date=trial_date,
            status=status,
            max_id=max_id,
            created_from=created_from,
            created_to=created_to,
        )

        count_stmt = select(func.count()).select_from(base_stmt.order_by(None).subquery())
        total = int(await self._session.scalar(count_stmt) or 0)

        data_stmt = base_stmt.order_by(Application.created_at.desc(), Application.id.desc())
        if offset > 0:
            data_stmt = data_stmt.offset(offset)
        if limit is not None:
            data_stmt = data_stmt.limit(limit)

        result = await self._session.scalars(data_stmt)
        return list(result.unique().all()), total

    async def get_by_id(self, application_id: int) -> Application | None:
        stmt = (
            select(Application)
            .options(
                joinedload(Application.branch),
                joinedload(Application.age_group_ref),
                joinedload(Application.created_by),
            )
            .where(Application.id == application_id)
        )
        return await self._session.scalar(stmt)

    async def get_by_id_for_update(self, application_id: int) -> Application | None:
        stmt = (
            select(Application)
            .options(
                joinedload(Application.branch),
                joinedload(Application.age_group_ref),
                joinedload(Application.created_by),
            )
            .where(Application.id == application_id)
            .with_for_update(of=Application)
        )
        return await self._session.scalar(stmt)

    async def create(self, application: Application) -> Application:
        self._session.add(application)
        await self._session.flush()
        await self._session.refresh(
            application,
            attribute_names=["branch", "age_group_ref", "created_by"],
        )
        return application

    async def delete(self, application: Application) -> None:
        await self._session.delete(application)
        await self._session.flush()

    def _apply_filters(
        self,
        stmt: Select[Application],
        *,
        branch: str | None,
        age_group: str | None,
        trial_date: date | None,
        status: ApplicationStatus | None,
        max_id: int | None,
        created_from: date | None,
        created_to: date | None,
    ) -> Select[Application]:
        if branch is not None:
            if branch.isdigit():
                stmt = stmt.where(Application.branch_id == int(branch))
            else:
                stmt = stmt.join(Application.branch).where(
                    or_(
                        Branch.name == branch,
                        func.lower(Branch.name) == branch.lower(),
                        func.lower(Branch.code) == branch.lower(),
                    )
                )
        if age_group is not None:
            if age_group.isdigit():
                stmt = stmt.where(Application.age_group_id == int(age_group))
            else:
                stmt = stmt.join(Application.age_group_ref).where(
                    or_(
                        func.lower(AgeGroup.code) == age_group.lower(),
                        func.lower(AgeGroup.name) == age_group.lower(),
                    )
                )
        if trial_date is not None:
            stmt = stmt.where(Application.trial_date == trial_date)
        if status is not None:
            stmt = stmt.where(Application.status == status)
        if max_id is not None:
            stmt = stmt.join(Application.applicant_user).where(User.max_id == max_id)
        if created_from is not None:
            start_dt = datetime.combine(created_from, time.min, tzinfo=UTC)
            stmt = stmt.where(Application.created_at >= start_dt)
        if created_to is not None:
            end_dt = datetime.combine(created_to + timedelta(days=1), time.min, tzinfo=UTC)
            stmt = stmt.where(Application.created_at < end_dt)
        return stmt
