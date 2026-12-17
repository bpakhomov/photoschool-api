from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from functools import wraps

from sanic import HTTPResponse, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.core.security import decode_jwt_token, verify_api_key
from app.db.base import AccessSource, RoleName
from app.db.models.user import User
from app.repositories.user_repo import MANAGER_ROLES, UserRepository

type RouteHandler = Callable[..., Awaitable[HTTPResponse]]


@dataclass(frozen=True, slots=True)
class AuthContext:
    source: AccessSource
    user: User | None
    is_bot: bool


def get_session(request: Request) -> AsyncSession:
    session = getattr(request.ctx, "db_session", None)
    if not isinstance(session, AsyncSession):
        raise RuntimeError("Database session is not initialized on request context")
    return session


def get_settings(request: Request) -> Settings:
    settings = getattr(request.app.ctx, "settings", None)
    if not isinstance(settings, Settings):
        raise RuntimeError("Settings are not initialized on app context")
    return settings


def get_auth_context(request: Request) -> AuthContext:
    auth = getattr(request.ctx, "auth", None)
    if not isinstance(auth, AuthContext):
        raise UnauthorizedError("Authentication required")
    return auth


def require_manager(handler: RouteHandler) -> RouteHandler:
    @wraps(handler)
    async def wrapper(request: Request, *args: object, **kwargs: object) -> HTTPResponse:
        user = await _authenticate_jwt_manager(request)
        request.ctx.auth = AuthContext(source=AccessSource.WEB, user=user, is_bot=False)
        return await handler(request, *args, **kwargs)

    return wrapper


def require_master_manager(handler: RouteHandler) -> RouteHandler:
    @wraps(handler)
    async def wrapper(request: Request, *args: object, **kwargs: object) -> HTTPResponse:
        user = await _authenticate_jwt_manager(request)
        if user.role.name != RoleName.MASTER_MANAGER.value:
            raise ForbiddenError("Only master_manager can perform this action")
        request.ctx.auth = AuthContext(source=AccessSource.WEB, user=user, is_bot=False)
        return await handler(request, *args, **kwargs)

    return wrapper


def require_bot(handler: RouteHandler) -> RouteHandler:
    @wraps(handler)
    async def wrapper(request: Request, *args: object, **kwargs: object) -> HTTPResponse:
        _verify_bot_key(request)
        request.ctx.auth = AuthContext(source=AccessSource.MAX_BOT, user=None, is_bot=True)
        return await handler(request, *args, **kwargs)

    return wrapper


def require_manager_or_bot(
    *,
    require_bot_manager_header: bool = False,
) -> Callable[[RouteHandler], RouteHandler]:
    def decorator(handler: RouteHandler) -> RouteHandler:
        @wraps(handler)
        async def wrapper(request: Request, *args: object, **kwargs: object) -> HTTPResponse:
            api_key = request.headers.get("X-API-Key")
            if api_key is not None:
                _verify_bot_key(request)
                bot_manager = await _resolve_bot_manager(
                    request,
                    required=require_bot_manager_header,
                )
                request.ctx.auth = AuthContext(
                    source=AccessSource.MAX_BOT,
                    user=bot_manager,
                    is_bot=True,
                )
                return await handler(request, *args, **kwargs)

            user = await _authenticate_jwt_manager(request)
            request.ctx.auth = AuthContext(source=AccessSource.WEB, user=user, is_bot=False)
            return await handler(request, *args, **kwargs)

        return wrapper

    return decorator


async def _authenticate_jwt_manager(request: Request) -> User:
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        raise UnauthorizedError("Missing or invalid Authorization header")

    raw_token = auth_header.removeprefix("Bearer ").strip()
    settings = get_settings(request)
    payload = decode_jwt_token(
        raw_token,
        secret_key=settings.jwt_secret_key,
        expected_type="access",
    )
    if payload is None:
        raise UnauthorizedError("Invalid or expired access token")

    user = await UserRepository(get_session(request)).get_by_id(payload.user_id)
    if user is None or not user.is_active or user.role.name not in MANAGER_ROLES:
        raise UnauthorizedError("Manager account is inactive or not found")
    return user


def _verify_bot_key(request: Request) -> None:
    settings = get_settings(request)
    if not verify_api_key(request.headers.get("X-API-Key"), settings.bot_api_key):
        raise UnauthorizedError("Invalid X-API-Key")


async def _resolve_bot_manager(request: Request, *, required: bool) -> User | None:
    raw_max_user_id = request.headers.get("X-Max-User-Id", "").strip()
    if not raw_max_user_id:
        if required:
            raise ForbiddenError("X-Max-User-Id header with manager MAX ID is required")
        return None

    try:
        max_user_id = int(raw_max_user_id)
    except ValueError as exc:
        raise ForbiddenError("X-Max-User-Id header must be an integer") from exc

    user = await UserRepository(get_session(request)).get_by_max_id(max_user_id)
    if user is None or not user.is_active or user.role.name not in MANAGER_ROLES:
        raise ForbiddenError("MAX user does not have active manager permissions")
    return user
