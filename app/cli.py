from __future__ import annotations

import argparse
import asyncio
import getpass
import os
from datetime import date, timedelta
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.security import hash_password
from app.db.base import AccessSource, ApplicationStatus, RoleName
from app.db.models.application import Application
from app.db.models.branch import Branch
from app.db.models.user import User
from app.db.session import create_engine_and_sessionmaker
from app.repositories.branch_repo import BranchRepository
from app.repositories.user_repo import UserRepository

DEMO_BRANCHES: tuple[tuple[str, str], ...] = (
    ("Центральный", "Волгоград, пр-т Ленина, 25"),
    ("Ворошиловский", "Волгоград, ул. Рабоче-Крестьянская, 18"),
    ("Дзержинский", "Волгоград, ул. Качинцев, 63"),
    ("Краснооктябрьский", "Волгоград, пр-т Металлургов, 30"),
)


async def _create_master(login: str | None, full_name: str | None) -> None:
    settings = Settings.from_env()
    resolved_login = (login or os.environ.get("INITIAL_MASTER_LOGIN", "")).strip()
    if not resolved_login:
        resolved_login = input("Master manager login: ").strip()
    if len(resolved_login) < 3:
        raise SystemExit("Login must be at least 3 characters long")

    password = _read_initial_password()
    if len(password) < 8:
        raise SystemExit("Password must be at least 8 characters long")

    engine, session_factory = create_engine_and_sessionmaker(settings.database_url)
    try:
        async with session_factory() as session:
            users = UserRepository(session)
            existing = await users.get_by_login(resolved_login)
            if existing is not None:
                print(f"User '{resolved_login}' already exists (id={existing.id}).")
                return

            role = await users.get_role_by_name(RoleName.MASTER_MANAGER.value)
            if role is None:
                raise SystemExit("Role 'master_manager' not found. Run alembic upgrade head first.")

            user = User(
                role_id=role.id,
                login=resolved_login,
                password_hash=hash_password(password),
                full_name=full_name or "Master Manager",
                is_active=True,
            )
            created = await users.create(user)
            await session.commit()
            print(f"Created master_manager '{created.login}' (id={created.id}).")
    finally:
        await engine.dispose()


async def _seed_demo() -> None:
    settings = Settings.from_env()
    engine, session_factory = create_engine_and_sessionmaker(settings.database_url)
    try:
        async with session_factory() as session:
            branches = await _ensure_demo_branches(session)
            await _ensure_demo_applications(session, branches)
            await session.commit()
            print(f"Demo data ready: {len(branches)} branches and sample applications.")
    finally:
        await engine.dispose()


async def _ensure_demo_branches(session: AsyncSession) -> list[Branch]:
    repo = BranchRepository(session)
    result: list[Branch] = []
    for name, address in DEMO_BRANCHES:
        existing = await repo.get_by_name(name)
        if existing is not None:
            result.append(existing)
            continue
        branch = await repo.create(
            Branch(
                name=name,
                address=address,
                is_active=True,
                created_via=AccessSource.CLI,
            )
        )
        result.append(branch)
    return result


async def _ensure_demo_applications(session: AsyncSession, branches: list[Branch]) -> None:
    today = date.today()
    samples = (
        (0, "средняя", "Артём", 10, "Анна Иванова", "+79991112233", today + timedelta(days=2)),
        (1, "старшая", "София", 14, "Елена Петрова", "+79992223344", today + timedelta(days=3)),
        (2, "средняя", "Максим", 11, "Дмитрий Сидоров", "+79993334455", today + timedelta(days=4)),
        (3, "старшая", "Алиса", 15, "Ольга Смирнова", "+79994445566", today + timedelta(days=5)),
    )
    for branch_idx, age_group, child_name, child_age, parent_name, phone, trial_date in samples:
        session.add(
            Application(
                branch_id=branches[branch_idx].id,
                status=ApplicationStatus.CONFIRMED,
                age_group=age_group,
                child_name=child_name,
                child_age=child_age,
                parent_name=parent_name,
                parent_phone=phone,
                trial_date=trial_date,
                comment="Демонстрационная заявка",
                created_via=AccessSource.CLI,
                status_changed_via=AccessSource.CLI,
            )
        )


def _read_initial_password() -> str:
    password_file = os.environ.get("INITIAL_MASTER_PASSWORD_FILE", "").strip()
    if password_file:
        return Path(password_file).read_text(encoding="utf-8").strip()
    env_password = os.environ.get("INITIAL_MASTER_PASSWORD", "").strip()
    if env_password:
        return env_password
    return getpass.getpass("Master manager password: ").strip()


def main() -> None:
    parser = argparse.ArgumentParser(description="Photoschool API management CLI")
    subparsers = parser.add_subparsers(dest="command", required=True)

    master_parser = subparsers.add_parser("create-master", help="Create initial master_manager")
    master_parser.add_argument("--login", default=None)
    master_parser.add_argument("--full-name", default=None)

    subparsers.add_parser("seed-demo", help="Seed 4 demo branches and sample applications")

    args = parser.parse_args()
    if args.command == "create-master":
        asyncio.run(_create_master(args.login, args.full_name))
    elif args.command == "seed-demo":
        asyncio.run(_seed_demo())


if __name__ == "__main__":
    main()
