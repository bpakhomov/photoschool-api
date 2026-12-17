from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.exceptions import BadRequestError, ConflictError, NotFoundError
from app.core.security import generate_link_code, hash_password, hash_token
from app.db.base import RoleName
from app.db.models.tokens import MaxLinkToken
from app.db.models.user import User
from app.repositories.token_repo import TokenRepository
from app.repositories.user_repo import MANAGER_ROLES, UserRepository
from app.schemas.manager import (
    LinkMaxRequest,
    ManagerCreateRequest,
    ManagerResponse,
    ManagerUpdateRequest,
    MaxLinkTokenResponse,
    MaxRecipientResponse,
)
from app.schemas.user import MaxUserResponse, MaxUserUpsertRequest


class ManagerService:
    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self._session = session
        self._settings = settings
        self._users = UserRepository(session)
        self._tokens = TokenRepository(session)

    async def list_managers(self) -> list[ManagerResponse]:
        managers = await self._users.list_managers()
        return [self.to_manager_response(m) for m in managers]

    async def get_manager(self, manager_id: int) -> ManagerResponse:
        manager = await self._get_manager_or_raise(manager_id)
        return self.to_manager_response(manager)

    async def create_manager(self, data: ManagerCreateRequest) -> ManagerResponse:
        existing = await self._users.get_by_login(data.login)
        if existing is not None:
            raise ConflictError(f"Login '{data.login}' is already taken")

        role = await self._users.get_role_by_name(data.role)
        if role is None:
            raise BadRequestError(f"Role '{data.role}' does not exist")

        user = User(
            role_id=role.id,
            login=data.login,
            password_hash=hash_password(data.password),
            full_name=data.full_name,
            is_active=True,
        )
        created = await self._users.create(user)
        await self._session.commit()
        return self.to_manager_response(created)

    async def update_manager(
        self,
        manager_id: int,
        data: ManagerUpdateRequest,
        *,
        actor_id: int,
    ) -> ManagerResponse:
        manager = await self._get_manager_or_raise(manager_id)

        demoting_or_deactivating_master = manager.role.name == RoleName.MASTER_MANAGER.value and (
            data.is_active is False
            or (data.role is not None and data.role != RoleName.MASTER_MANAGER.value)
        )
        if demoting_or_deactivating_master:
            if manager.id == actor_id:
                raise BadRequestError("Cannot deactivate or demote your own master_manager account")
            active_masters = await self._users.count_active_master_managers()
            if active_masters <= 1:
                raise BadRequestError("Cannot deactivate or demote the last active master_manager")

        if data.full_name is not None:
            manager.full_name = data.full_name
        if data.password is not None:
            manager.password_hash = hash_password(data.password)
        if data.is_active is not None:
            manager.is_active = data.is_active
            if not data.is_active:
                await self._tokens.revoke_all_user_refresh_tokens(manager.id)
        if data.role is not None:
            role = await self._users.get_role_by_name(data.role)
            if role is None:
                raise BadRequestError(f"Role '{data.role}' does not exist")
            manager.role_id = role.id

        await self._session.flush()
        await self._session.refresh(manager, attribute_names=["role", "updated_at"])
        await self._session.commit()
        return self.to_manager_response(manager)

    async def delete_manager(self, manager_id: int, *, actor_id: int) -> None:
        manager = await self._get_manager_or_raise(manager_id)
        if manager.id == actor_id:
            raise BadRequestError("Cannot delete your own account")
        if manager.role.name == RoleName.MASTER_MANAGER.value:
            active_masters = await self._users.count_active_master_managers()
            if active_masters <= 1:
                raise BadRequestError("Cannot delete the last active master_manager")

        await self._users.delete(manager)
        await self._session.commit()

    async def list_max_recipients(self) -> list[MaxRecipientResponse]:
        managers = await self._users.list_max_recipients()
        recipients: list[MaxRecipientResponse] = []
        for manager in managers:
            if manager.max_id is not None and manager.max_chat_id is not None:
                recipients.append(
                    MaxRecipientResponse(
                        id=manager.id,
                        full_name=manager.full_name,
                        role=manager.role.name,
                        max_id=manager.max_id,
                        max_chat_id=manager.max_chat_id,
                    )
                )
        return recipients

    async def create_max_link_token(
        self,
        *,
        target_manager_id: int,
        created_by_id: int,
    ) -> MaxLinkTokenResponse:
        manager = await self._get_manager_or_raise(target_manager_id)
        if not manager.is_active:
            raise BadRequestError("Cannot link MAX account to an inactive manager")

        await self._tokens.invalidate_unused_max_link_tokens(manager.id)
        raw_code = generate_link_code()
        expires_at = datetime.now(UTC) + timedelta(
            minutes=self._settings.max_link_token_ttl_minutes
        )
        await self._tokens.create_max_link_token(
            MaxLinkToken(
                user_id=manager.id,
                created_by_id=created_by_id,
                code_hash=hash_token(raw_code),
                expires_at=expires_at,
            )
        )
        await self._session.commit()
        return MaxLinkTokenResponse(
            code=raw_code,
            deep_link_payload=f"link_{raw_code}",
            expires_at=expires_at,
        )

    async def link_max_account(self, data: LinkMaxRequest) -> ManagerResponse:
        token = await self._tokens.get_max_link_token_for_update(hash_token(data.code))
        now = datetime.now(UTC)
        if token is None or token.used_at is not None or _ensure_utc(token.expires_at) <= now:
            raise BadRequestError("Invalid or expired MAX link code")

        manager = await self._get_manager_or_raise(token.user_id)
        if not manager.is_active:
            raise BadRequestError("Target manager account is inactive")

        existing_holder = await self._users.get_by_max_id(data.max_id)
        if existing_holder is not None and existing_holder.id != manager.id:
            if existing_holder.role.name in MANAGER_ROLES:
                raise ConflictError("This MAX account is already linked to another manager")
            # Merge pre-existing regular MAX user into the manager account without violating
            # UNIQUE(max_id) and preserving any applications linked to that user.
            await self._users.reassign_applications(
                from_user_id=existing_holder.id,
                to_user_id=manager.id,
            )
            await self._users.delete(existing_holder)

        manager.max_id = data.max_id
        manager.max_chat_id = data.max_chat_id
        token.used_at = now
        await self._session.flush()
        await self._session.refresh(manager, attribute_names=["role", "updated_at"])
        await self._session.commit()
        return self.to_manager_response(manager)

    async def unlink_max_account(self, manager_id: int) -> ManagerResponse:
        manager = await self._get_manager_or_raise(manager_id)
        manager.max_id = None
        manager.max_chat_id = None
        await self._session.flush()
        await self._session.refresh(manager, attribute_names=["role", "updated_at"])
        await self._session.commit()
        return self.to_manager_response(manager)

    async def upsert_max_user(self, data: MaxUserUpsertRequest) -> MaxUserResponse:
        existing = await self._users.get_by_max_id(data.max_id)
        if existing is not None:
            existing.max_chat_id = data.max_chat_id
            if data.full_name is not None:
                existing.full_name = data.full_name
            await self._session.flush()
            await self._session.commit()
            return self.to_max_user_response(existing)

        role = await self._users.get_role_by_name(RoleName.USER.value)
        if role is None:
            raise BadRequestError("Role 'user' does not exist")

        user = User(
            role_id=role.id,
            max_id=data.max_id,
            max_chat_id=data.max_chat_id,
            full_name=data.full_name,
            is_active=True,
        )
        created = await self._users.create(user)
        await self._session.commit()
        return self.to_max_user_response(created)

    async def get_max_user(self, max_id: int) -> MaxUserResponse:
        user = await self._users.get_by_max_id(max_id)
        if user is None:
            raise NotFoundError(f"MAX user {max_id} not found")
        return self.to_max_user_response(user)

    @staticmethod
    def to_manager_response(user: User) -> ManagerResponse:
        return ManagerResponse(
            id=user.id,
            login=user.login,
            full_name=user.full_name,
            role=user.role.name,
            max_id=user.max_id,
            max_chat_id=user.max_chat_id,
            max_linked=user.max_id is not None and user.max_chat_id is not None,
            is_active=user.is_active,
            created_at=user.created_at,
            updated_at=user.updated_at,
        )

    @staticmethod
    def to_max_user_response(user: User) -> MaxUserResponse:
        return MaxUserResponse(
            id=user.id,
            role=user.role.name,
            full_name=user.full_name,
            max_id=user.max_id,
            max_chat_id=user.max_chat_id,
            is_active=user.is_active,
            created_at=user.created_at,
            updated_at=user.updated_at,
        )

    async def _get_manager_or_raise(self, manager_id: int) -> User:
        user = await self._users.get_by_id(manager_id)
        if user is None or user.role.name not in MANAGER_ROLES:
            raise NotFoundError(f"Manager {manager_id} not found")
        return user


def _ensure_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt
