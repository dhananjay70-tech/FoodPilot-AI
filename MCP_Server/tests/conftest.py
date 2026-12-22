"""Shared fixtures for FoodPilot MCP server tests.

Integration fixtures run against the configured database but only ever
create rows and delete exactly those rows at teardown — same policy as the
Backend suite. No real customer orders are placed; test orders are created
through the tool layer and deleted immediately afterwards.
"""

import sys
import uuid
from pathlib import Path

import pytest

# Make `foodpilot_mcp` importable (this also puts Backend/ on sys.path).
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import foodpilot_mcp  # noqa: F401,E402  (puts Backend/ on sys.path)
from sqlalchemy import delete, select  # noqa: E402

from app.core.database import SessionLocal  # noqa: E402
from app.core.security import create_access_token  # noqa: E402
from app.models.order import Order, OrderConfirmation  # noqa: E402
from app.models.restaurant import Dish, Restaurant  # noqa: E402
from app.models.user import User  # noqa: E402
from app.services import user_service  # noqa: E402

from foodpilot_mcp.context import set_current_user  # noqa: E402

TEST_PASSWORD = "TestPassw0rd!"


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
            session.execute(
                delete(OrderConfirmation).where(OrderConfirmation.user_id == uid)
            )
            for order in session.scalars(
                select(Order).where(Order.user_id == uid)
            ).all():
                session.delete(order)
            user = session.get(User, uid)
            if user is not None:
                session.delete(user)
        session.commit()
    finally:
        session.close()


@pytest.fixture
def make_user(cleanup_users):
    """Factory: create a user directly via user_service, return
    {'id', 'user', 'token'} and track cleanup."""

    def _make(
        diet: str | None = None,
        allergens: list[str] | None = None,
        budget: float | None = None,
        name: str = "MCP Test User",
    ) -> dict:
        session = SessionLocal()
        try:
            email = f"mcp-test-{uuid.uuid4().hex[:12]}@example.com"
            user = user_service.register_user(
                session, name=name, email=email, password=TEST_PASSWORD
            )
            profile = user_service.get_or_create_profile(session, user)
            if diet is not None:
                profile.diet = diet
            if allergens is not None:
                profile.allergens = allergens
            if budget is not None:
                profile.budget = budget
            session.commit()
            uid = user.id
            session.expunge(user)
        finally:
            session.close()
        cleanup_users.append(uid)
        token, _ = create_access_token(uid)
        return {"id": uid, "user": user, "token": token, "email": email}

    return _make


@pytest.fixture
def as_user():
    """Context manager fixture: run a callable as an authenticated user."""

    class _AsUser:
        def __init__(self, user):
            self.user = user

        def __enter__(self):
            set_current_user(self.user)
            return self.user

        def __exit__(self, *exc):
            set_current_user(None)
            return False

    def _bind(account: dict):
        return _AsUser(account["user"])

    return _bind


def open_dish_source_id(exclude_restaurant_id: str | None = None):
    """(dish_source_id, restaurant_source_id) for an open restaurant's dish."""
    session = SessionLocal()
    try:
        q = (
            select(Dish.source_id, Restaurant.source_id)
            .join(Restaurant, Dish.restaurant_id == Restaurant.id)
            .where(Restaurant.is_open.is_(True))
            .order_by(Dish.source_id)
        )
        if exclude_restaurant_id:
            q = q.where(Restaurant.source_id != exclude_restaurant_id)
        row = session.execute(q).first()
        return row if row else None
    finally:
        session.close()


def closed_dish_source_id():
    """(dish_source_id, restaurant_source_id) for a closed restaurant's dish."""
    session = SessionLocal()
    try:
        row = session.execute(
            select(Dish.source_id, Restaurant.source_id)
            .join(Restaurant, Dish.restaurant_id == Restaurant.id)
            .where(Restaurant.is_open.is_(False))
            .order_by(Dish.source_id)
        ).first()
        return row if row else None
    finally:
        session.close()
