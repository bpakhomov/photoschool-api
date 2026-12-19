# Photoschool REST API

REST API на **Python 3.14 + Sanic + sanic-ext + SQLAlchemy 2.0 (async/asyncpg) + Alembic + PostgreSQL** для приёма и совместного учёта заявок ФотоШколы (веб-панель менеджеров + интеграция с чат-ботом мессенджера MAX).

## Архитектура

- API — единственная точка входа в PostgreSQL.
- Веб-панель менеджеров авторизуется по **JWT (Bearer)** (`login` / `refresh` / `logout` / `me`).
- MAX-бот авторизуется по сервисному ключу **`X-API-Key`** (и передаёт `X-Max-User-Id` подтвердившего менеджера при создании заявок и смене статусов).
- Секреты читаются **исключительно** из переменных окружения ОС или Podman secrets (`/run/secrets/*`, `*_FILE`). Использование `.env` файлов не поддерживается.

## Переменные окружения и секреты

Секреты читаются в строгом порядке приоритета (`app/core/config.py`):

1. `<NAME>_FILE` — путь к файлу со значением секрета.
2. `/run/secrets/<secret_name>` — Podman/Docker secret.
3. `<NAME>` — переменная окружения ОС.

Использование `.env` файлов не поддерживается.

### База данных

Нужно задать либо `DATABASE_URL`, либо четвёрку `DB_HOST` / `DB_NAME` / `DB_USER` / `DB_PASSWORD`.

| Переменная | Секрет (`/run/secrets/`) | Обязательна | По умолчанию | Описание |
|---|---|---|---|---|
| `DATABASE_URL` | `database_url` | условно | — | Полный DSN `postgresql+asyncpg://...` (поддерживается `DATABASE_URL_FILE`). Если задан, параметры `DB_*` не используются |
| `DB_HOST` | — | да (без `DATABASE_URL`) | — | Хост PostgreSQL (в `compose.yaml`: `db`) |
| `DB_PORT` | — | нет | `5432` | Порт PostgreSQL |
| `DB_NAME` | — | да (без `DATABASE_URL`) | — | Имя базы данных |
| `DB_USER` | — | да (без `DATABASE_URL`) | — | Пользователь PostgreSQL |
| `DB_PASSWORD` | `postgres_password` | да (без `DATABASE_URL`) | — | Пароль БД (поддерживается `DB_PASSWORD_FILE`). В `compose.yaml` передаётся через переменную окружения `POSTGRES_PASSWORD` |

### Обязательные секреты

| Переменная | Секрет (`/run/secrets/`) | Требования | Описание |
|---|---|---|---|
| `JWT_SECRET_KEY` | `jwt_secret_key` | ≥ 32 символов | Секретный ключ подписи JWT (поддерживается `JWT_SECRET_KEY_FILE`) |
| `BOT_API_KEY` | `bot_api_key` | ≥ 24 символов | Сервисный ключ для MAX-бота в заголовке `X-API-Key` (поддерживается `BOT_API_KEY_FILE`) |

### Настройки приложения

| Переменная | Обязательна | По умолчанию | Описание |
|---|---|---|---|
| `CORS_ORIGINS` | нет | `http://localhost:5173` | Разрешённые origin через запятую (например, `http://localhost:5173,http://127.0.0.1:5173`) |
| `JWT_ACCESS_TTL_MINUTES` | нет | `30` | Время жизни access-токена (минуты, целое > 0) |
| `JWT_REFRESH_TTL_DAYS` | нет | `14` | Время жизни refresh-токена (дни, целое > 0) |
| `MAX_LINK_TOKEN_TTL_MINUTES` | нет | `10` | Время жизни одноразового токена привязки MAX (минуты, целое > 0) |
| `SWAGGER_ENABLED` | нет | `true` | Включает OpenAPI/Swagger (`/docs`). Принимает `1/true/yes/on` или `0/false/no/off` |
| `LOG_LEVEL` | нет | `INFO` | Уровень логирования (`DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL`) |

### Переменные CLI (`python -m app.cli create-master`)

| Переменная | Обязательна | Описание |
|---|---|---|
| `INITIAL_MASTER_LOGIN` | нет | Логин первого `master_manager` (≥ 3 символов; иначе запрашивается интерактивно) |
| `INITIAL_MASTER_PASSWORD_FILE` | нет | Путь к файлу с паролем первого `master_manager` |
| `INITIAL_MASTER_PASSWORD` | нет | Пароль первого `master_manager` (≥ 8 символов; иначе запрашивается скрытым вводом) |

> **Примечание про `POSTGRES_PASSWORD`:** PostgreSQL применяет пароль **только при первой инициализации** пустого тома `pgdata`. Если пароль изменили после первого запуска, пересоздайте том командой `podman compose down -v && podman compose up --build -d` (все данные в БД будут удалены).

## Запуск через rootless Podman

### 1. Включите пользовательский сокет Podman и задайте секреты в окружении ОС

```bash
systemctl --user enable --now podman.socket

export POSTGRES_PASSWORD='change_me_db_password'
export JWT_SECRET_KEY="$(python3 -c 'import secrets; print(secrets.token_urlsafe(48))')"
export BOT_API_KEY="$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')"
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
- **Филиалы:** `GET/POST /api/branches`, `GET/PUT/DELETE /api/branches/{id}` (с полем `code`)
- **Возрастные группы:** `GET/POST /api/age-groups`, `GET/PUT/DELETE /api/age-groups/{id}` (с полем `code`, составной код `{branch.code}.{age_group.code}.{YY}` вычисляется на лету)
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
