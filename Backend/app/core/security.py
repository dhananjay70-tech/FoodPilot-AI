"""Password hashing and JWT helpers."""

import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

import bcrypt
import jwt

from app.core.config import settings

ACCESS_TOKEN_TYPE = "access"


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False


def create_access_token(
    subject: str | uuid.UUID,
    expires_delta: timedelta | None = None,
    extra_claims: dict[str, Any] | None = None,
) -> tuple[str, int]:
    """Create a signed JWT. Returns (token, expires_in_seconds)."""
    if not settings.jwt_secret:
        raise RuntimeError("JWT_SECRET is not configured")
    expire_seconds = (
        int(expires_delta.total_seconds())
        if expires_delta
        else settings.jwt_expire_minutes * 60
    )
    now = datetime.now(timezone.utc)
    payload: dict[str, Any] = {
        "sub": str(subject),
        "iat": now,
        "exp": now + timedelta(seconds=expire_seconds),
        "type": ACCESS_TOKEN_TYPE,
    }
    if extra_claims:
        payload.update(extra_claims)
    token = jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)
    return token, expire_seconds


TICKET_SECONDS = 600


def create_ticket(purpose: str, email: str, otp_id: uuid.UUID) -> tuple[str, int]:
    """Short-lived proof that `email` entered its code. Not an access token."""
    token, expires_in = create_access_token(
        email,
        expires_delta=timedelta(seconds=TICKET_SECONDS),
        extra_claims={"type": f"ticket:{purpose}", "jti": str(otp_id)},
    )
    return token, expires_in


def decode_ticket(token: str, purpose: str) -> tuple[str, uuid.UUID]:
    """Return (email, otp id). Raises jwt.PyJWTError on failure."""
    payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    if payload.get("type") != f"ticket:{purpose}":
        raise jwt.InvalidTokenError("wrong token type")
    try:
        return str(payload["sub"]), uuid.UUID(payload["jti"])
    except (KeyError, ValueError):
        raise jwt.InvalidTokenError("malformed ticket") from None


def decode_access_token(token: str) -> dict[str, Any]:
    """Decode and validate a JWT. Raises jwt.PyJWTError on failure."""
    payload = jwt.decode(
        token,
        settings.jwt_secret,
        algorithms=[settings.jwt_algorithm],
    )
    if payload.get("type") != ACCESS_TOKEN_TYPE:
        raise jwt.InvalidTokenError("wrong token type")
    return payload
