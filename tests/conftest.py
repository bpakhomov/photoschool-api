from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from typing import Protocol

import httpx
import pytest
from sanic import Sanic
from sqlalchemy import event

from app.core.config import Settings
from app.core.security import hash_password
from app.db.base import Base, RoleName
from app.db.models.role import Role
from app.db.models.user import User
from app.factory import create_app, setup_app_resources, teardown_app_resources

TEST_JWT_SECRET = "test-jwt-secret-key-at-least-32-chars-long!!"
TEST_BOT_API_KEY = "test-bot-api-key-at-least-24-chars!!"


class _SQLiteCursor(Protocol):
    def execute(self, sql: str) -> object: ...
    def close(self) -> None: ...


class _SQLiteConnection(Protocol):
    def cursor(self) -> _SQLiteCursor: ...


@pytest.fixture
async def api_client() -> AsyncIterator[httpx.AsyncClient]:
    settings = Settings(
        database_url="sqlite+aiosqlite:///:memory:",
        jwt_secret_key=TEST_JWT_SECRET,
        bot_api_key=TEST_BOT_API_KEY,
        max_bot_token=None,
        max_api_base_url="https://platform-api2.max.ru",
        max_api_ca_bundle=None,
        cors_origins=("http://localhost:5173",),
        jwt_access_ttl_minutes=30,
        jwt_refresh_ttl_days=14,
        max_link_token_ttl_minutes=10,
        swagger_enabled=False,
        log_level="WARNING",
    )
    Sanic.test_mode = True
    app = create_app(settings=settings, app_name=f"test_photoschool_{uuid.uuid4().hex[:8]}")
    app.config.TOUCHUP = False
    app.asgi = True

    await app._startup()
    await setup_app_resources(app)
    try:
        await _init_test_db(app)
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            yield client
    finally:
        await teardown_app_resources(app)


async def _init_test_db(app: Sanic) -> None:
    engine = app.ctx.db_engine

    @event.listens_for(engine.sync_engine, "connect")
    def _enable_sqlite_fk(dbapi_conn: _SQLiteConnection, _record: object) -> None:
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = app.ctx.session_factory
    async with session_factory() as session:
        master_role = Role(name=RoleName.MASTER_MANAGER.value, description="Master")
        manager_role = Role(name=RoleName.MANAGER.value, description="Manager")
        user_role = Role(name=RoleName.USER.value, description="User")
        session.add_all([master_role, manager_role, user_role])
        await session.flush()

        master = User(
            role_id=master_role.id,
            login="master",
            password_hash=hash_password("MasterPass123!"),
            full_name="Главный Менеджер",
            is_active=True,
        )
        manager = User(
            role_id=manager_role.id,
            login="manager1",
            password_hash=hash_password("ManagerPass123!"),
            full_name="Менеджер Один",
            is_active=True,
        )
        session.add_all([master, manager])
        await session.commit()


async def login_headers(
    client: httpx.AsyncClient,
    login: str,
    password: str,
) -> dict[str, str]:
    response = await client.post(
        "/api/auth/login",
        json={"login": login, "password": password},
    )
    assert response.status_code == 200
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
