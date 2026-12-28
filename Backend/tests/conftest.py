"""Shared pytest fixtures for FoodPilot AI backend tests.

Integration fixtures run against the configured database but only ever
create rows and delete exactly those rows at teardown — no existing
development or production data is touched.
"""

import uuid

import pytest
from auth_helpers import created_otp_ids, register_body
from fastapi.testclient import TestClient
from sqlalchemy import delete

from app.core.config import settings
from app.core.database import SessionLocal
from app.core.rate_limit import limiter
from app.main import app
from app.models.email_otp import EmailOtp
from app.models.order import Order, OrderConfirmation
from app.models.user import User
from app.services import email_service

TEST_PASSWORD = "TestPassw0rd!"


@pytest.fixture(autouse=True)
def outbox(monkeypatch):
    """No test ever sends a real email: messages are collected here instead."""
    sent: list[dict] = []
    monkeypatch.setattr(settings, "gmail_address", "sender@example.com")
    monkeypatch.setattr(settings, "gmail_app_password", "not-a-real-password")
    for name in ("gmail_client_id", "gmail_client_secret", "gmail_refresh_token"):
        monkeypatch.setattr(settings, name, "")
    # rows made by other tests count toward the all-addresses cap
    monkeypatch.setattr(settings, "otp_max_sends_per_day_total", 1_000_000)
    monkeypatch.setattr(email_service, "send_email",
                        lambda to, subject, text, html: sent.append(
                            {"to": to, "subject": subject, "text": text, "html": html}))
    limiter.clear()
    return sent


@pytest.fixture(scope="session", autouse=True)
def cleanup_helper_otps():
    yield
    if created_otp_ids:
        with SessionLocal() as session:
            session.execute(delete(EmailOtp).where(EmailOtp.id.in_(created_otp_ids)))
            session.commit()


@pytest.fixture(scope="module")
def client():
    return TestClient(app)


@pytest.fixture
def cleanup_users():
    """Track user ids created during a test; delete only those rows.

    Deletes orders (cascades order_items), then the user (cascades profile
    and cart + cart_items via ORM relationships).
    """
    created: list[uuid.UUID] = []
    yield created
    if not created:
        return
    session = SessionLocal()
    try:
        for uid in created:
            session.query(OrderConfirmation).filter(
                OrderConfirmation.user_id == uid
            ).delete()
            for order in session.query(Order).filter(Order.user_id == uid).all():
                session.delete(order)
            user = session.get(User, uid)
            if user is not None:
                session.delete(user)
        session.commit()
    finally:
        session.close()


@pytest.fixture
def make_user(client, cleanup_users):
    """Factory: register a user, return {'id','email','token'} and track cleanup."""

    def _make(name: str = "Test User") -> dict:
        email = f"test-{uuid.uuid4().hex[:12]}@example.com"
        resp = client.post(
            "/api/v1/auth/register",
            json=register_body(name, email, TEST_PASSWORD),
        )
        assert resp.status_code == 201, resp.text
        user_id = uuid.UUID(resp.json()["id"])
        cleanup_users.append(user_id)
        login = client.post(
            "/api/v1/auth/login", json={"email": email, "password": TEST_PASSWORD}
        )
        assert login.status_code == 200, login.text
        return {"id": user_id, "email": email, "token": login.json()["access_token"]}

    return _make


@pytest.fixture
def auth_headers():
    def _headers(token: str) -> dict:
        return {"Authorization": f"Bearer {token}"}

    return _headers


@pytest.fixture
def eval_user(client, cleanup_users):
    """Factory: POST /api/eval/token, track the created user for cleanup."""

    def _make(diet: str = "veg", city: str = "Bengaluru",
              allergens: list[str] | None = None, budget: float | None = None):
        import jwt

        from app.core.config import settings

        body = {"diet": diet, "city": city,
                "allergens": allergens or [], "budget": budget}
        resp = client.post("/api/eval/token", json=body)
        assert resp.status_code == 201, resp.text
        token = resp.json()["token"]
        payload = jwt.decode(
            token, settings.jwt_secret, algorithms=[settings.jwt_algorithm]
        )
        cleanup_users.append(uuid.UUID(payload["sub"]))
        return {"id": uuid.UUID(payload["sub"]), "token": token, "claims": payload}

    return _make
