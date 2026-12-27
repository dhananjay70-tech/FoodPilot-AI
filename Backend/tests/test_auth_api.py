"""Integration tests for auth/profile/eval endpoints.

These tests run against the configured database (Supabase) via FastAPI's
TestClient. Fixtures only create rows and delete exactly those rows at
teardown — no existing data is touched.
"""

import uuid
from datetime import datetime, timedelta, timezone

import jwt
import pytest
from auth_helpers import register_body
from fastapi.testclient import TestClient

from app.core.config import settings
from app.core.database import SessionLocal
from app.main import app
from app.models.user import User

PASSWORD = "TestPassw0rd!"


@pytest.fixture(scope="module")
def client():
    return TestClient(app)


@pytest.fixture
def cleanup_users():
    """Track user ids created during a test; delete only those rows."""
    created: list[uuid.UUID] = []
    yield created
    if not created:
        return
    session = SessionLocal()
    try:
        for uid in created:
            user = session.get(User, uid)
            if user is not None:
                session.delete(user)  # cascades to profile via ORM relationship
        session.commit()
    finally:
        session.close()


def _register(client, email=None, name="Test User", password=PASSWORD):
    email = email or f"test-{uuid.uuid4().hex[:12]}@example.com"
    resp = client.post(
        "/api/v1/auth/register",
        json=register_body(name, email, password),
    )
    return resp, email


def _login(client, email, password=PASSWORD):
    return client.post("/api/v1/auth/login", json={"email": email, "password": password})


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


class TestRegistration:
    def test_successful_registration(self, client, cleanup_users):
        resp, email = _register(client)
        assert resp.status_code == 201, resp.text
        body = resp.json()
        assert body["email"] == email.lower()
        assert body["is_active"] is True
        assert body["id"]
        assert body["profile"]["full_name"] == "Test User"
        cleanup_users.append(uuid.UUID(body["id"]))

    def test_duplicate_email(self, client, cleanup_users):
        resp, email = _register(client)
        assert resp.status_code == 201
        cleanup_users.append(uuid.UUID(resp.json()["id"]))
        resp2 = client.post(
            "/api/v1/auth/register",
            json=register_body("Again", email.upper(), PASSWORD),
        )
        assert resp2.status_code == 409

    def test_invalid_email(self, client):
        resp = client.post(
            "/api/v1/auth/register",
            json={"name": "T", "email": "not-an-email", "password": PASSWORD},
        )
        assert resp.status_code == 422

    def test_weak_password(self, client):
        resp = client.post(
            "/api/v1/auth/register",
            json={"name": "T", "email": "x@example.com", "password": "short"},
        )
        assert resp.status_code == 422

    def test_password_is_hashed_not_stored_plaintext(self, client, cleanup_users):
        resp, _ = _register(client, password="MySecret123!")
        assert resp.status_code == 201
        cleanup_users.append(uuid.UUID(resp.json()["id"]))
        # The API must never return the password hash
        assert "password" not in resp.json()
        assert "password_hash" not in resp.json()
        session = SessionLocal()
        try:
            user = session.get(User, uuid.UUID(resp.json()["id"]))
            assert user.password_hash != "MySecret123!"
            assert user.password_hash.startswith("$2")
        finally:
            session.close()


class TestLogin:
    def test_successful_login_returns_jwt(self, client, cleanup_users):
        resp, email = _register(client)
        cleanup_users.append(uuid.UUID(resp.json()["id"]))
        login = _login(client, email)
        assert login.status_code == 200, login.text
        body = login.json()
        assert body["access_token"]
        assert body["token_type"] == "bearer"
        assert body["expires_in"] > 0
        payload = jwt.decode(
            body["access_token"], settings.jwt_secret, algorithms=[settings.jwt_algorithm]
        )
        assert payload["sub"] == resp.json()["id"]

    def test_login_wrong_password(self, client, cleanup_users):
        resp, email = _register(client)
        cleanup_users.append(uuid.UUID(resp.json()["id"]))
        login = _login(client, email, password="WrongPass999!")
        assert login.status_code == 401

    def test_login_unknown_email(self, client):
        login = _login(client, f"ghost-{uuid.uuid4().hex[:8]}@example.com")
        assert login.status_code == 401

    def test_login_email_case_insensitive(self, client, cleanup_users):
        resp, email = _register(client)
        cleanup_users.append(uuid.UUID(resp.json()["id"]))
        login = _login(client, email.upper())
        assert login.status_code == 200


class TestAuthentication:
    def _make_user_with_token(self, client, cleanup_users):
        resp, email = _register(client)
        user_id = uuid.UUID(resp.json()["id"])
        cleanup_users.append(user_id)
        token = _login(client, email).json()["access_token"]
        return user_id, token

    def test_valid_jwt_accesses_me(self, client, cleanup_users):
        user_id, token = self._make_user_with_token(client, cleanup_users)
        resp = client.get("/api/v1/auth/me", headers=_auth(token))
        assert resp.status_code == 200
        assert resp.json()["id"] == str(user_id)

    def test_missing_authorization_header(self, client):
        resp = client.get("/api/v1/auth/me")
        assert resp.status_code == 401

    def test_invalid_jwt(self, client):
        resp = client.get("/api/v1/auth/me", headers=_auth("not.a.jwt"))
        assert resp.status_code == 401

    def test_expired_jwt(self, client, cleanup_users):
        user_id, _ = self._make_user_with_token(client, cleanup_users)
        now = datetime.now(timezone.utc)
        expired = jwt.encode(
            {
                "sub": str(user_id),
                "iat": now - timedelta(hours=2),
                "exp": now - timedelta(hours=1),
                "type": "access",
            },
            settings.jwt_secret,
            algorithm=settings.jwt_algorithm,
        )
        resp = client.get("/api/v1/auth/me", headers=_auth(expired))
        assert resp.status_code == 401

    def test_nonexistent_user_jwt(self, client):
        now = datetime.now(timezone.utc)
        token = jwt.encode(
            {
                "sub": str(uuid.uuid4()),
                "iat": now,
                "exp": now + timedelta(hours=1),
                "type": "access",
            },
            settings.jwt_secret,
            algorithm=settings.jwt_algorithm,
        )
        resp = client.get("/api/v1/auth/me", headers=_auth(token))
        assert resp.status_code == 401


class TestProfile:
    def _user_and_token(self, client, cleanup_users):
        resp, email = _register(client)
        user_id = uuid.UUID(resp.json()["id"])
        cleanup_users.append(user_id)
        token = _login(client, email).json()["access_token"]
        return user_id, token

    def test_fetch_profile(self, client, cleanup_users):
        user_id, token = self._user_and_token(client, cleanup_users)
        resp = client.get("/api/v1/profile", headers=_auth(token))
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert body["user_id"] == str(user_id)
        assert body["full_name"] == "Test User"

    def test_update_profile(self, client, cleanup_users):
        user_id, token = self._user_and_token(client, cleanup_users)
        resp = client.put(
            "/api/v1/profile",
            headers=_auth(token),
            json={
                "city": "Pune",
                "diet": "veg",
                "allergens": ["nuts"],
                "budget": 750.0,
                "phone": "9999999999",
            },
        )
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert body["city"] == "Pune"
        assert body["diet"] == "veg"
        assert body["allergens"] == ["nuts"]
        assert float(body["budget"]) == 750.0
        # persisted
        resp2 = client.get("/api/v1/profile", headers=_auth(token))
        assert resp2.json()["diet"] == "veg"

    def test_partial_update_preserves_other_fields(self, client, cleanup_users):
        _, token = self._user_and_token(client, cleanup_users)
        client.put("/api/v1/profile", headers=_auth(token), json={"city": "Delhi", "diet": "jain"})
        resp = client.put("/api/v1/profile", headers=_auth(token), json={"phone": "123"})
        body = resp.json()
        assert body["city"] == "Delhi"
        assert body["diet"] == "jain"
        assert body["phone"] == "123"

    def test_invalid_diet_rejected(self, client, cleanup_users):
        _, token = self._user_and_token(client, cleanup_users)
        resp = client.put("/api/v1/profile", headers=_auth(token), json={"diet": "vegan"})
        assert resp.status_code == 422

    def test_invalid_budget_rejected(self, client, cleanup_users):
        _, token = self._user_and_token(client, cleanup_users)
        for bad in (0, -50):
            resp = client.put("/api/v1/profile", headers=_auth(token), json={"budget": bad})
            assert resp.status_code == 422

    def test_cannot_set_other_users_profile(self, client, cleanup_users):
        """Profile endpoints are scoped to the token user — no user_id param exists."""
        _, token_a = self._user_and_token(client, cleanup_users)
        _, token_b = self._user_and_token(client, cleanup_users)
        client.put("/api/v1/profile", headers=_auth(token_a), json={"city": "Mumbai"})
        resp_b = client.get("/api/v1/profile", headers=_auth(token_b))
        assert resp_b.json()["city"] != "Mumbai"
        # attempt to inject user_id — must be ignored, not honored
        resp = client.put(
            "/api/v1/profile",
            headers=_auth(token_b),
            json={"city": "Chennai", "user_id": str(uuid.uuid4())},
        )
        assert resp.status_code == 200
        assert resp.json()["city"] == "Chennai"

    def test_profile_requires_auth(self, client):
        assert client.get("/api/v1/profile").status_code == 401
        assert client.put("/api/v1/profile", json={"city": "X"}).status_code == 401


class TestEvalToken:
    VALID_BODY = {"diet": "veg", "allergens": ["peanuts"], "city": "Bengaluru", "budget": 500}

    def test_valid_request_returns_token(self, client, cleanup_users):
        resp = client.post("/api/eval/token", json=self.VALID_BODY)
        assert resp.status_code == 201, resp.text
        body = resp.json()
        assert "token" in body
        token = body["token"]
        payload = jwt.decode(
            token, settings.jwt_secret, algorithms=[settings.jwt_algorithm]
        )
        assert payload["sub"]
        assert payload["diet"] == "veg"
        assert payload["city"] == "Bengaluru"
        assert payload["allergens"] == ["peanuts"]
        assert payload["budget"] == 500
        cleanup_users.append(uuid.UUID(payload["sub"]))

    def test_token_accepted_by_protected_endpoint(self, client, cleanup_users):
        resp = client.post("/api/eval/token", json=self.VALID_BODY)
        token = resp.json()["token"]
        payload = jwt.decode(
            token, settings.jwt_secret, algorithms=[settings.jwt_algorithm]
        )
        cleanup_users.append(uuid.UUID(payload["sub"]))
        me = client.get("/api/v1/auth/me", headers=_auth(token))
        assert me.status_code == 200
        assert me.json()["email"].endswith("@eval.foodpilot.local")
        profile = client.get("/api/v1/profile", headers=_auth(token))
        assert profile.status_code == 200
        assert profile.json()["diet"] == "veg"
        assert profile.json()["city"] == "Bengaluru"
        assert profile.json()["allergens"] == ["peanuts"]

    def test_each_call_creates_fresh_user(self, client, cleanup_users):
        r1 = client.post("/api/eval/token", json=self.VALID_BODY)
        r2 = client.post("/api/eval/token", json=self.VALID_BODY)
        assert r1.status_code == r2.status_code == 201
        p1 = jwt.decode(r1.json()["token"], settings.jwt_secret, algorithms=[settings.jwt_algorithm])
        p2 = jwt.decode(r2.json()["token"], settings.jwt_secret, algorithms=[settings.jwt_algorithm])
        assert p1["sub"] != p2["sub"]
        cleanup_users.extend([uuid.UUID(p1["sub"]), uuid.UUID(p2["sub"])])

    @pytest.mark.parametrize(
        "body",
        [
            {},                                            # missing everything
            {"city": "Pune"},                              # missing diet
            {"diet": "veg"},                               # missing city
            {"diet": "vegan", "city": "Pune"},             # invalid diet
            {"diet": "veg", "city": ""},                   # blank city
            {"diet": "veg", "city": "Pune", "budget": 0},  # non-positive budget
            {"diet": "veg", "city": "Pune", "allergens": [""]},
        ],
    )
    def test_invalid_requests_rejected(self, client, body):
        resp = client.post("/api/eval/token", json=body)
        assert resp.status_code == 422, resp.text

    def test_defaults_applied(self, client, cleanup_users):
        resp = client.post("/api/eval/token", json={"diet": "jain", "city": "Delhi"})
        assert resp.status_code == 201
        payload = jwt.decode(
            resp.json()["token"], settings.jwt_secret, algorithms=[settings.jwt_algorithm]
        )
        cleanup_users.append(uuid.UUID(payload["sub"]))
        assert payload["allergens"] == []
        profile = client.get("/api/v1/profile", headers=_auth(resp.json()["token"]))
        assert profile.json()["diet"] == "jain"
