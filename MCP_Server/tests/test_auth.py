"""Bearer authentication tests for the MCP server."""

import asyncio
import uuid
from datetime import timedelta

import jwt
import pytest

from app.core.config import settings
from app.core.security import create_access_token
from foodpilot_mcp.auth import AuthError, AuthMiddleware, authenticate_token
from foodpilot_mcp.context import get_current_user, set_current_user


class TestAuthenticateToken:
    def test_valid_token(self, make_user):
        account = make_user()
        user = authenticate_token(account["token"])
        assert user.id == account["id"]
        assert user.is_active

    def test_missing_token(self):
        with pytest.raises(AuthError):
            authenticate_token("")
        with pytest.raises(AuthError):
            authenticate_token("   ")

    def test_malformed_token(self):
        with pytest.raises(AuthError):
            authenticate_token("not-a-jwt")

    def test_expired_token(self, make_user):
        account = make_user()
        token, _ = create_access_token(
            account["id"], expires_delta=timedelta(seconds=-10)
        )
        with pytest.raises(AuthError, match="expired"):
            authenticate_token(token)

    def test_invalid_signature(self, make_user):
        account = make_user()
        token, _ = create_access_token(account["id"])
        payload = jwt.decode(
            token, settings.jwt_secret, algorithms=[settings.jwt_algorithm]
        )
        forged = jwt.encode(payload, "wrong-secret", algorithm="HS256")
        with pytest.raises(AuthError):
            authenticate_token(forged)

    def test_wrong_token_type(self, make_user):
        account = make_user()
        payload = {"sub": str(account["id"]), "type": "refresh",
                   "iat": 0, "exp": 9999999999}
        token = jwt.encode(payload, settings.jwt_secret, algorithm="HS256")
        with pytest.raises(AuthError):
            authenticate_token(token)

    def test_unknown_user(self):
        token, _ = create_access_token(uuid.uuid4())
        with pytest.raises(AuthError):
            authenticate_token(token)

    def test_inactive_user(self, make_user):
        from app.core.database import SessionLocal
        from app.models.user import User

        account = make_user()
        session = SessionLocal()
        try:
            user = session.get(User, account["id"])
            user.is_active = False
            session.commit()
        finally:
            session.close()
        with pytest.raises(AuthError):
            authenticate_token(account["token"])


class _Downstream:
    """Minimal ASGI app that records whether it was called."""

    def __init__(self):
        self.called = False

    async def __call__(self, scope, receive, send):
        self.called = True
        await send({"type": "http.response.start", "status": 200,
                    "headers": []})
        await send({"type": "http.response.body", "body": b"{}"})


def _call_middleware(token: str | None, path: str = "/mcp"):
    downstream = _Downstream()
    mw = AuthMiddleware(downstream)
    headers = []
    if token is not None:
        headers.append((b"authorization", f"Bearer {token}".encode()))
    scope = {"type": "http", "path": path, "headers": headers}
    sent = []

    async def receive():
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message):
        sent.append(message)

    async def run():
        await mw(scope, receive, send)

    asyncio.run(run())
    status = next(
        (m["status"] for m in sent if m["type"] == "http.response.start"), None
    )
    return downstream.called, status


class TestAuthMiddleware:
    def test_valid_token_passes(self, make_user):
        account = make_user()
        called, status = _call_middleware(account["token"])
        assert called and status == 200

    def test_missing_token_rejected(self):
        called, status = _call_middleware(None)
        assert not called and status == 401

    def test_bad_token_rejected(self):
        called, status = _call_middleware("garbage")
        assert not called and status == 401

    def test_health_is_public(self):
        called, status = _call_middleware(None, path="/health")
        assert called and status == 200

    def test_context_cleared_after_request(self, make_user):
        account = make_user()
        set_current_user(None)
        _call_middleware(account["token"])
        with pytest.raises(RuntimeError):
            get_current_user()
