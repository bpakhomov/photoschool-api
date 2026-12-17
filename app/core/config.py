from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote_plus

SECRETS_DIR = Path("/run/secrets")


class ConfigError(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class Settings:
    database_url: str
    jwt_secret_key: str
    bot_api_key: str
    max_bot_token: str | None
    max_api_base_url: str
    max_api_ca_bundle: str | None
    cors_origins: tuple[str, ...]
    jwt_access_ttl_minutes: int
    jwt_refresh_ttl_days: int
    max_link_token_ttl_minutes: int
    swagger_enabled: bool
    log_level: str

    @classmethod
    def from_env(cls) -> Settings:
        database_url = _build_database_url()
        jwt_secret_key = _require_secret("JWT_SECRET_KEY", "jwt_secret_key", min_length=32)
        bot_api_key = _require_secret("BOT_API_KEY", "bot_api_key", min_length=24)
        max_bot_token = _read_optional_secret("MAX_BOT_TOKEN", "max_bot_token")
        max_api_base_url = os.environ.get(
            "MAX_API_BASE_URL", "https://platform-api2.max.ru"
        ).rstrip("/")
        max_api_ca_bundle = os.environ.get("MAX_API_CA_BUNDLE") or None
        raw_origins = os.environ.get("CORS_ORIGINS", "http://localhost:5173")
        cors_origins = tuple(origin.strip() for origin in raw_origins.split(",") if origin.strip())

        return cls(
            database_url=database_url,
            jwt_secret_key=jwt_secret_key,
            bot_api_key=bot_api_key,
            max_bot_token=max_bot_token,
            max_api_base_url=max_api_base_url,
            max_api_ca_bundle=max_api_ca_bundle,
            cors_origins=cors_origins,
            jwt_access_ttl_minutes=_read_positive_int("JWT_ACCESS_TTL_MINUTES", 30),
            jwt_refresh_ttl_days=_read_positive_int("JWT_REFRESH_TTL_DAYS", 14),
            max_link_token_ttl_minutes=_read_positive_int("MAX_LINK_TOKEN_TTL_MINUTES", 10),
            swagger_enabled=_read_bool("SWAGGER_ENABLED", default=True),
            log_level=os.environ.get("LOG_LEVEL", "INFO").upper(),
        )


def _build_database_url() -> str:
    direct_url = _read_optional_secret("DATABASE_URL", "database_url")
    if direct_url:
        return direct_url

    host = os.environ.get("DB_HOST", "").strip()
    port = os.environ.get("DB_PORT", "5432").strip()
    name = os.environ.get("DB_NAME", "").strip()
    user = os.environ.get("DB_USER", "").strip()
    password = _read_optional_secret("DB_PASSWORD", "postgres_password")

    missing = [
        key
        for key, value in (
            ("DB_HOST", host),
            ("DB_NAME", name),
            ("DB_USER", user),
            ("DB_PASSWORD/postgres_password", password),
        )
        if not value
    ]
    if missing:
        raise ConfigError(
            f"Missing database configuration: {', '.join(missing)} (or set DATABASE_URL)"
        )

    assert password is not None
    encoded_user = quote_plus(user)
    encoded_password = quote_plus(password)
    return f"postgresql+asyncpg://{encoded_user}:{encoded_password}@{host}:{port}/{name}"


def _require_secret(env_name: str, secret_name: str, *, min_length: int) -> str:
    value = _read_optional_secret(env_name, secret_name)
    if not value:
        raise ConfigError(
            f"Required secret '{env_name}' is not set "
            f"(checked {env_name}_FILE, /run/secrets/{secret_name}, and {env_name})"
        )
    if len(value) < min_length:
        raise ConfigError(f"Secret '{env_name}' must be at least {min_length} characters long")
    return value


def _read_optional_secret(env_name: str, secret_name: str) -> str | None:
    file_env = os.environ.get(f"{env_name}_FILE", "").strip()
    if file_env:
        return _read_secret_file(Path(file_env), env_name)

    podman_secret = SECRETS_DIR / secret_name
    if podman_secret.is_file():
        return _read_secret_file(podman_secret, env_name)

    env_val = os.environ.get(env_name, "").strip()
    return env_val or None


def _read_secret_file(path: Path, env_name: str) -> str:
    try:
        content = path.read_text(encoding="utf-8").strip()
    except OSError as exc:
        raise ConfigError(f"Failed to read secret file '{path}' for '{env_name}': {exc}") from exc
    if not content:
        raise ConfigError(f"Secret file '{path}' for '{env_name}' is empty")
    return content


def _read_positive_int(env_name: str, default: int) -> int:
    raw = os.environ.get(env_name, "").strip()
    if not raw:
        return default
    try:
        value = int(raw)
    except ValueError as exc:
        raise ConfigError(f"Environment variable '{env_name}' must be an integer") from exc
    if value <= 0:
        raise ConfigError(f"Environment variable '{env_name}' must be positive")
    return value


def _read_bool(env_name: str, *, default: bool) -> bool:
    raw = os.environ.get(env_name, "").strip().lower()
    if not raw:
        return default
    if raw in {"1", "true", "yes", "on"}:
        return True
    if raw in {"0", "false", "no", "off"}:
        return False
    raise ConfigError(f"Environment variable '{env_name}' must be a boolean")
