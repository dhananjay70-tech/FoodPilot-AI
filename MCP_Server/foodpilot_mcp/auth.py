"""Bearer authentication for the MCP server.

Reuses the Backend's JWT validation (`app.core.security.decode_access_token`)
and user lookup (`user_service.get_user_by_id`) — no separate auth system,
no new secrets. The raw token is never logged or returned.

`AuthMiddleware` is a pure ASGI middleware: it validates the Authorization
header on MCP endpoints, loads the active user, stores it in the request
context (context.py), and rejects unauthenticated requests with 401 before
they reach the MCP protocol handler.
"""

import json
import logging

import jwt
from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.core.security import decode_access_token
from app.services import user_service

from .context import set_current_user

logger = logging.getLogger("foodpilot_mcp.auth")


class AuthError(Exception):
    pass


def authenticate_token(token: str) -> object:
    """Validate a Bearer JWT and return the active User.

    Raises AuthError for missing/malformed/expired/invalid/wrong-type tokens
    and for unknown or inactive users.
    """
    if not token or not token.strip():
        raise AuthError("missing token")
    try:
        payload = decode_access_token(token.strip())
    except jwt.ExpiredSignatureError:
        raise AuthError("token expired") from None
    except jwt.PyJWTError:
        raise AuthError("invalid token") from None

    session: Session = SessionLocal()
    try:
        user = user_service.get_user_by_id(session, payload.get("sub", ""))
        if user is not None:
            # Populate the profile relationship while the session is open so
            # the (soon-detached) user object carries it for tool handlers.
            _ = user.profile
    finally:
        session.close()
    if user is None or not user.is_active:
        raise AuthError("unknown or inactive user")
    if not user_service.token_is_current(user, payload):
        raise AuthError("token expired")
    return user


def _extract_bearer(headers: list[tuple[bytes, bytes]]) -> str | None:
    for name, value in headers:
        if name.lower() == b"authorization":
            scheme, _, token = value.decode("latin-1").partition(" ")
            if scheme.lower() == "bearer":
                return token.strip()
    return None


class AuthMiddleware:
    """ASGI middleware enforcing Bearer auth on MCP endpoints.

    Public paths (/health) bypass authentication. Everything else requires a
    valid backend JWT belonging to an active user.
    """

    def __init__(self, app, public_paths: tuple[str, ...] = ("/health",)):
        self.app = app
        self.public_paths = public_paths

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        path = scope.get("path", "")
        if path in self.public_paths:
            await self.app(scope, receive, send)
            return

        token = _extract_bearer(scope.get("headers", []))
        try:
            user = authenticate_token(token) if token else None
            if user is None:
                raise AuthError("missing credentials")
        except AuthError as exc:
            logger.info("MCP auth rejected: %s", exc)
            await self._reject(send, str(exc))
            return
        except Exception:
            logger.exception("MCP auth unexpected failure")
            await self._reject(send, "authentication failed")
            return

        set_current_user(user)
        try:
            await self.app(scope, receive, send)
        finally:
            set_current_user(None)

    @staticmethod
    async def _reject(send, message: str) -> None:
        body = json.dumps(
            {
                "success": False,
                "error": {"code": "unauthorized", "message": f"Authentication failed: {message}"},
            }
        ).encode()
        await send(
            {
                "type": "http.response.start",
                "status": 401,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"www-authenticate", b"Bearer"),
                ],
            }
        )
        await send({"type": "http.response.body", "body": body})
