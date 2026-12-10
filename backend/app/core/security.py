from datetime import datetime, timedelta, timezone
from typing import Any
import uuid

import jwt
from jwt import InvalidTokenError
from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher

from app.core.config import Settings

TOKEN_TYPE_ACCESS = "access"
SUPPORTED_JWT_ALGORITHM = "HS256"
MIN_JWT_SECRET_LENGTH = 32
_DISALLOWED_JWT_SECRETS = frozenset(
    {
        "replace-with-a-cryptographically-secure-random-secret",
        "changeme",
        "secret",
        "your-secret-key",
    }
)

_password_hasher = PasswordHash((Argon2Hasher(),))
# Precomputed Argon2 hash used to keep timing consistent when an email is unknown.
_DUMMY_ARGON2_HASH = _password_hasher.hash("careerlens-dummy-password-for-timing")


class TokenValidationError(Exception):
    """Raised when an access token is invalid, expired, or malformed."""


def hash_password(password: str) -> str:
    """Hash a plaintext password using Argon2."""
    return _password_hasher.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plaintext password against a stored Argon2 hash."""
    if not plain_password or not hashed_password:
        return False
    try:
        return _password_hasher.verify(plain_password, hashed_password)
    except Exception:
        return False


def verify_dummy_password(plain_password: str) -> None:
    """Run a constant-cost Argon2 verification for unknown-email login attempts."""
    try:
        _password_hasher.verify(plain_password, _DUMMY_ARGON2_HASH)
    except Exception:
        pass


def _get_jwt_settings(settings: Settings) -> tuple[str, str, int]:
    """Validate and return (secret_key, algorithm, expire_minutes)."""
    raw_secret = settings.JWT_SECRET_KEY
    secret_key = (
        raw_secret.get_secret_value()
        if hasattr(raw_secret, "get_secret_value")
        else raw_secret
    )
    if not secret_key or not secret_key.strip():
        raise RuntimeError("JWT_SECRET_KEY is not configured.")
    if len(secret_key) < MIN_JWT_SECRET_LENGTH:
        raise RuntimeError(
            f"JWT_SECRET_KEY must be at least {MIN_JWT_SECRET_LENGTH} characters."
        )
    if secret_key.strip().lower() in _DISALLOWED_JWT_SECRETS:
        raise RuntimeError("JWT_SECRET_KEY must not use a placeholder value.")

    algorithm = settings.JWT_ALGORITHM
    if algorithm != SUPPORTED_JWT_ALGORITHM:
        raise RuntimeError(
            f"Unsupported JWT_ALGORITHM '{algorithm}'. Only {SUPPORTED_JWT_ALGORITHM} is supported."
        )

    expire_minutes = settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES
    if expire_minutes <= 0:
        raise RuntimeError("JWT_ACCESS_TOKEN_EXPIRE_MINUTES must be positive.")

    return secret_key, algorithm, expire_minutes


def create_access_token(
    subject: str | uuid.UUID,
    settings: Settings,
    expires_delta: timedelta | None = None,
) -> tuple[str, int]:
    """Create a signed HS256 JWT access token and return (token, expires_in_seconds)."""
    secret_key, algorithm, default_expire_minutes = _get_jwt_settings(settings)
    delta = expires_delta if expires_delta is not None else timedelta(minutes=default_expire_minutes)

    now = datetime.now(timezone.utc)
    expire_at = now + delta

    payload: dict[str, Any] = {
        "sub": str(subject),
        "iat": now,
        "exp": expire_at,
        "type": TOKEN_TYPE_ACCESS,
    }
    token = jwt.encode(payload, secret_key, algorithm=algorithm)
    return token, max(int(delta.total_seconds()), 0)


def decode_access_token(token: str, settings: Settings) -> dict[str, Any]:
    """Validate an HS256 JWT access token and return its decoded claims."""
    secret_key, algorithm, _ = _get_jwt_settings(settings)

    try:
        payload = jwt.decode(
            token,
            secret_key,
            algorithms=[algorithm],
            options={"require": ["sub", "iat", "exp", "type"]},
        )
    except InvalidTokenError as exc:
        raise TokenValidationError("Invalid or expired access token.") from exc

    if payload.get("type") != TOKEN_TYPE_ACCESS:
        raise TokenValidationError("Invalid token type.")

    subject = payload.get("sub")
    if not isinstance(subject, str):
        raise TokenValidationError("Invalid token subject.")
    try:
        uuid.UUID(subject)
    except (ValueError, TypeError) as exc:
        raise TokenValidationError("Invalid token subject.") from exc

    return payload
