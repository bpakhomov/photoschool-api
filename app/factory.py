from __future__ import annotations

from sanic import HTTPResponse, Request, Sanic
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.api.routes import api_bp
from app.core.config import Settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging
from app.db.session import create_engine_and_sessionmaker
from app.integrations.max_client import MaxClient


def create_app(
    *,
    settings: Settings | None = None,
    app_name: str = "photoschool_api",
) -> Sanic:
    resolved_settings = settings or Settings.from_env()
    configure_logging(resolved_settings.log_level)

    app = Sanic(app_name)
    app.ctx.settings = resolved_settings
    app.config.CORS_ORIGINS = list(resolved_settings.cors_origins)
    app.config.OAS = resolved_settings.swagger_enabled
    app.config.OAS_UI_DEFAULT = "swagger"
    app.config.API_TITLE = "Photoschool REST API"
    app.config.API_VERSION = "0.1.0"
    app.config.API_DESCRIPTION = (
        "REST API for Photoschool application management and MAX messenger bot integration."
    )

    if resolved_settings.swagger_enabled:
        app.ext.openapi.add_security_scheme(
            "BearerAuth",
            "http",
            scheme="bearer",
            bearer_format="JWT",
        )
        app.ext.openapi.add_security_scheme(
            "BotApiKey",
            "apiKey",
            location="header",
            name="X-API-Key",
        )

    register_exception_handlers(app)
    app.blueprint(api_bp)
    _register_lifecycle_hooks(app)
    return app


async def setup_app_resources(sanic_app: Sanic) -> None:
    settings: Settings = sanic_app.ctx.settings
    engine, session_factory = create_engine_and_sessionmaker(settings.database_url)
    sanic_app.ctx.db_engine = engine
    sanic_app.ctx.session_factory = session_factory

    max_client = MaxClient(settings)
    await max_client.start()
    sanic_app.ctx.max_client = max_client


async def teardown_app_resources(sanic_app: Sanic) -> None:
    max_client = getattr(sanic_app.ctx, "max_client", None)
    if isinstance(max_client, MaxClient):
        await max_client.close()

    engine = getattr(sanic_app.ctx, "db_engine", None)
    if isinstance(engine, AsyncEngine):
        await engine.dispose()


def _register_lifecycle_hooks(app: Sanic) -> None:
    @app.before_server_start
    async def setup_resources(sanic_app: Sanic) -> None:
        await setup_app_resources(sanic_app)

    @app.after_server_stop
    async def teardown_resources(sanic_app: Sanic) -> None:
        await teardown_app_resources(sanic_app)

    @app.on_request
    async def open_db_session(request: Request) -> None:
        session_factory: async_sessionmaker[AsyncSession] = request.app.ctx.session_factory
        request.ctx.db_session = session_factory()

    @app.on_response
    async def close_db_session(request: Request, _response: HTTPResponse) -> None:
        session = getattr(request.ctx, "db_session", None)
        if isinstance(session, AsyncSession):
            await session.close()
