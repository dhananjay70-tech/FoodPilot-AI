"""The server checks an add_to_cart against what the user asked for."""

import json
from pathlib import Path

import pytest

from app.agent import request_guard, tool_registry

DATASET = Path(__file__).resolve().parents[2] / "dataset"
RESTAURANTS = {r["id"]: r for r in json.loads((DATASET / "restaurants.json").read_text("utf-8"))}
DISHES = json.loads((DATASET / "dishes.json").read_text("utf-8"))


def dish(prefix):
    return next(d for d in DISHES if d["name"].startswith(prefix))


class NoCart:
    """Stands in for the cart lookup: the user has nothing in it."""

    @staticmethod
    def get_or_create_cart(session, user):
        return None

    @staticmethod
    def build_cart_response(session, cart):
        return {"items_subtotal": 0}


@pytest.mark.parametrize("message, name, matches", [
    ("chicken biryani for two", "Pani Puri", False),
    ("order 10 paneer biryanis for the office", "Jeera Rice", False),
    ("egg fried rice please", "Chettinad Chicken", False),
    ("I want prawn curry", "Fish Fry", False),
    ("chicken biryani for two", "Hyderabadi Chicken Biryani", True),
    ("something spicy, no peanuts", "Medu Vada", True),
    ("a dessert please", "Rasmalai", True),
    ("yes, that one", "Jeera Rice", True),
])
def test_a_different_dish_is_not_added(message, name, matches):
    reason = request_guard.check_add(message, {"dish_id": dish(name)["id"]}, None)
    assert (reason is None) is matches, reason


def test_another_restaurant_is_not_substituted():
    d = DISHES[0]
    name = RESTAURANTS[d["restaurant_id"]]["name"]
    assert request_guard.check_add("order from Spice House 7", {"dish_id": d["id"]}, None)
    assert request_guard.check_add(f"order from {name}", {"dish_id": d["id"]}, None) is None


def test_the_limit_includes_the_delivery_fee(monkeypatch):
    monkeypatch.setattr(request_guard, "cart_service", NoCart)
    d = next(d for d in DISHES if d["price"] == 124)
    args = {"dish_id": d["id"]}
    assert "164" in request_guard.check_add("something under 150", args, None)
    assert request_guard.check_add("something under 200", args, None) is None
    # minutes are not money
    assert request_guard.check_add("here within 30 minutes", args, None) is None


def test_only_an_opening_reference_needs_asking():
    assert request_guard.refers_to_nothing("make it two", has_history=False)
    assert not request_guard.refers_to_nothing("make it two", has_history=True)
    assert not request_guard.refers_to_nothing("make it two paneer tikkas", has_history=False)


def test_text_numbers_are_read_and_nonsense_is_not():
    args = tool_registry.coerce_arguments(
        "add_to_cart", {"dish_id": "D0001", "quantity": "2"})
    assert args == {"dish_id": "D0001", "quantity": 2}
    assert tool_registry.coerce_arguments("add_to_cart", {"quantity": "lots"}) == {"quantity": "lots"}
    found = tool_registry.coerce_arguments("search_restaurants", {
        "veg_only": "true", "max_price": "350", "city": "Pune", "cuisine": "null"})
    assert found == {"veg_only": True, "max_price": 350, "city": "Pune"}


def test_filtered_search_sees_every_dish_and_restaurant_names():
    from app.core.database import SessionLocal
    from app.services import dish_service

    with SessionLocal() as session:
        items, total = dish_service.list_dishes(
            session, city="Pune", limit=5000, max_rows=5000)
        assert len(items) == total == 500
        first = items[0].restaurant.name
        named, _ = dish_service.list_dishes(
            session, q=first, q_restaurants=True, limit=100)
        assert {d.restaurant.name for d in named} == {first}
