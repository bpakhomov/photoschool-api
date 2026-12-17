from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.tokens import MaxLinkToken, RefreshToken


class TokenRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create_refresh_token(self, token: RefreshToken) -> RefreshToken:
        self._session.add(token)
        await self._session.flush()
        return token

    async def get_refresh_token_by_hash(self, token_hash: str) -> RefreshToken | None:
        stmt = select(RefreshToken).where(RefreshToken.token_hash == token_hash).with_for_update()
        return await self._session.scalar(stmt)

    async def revoke_refresh_token(self, token: RefreshToken) -> None:
        token.revoked_at = datetime.now(UTC)
        await self._session.flush()

    async def revoke_all_user_refresh_tokens(self, user_id: int) -> None:
        stmt = (
            update(RefreshToken)
            .where(
                RefreshToken.user_id == user_id,
                RefreshToken.revoked_at.is_(None),
            )
            .values(revoked_at=datetime.now(UTC))
        )
        await self._session.execute(stmt)

    async def invalidate_unused_max_link_tokens(self, user_id: int) -> None:
        stmt = (
            update(MaxLinkToken)
            .where(
                MaxLinkToken.user_id == user_id,
                MaxLinkToken.used_at.is_(None),
            )
            .values(used_at=datetime.now(UTC))
        )
        await self._session.execute(stmt)

    async def create_max_link_token(self, token: MaxLinkToken) -> MaxLinkToken:
        self._session.add(token)
        await self._session.flush()
        return token

    async def get_max_link_token_for_update(self, code_hash: str) -> MaxLinkToken | None:
        stmt = select(MaxLinkToken).where(MaxLinkToken.code_hash == code_hash).with_for_update()
        return await self._session.scalar(stmt)
