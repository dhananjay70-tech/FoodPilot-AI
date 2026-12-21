"""Offline tests for password hashing and JWT helpers (no DB required)."""

from datetime import datetime, timedelta, timezone

import jwt
import pytest

from app.core import security
from app.core.config import settings


@pytest.fixture(autouse=True)
def _jwt_secret(monkeypatch):
    monkeypatch.setattr(settings, "jwt_secret", "test-secret-key-for-unit-tests-32bytes!!")
    monkeypatch.setattr(settings, "jwt_algorithm", "HS256")
    monkeypatch.setattr(settings, "jwt_expire_minutes", 60)


class TestPasswordHashing:
    def test_hash_and_verify_roundtrip(self):
        password = "correct horse battery staple"
        hashed = security.hash_password(password)
        assert hashed != password
        assert security.verify_password(password, hashed)

    def test_verify_wrong_password(self):
        hashed = security.hash_password("right-password")
        assert not security.verify_password("wrong-password", hashed)

    def test_hash_is_bcrypt_format(self):
        hashed = security.hash_password("password123")
        assert hashed.startswith("$2")

    def test_verify_malformed_hash_returns_false(self):
        assert not security.verify_password("anything", "not-a-bcrypt-hash")


class TestAccessToken:
    def test_create_and_decode_roundtrip(self):
        token, expires_in = security.create_access_token("user-123")
        assert expires_in == 60 * 60
        payload = security.decode_access_token(token)
        assert payload["sub"] == "user-123"
        assert payload["type"] == security.ACCESS_TOKEN_TYPE
        assert "iat" in payload and "exp" in payload

    def test_expired_token_rejected(self):
        token, _ = security.create_access_token(
            "user-123", expires_delta=timedelta(seconds=-10)
        )
        with pytest.raises(jwt.ExpiredSignatureError):
            security.decode_access_token(token)

    def test_tampered_token_rejected(self):
        token, _ = security.create_access_token("user-123")
        tampered = token[:-5] + ("aaaaa" if not token.endswith("aaaaa") else "bbbbb")
        with pytest.raises(jwt.PyJWTError):
            security.decode_access_token(tampered)

    def test_wrong_secret_rejected(self, monkeypatch):
        token, _ = security.create_access_token("user-123")
        monkeypatch.setattr(settings, "jwt_secret", "different-secret")
        with pytest.raises(jwt.PyJWTError):
            security.decode_access_token(token)

    def test_wrong_token_type_rejected(self):
        now = datetime.now(timezone.utc)
        token = jwt.encode(
            {"sub": "u1", "iat": now, "exp": now + timedelta(hours=1), "type": "refresh"},
            settings.jwt_secret,
            algorithm=settings.jwt_algorithm,
        )
        with pytest.raises(jwt.InvalidTokenError):
            security.decode_access_token(token)

    def test_extra_claims_included(self):
        token, _ = security.create_access_token(
            "u1", extra_claims={"diet": "veg", "city": "Pune"}
        )
        payload = security.decode_access_token(token)
        assert payload["diet"] == "veg"
        assert payload["city"] == "Pune"

    def test_missing_secret_raises(self, monkeypatch):
        monkeypatch.setattr(settings, "jwt_secret", "")
        with pytest.raises(RuntimeError):
            security.create_access_token("u1")
