from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.exceptions import UnauthorizedError
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_jwt_token,
    hash_token,
    verify_password,
)
from app.db.models.tokens import RefreshToken
from app.db.models.user import User
from app.repositories.token_repo import TokenRepository
from app.repositories.user_repo import MANAGER_ROLES, UserRepository
from app.schemas.auth import AuthUserResponse, TokenPairResponse


class AuthService:
    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self._session = session
        self._settings = settings
        self._users = UserRepository(session)
        self._tokens = TokenRepository(session)

    async def login(self, *, login: str, password: str) -> TokenPairResponse:
        user = await self._users.get_by_login(login)
        if (
            user is None
            or not user.is_active
            or user.password_hash is None
            or user.role.name not in MANAGER_ROLES
            or not verify_password(password, user.password_hash)
        ):
            raise UnauthorizedError("Invalid login or password")

        pair = await self._issue_token_pair(user)
        await self._session.commit()
        return pair

    async def refresh(self, *, raw_refresh_token: str) -> TokenPairResponse:
        payload = decode_jwt_token(
            raw_refresh_token,
            secret_key=self._settings.jwt_secret_key,
            expected_type="refresh",
        )
        if payload is None:
            raise UnauthorizedError("Invalid refresh token")

        stored = await self._tokens.get_refresh_token_by_hash(hash_token(raw_refresh_token))
        now = datetime.now(UTC)
        if stored is None or stored.revoked_at is not None or _ensure_utc(stored.expires_at) <= now:
            raise UnauthorizedError("Refresh token is expired or revoked")

        user = await self._users.get_by_id(stored.user_id)
        if user is None or not user.is_active or user.role.name not in MANAGER_ROLES:
            raise UnauthorizedError("User account is inactive")

        await self._tokens.revoke_refresh_token(stored)
        pair = await self._issue_token_pair(user)
        await self._session.commit()
        return pair

    async def logout(self, *, raw_refresh_token: str) -> None:
        stored = await self._tokens.get_refresh_token_by_hash(hash_token(raw_refresh_token))
        if stored is not None and stored.revoked_at is None:
            await self._tokens.revoke_refresh_token(stored)
            await self._session.commit()

    @staticmethod
    def to_auth_user(user: User) -> AuthUserResponse:
        return AuthUserResponse(
            id=user.id,
            login=user.login,
            full_name=user.full_name,
            role=user.role.name,
            max_id=user.max_id,
            max_chat_id=user.max_chat_id,
            max_linked=user.max_id is not None and user.max_chat_id is not None,
            is_active=user.is_active,
            created_at=user.created_at,
        )

    async def _issue_token_pair(self, user: User) -> TokenPairResponse:
        access_token, _ = create_access_token(
            user_id=user.id,
            role=user.role.name,
            secret_key=self._settings.jwt_secret_key,
            ttl_minutes=self._settings.jwt_access_ttl_minutes,
        )
        refresh_token, refresh_expires = create_refresh_token(
            user_id=user.id,
            role=user.role.name,
            secret_key=self._settings.jwt_secret_key,
            ttl_days=self._settings.jwt_refresh_ttl_days,
        )
        await self._tokens.create_refresh_token(
            RefreshToken(
                user_id=user.id,
                token_hash=hash_token(refresh_token),
                expires_at=refresh_expires,
            )
        )
        return TokenPairResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            expires_in=self._settings.jwt_access_ttl_minutes * 60,
            user=self.to_auth_user(user),
        )


def _ensure_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt
