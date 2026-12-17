from __future__ import annotations

import hashlib
import hmac
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import jwt
from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher

JWT_ALGORITHM = "HS256"
_password_hasher = PasswordHash((Argon2Hasher(),))


@dataclass(frozen=True, slots=True)
class TokenPayload:
    user_id: int
    role: str
    token_type: str
    expires_at: datetime


def hash_password(password: str) -> str:
    return _password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    return _password_hasher.verify(password, password_hash)


def hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def verify_api_key(provided: str | None, expected: str) -> bool:
    if not provided:
        return False
    return hmac.compare_digest(provided.encode("utf-8"), expected.encode("utf-8"))


def generate_link_code() -> str:
    return secrets.token_urlsafe(18)


def create_access_token(
    *,
    user_id: int,
    role: str,
    secret_key: str,
    ttl_minutes: int,
) -> tuple[str, datetime]:
    return _encode_jwt(
        user_id=user_id,
        role=role,
        token_type="access",
        secret_key=secret_key,
        ttl=timedelta(minutes=ttl_minutes),
    )


def create_refresh_token(
    *,
    user_id: int,
    role: str,
    secret_key: str,
    ttl_days: int,
) -> tuple[str, datetime]:
    return _encode_jwt(
        user_id=user_id,
        role=role,
        token_type="refresh",
        secret_key=secret_key,
        ttl=timedelta(days=ttl_days),
    )


def decode_jwt_token(token: str, *, secret_key: str, expected_type: str) -> TokenPayload | None:
    try:
        decoded = jwt.decode(token, secret_key, algorithms=[JWT_ALGORITHM])
    except jwt.InvalidTokenError:
        return None

    if not isinstance(decoded, dict):
        return None

    sub = decoded.get("sub")
    role = decoded.get("role")
    token_type = decoded.get("type")
    exp = decoded.get("exp")

    if (
        token_type != expected_type
        or not isinstance(sub, str)
        or not isinstance(role, str)
        or not isinstance(exp, (int, float))
    ):
        return None

    try:
        user_id = int(sub)
    except ValueError:
        return None

    return TokenPayload(
        user_id=user_id,
        role=role,
        token_type=token_type,
        expires_at=datetime.fromtimestamp(exp, tz=UTC),
    )


def _encode_jwt(
    *,
    user_id: int,
    role: str,
    token_type: str,
    secret_key: str,
    ttl: timedelta,
) -> tuple[str, datetime]:
    now = datetime.now(UTC)
    expires_at = now + ttl
    payload = {
        "sub": str(user_id),
        "role": role,
        "type": token_type,
        "jti": secrets.token_hex(12),
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    encoded = jwt.encode(payload, secret_key, algorithm=JWT_ALGORITHM)
    return encoded, expires_at
