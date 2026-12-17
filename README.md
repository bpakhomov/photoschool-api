# Photoschool REST API

REST API на **Python 3.14 + Sanic + sanic-ext + SQLAlchemy 2.0 (async/asyncpg) + Alembic + PostgreSQL** для приёма и совместного учёта заявок ФотоШколы (веб-панель менеджеров + интеграция с чат-ботом мессенджера MAX).

## Архитектура

- API — единственная точка входа в PostgreSQL.
- Веб-панель менеджеров авторизуется по **JWT (Bearer)** (`login` / `refresh` / `logout` / `me`).
- MAX-бот авторизуется по сервисному ключу **`X-API-Key`** (и передаёт `X-Max-User-Id` подтвердившего менеджера при создании заявок и смене статусов).
- Секреты читаются **исключительно** из переменных окружения ОС или Podman secrets (`/run/secrets/*`, `*_FILE`). Использование `.env` файлов не поддерживается.

## Запуск через rootless Podman

### 1. Включите пользовательский сокет Podman и задайте секреты в окружении ОС

```bash
systemctl --user enable --now podman.socket

export POSTGRES_PASSWORD='change_me_db_password'
export JWT_SECRET_KEY="$(python3 -c 'import secrets; print(secrets.token_urlsafe(48))')"
export BOT_API_KEY="$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')"
export MAX_BOT_TOKEN='your_max_bot_token_or_placeholder'
```

`podman compose` смонтирует эти переменные внутрь контейнеров как read-only секреты в `/run/secrets/*` (без `.env` файлов).

### 2. Соберите и запустите стек

```bash
podman compose up --build -d
```

Сервис `migrate` автоматически применит миграции Alembic и посеет роли (`master_manager`, `manager`, `user`), после чего запустится `api` на `http://localhost:8000`.

### 3. Создайте первого `master_manager`

```bash
podman compose exec -it api python -m app.cli create-master --login admin --full-name "Главный менеджер"
```

### 4. (Опционально) Заполните 4 демо-филиала и тестовые заявки

```bash
podman compose exec api python -m app.cli seed-demo
```

### 5. Документация OpenAPI / Swagger

Откройте в браузере: `http://localhost:8000/docs`

## Основные эндпоинты

- **Health:** `GET /api/health`
- **Auth:** `POST /api/auth/login`, `POST /api/auth/refresh`, `POST /api/auth/logout`, `GET /api/auth/me`
- **Заявки:**
  - `GET /api/applications?branch=&age_group=&trial_date=&status=`
  - `GET /api/applications/{id}`
  - `POST /api/applications`
  - `PUT /api/applications/{id}`
  - `PATCH /api/applications/{id}/status`
  - `DELETE /api/applications/{id}`
  - `GET /api/applications/export?branch=&created_from=&created_to=&status=` (выгрузка `.xlsx`)
- **Филиалы:** `GET/POST /api/branches`, `GET/PUT/DELETE /api/branches/{id}`
- **Менеджеры и привязка MAX:**
  - `GET/POST /api/managers`, `GET/PUT/DELETE /api/managers/{id}` (`master_manager`)
  - `GET /api/managers/max-recipients` (MAX-бот)
  - `POST /api/managers/me/max-link-token`, `DELETE /api/managers/me/max-link`
  - `POST /api/managers/{id}/max-link-token`, `DELETE /api/managers/{id}/max-link`
  - `POST /api/managers/link-max` (MAX-бот)
- **MAX-пользователи:** `POST /api/users/max`, `GET /api/users/max/{max_id}` (MAX-бот)
- **Рассылки MAX (заглушка):** `POST /api/broadcasts/max` (`master_manager`)

## Разработка и проверки

```bash
uv run ruff check .
uv run ruff format --check .
uv run ty check
uv run pytest -v
```
