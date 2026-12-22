"""Cart tool tests: add_to_cart, view_cart (incl. ETA)."""

import pytest

from foodpilot_mcp.tools.cart import add_to_cart, view_cart

from conftest import closed_dish_source_id, open_dish_source_id


class TestViewCart:
    def test_empty_cart(self, make_user, as_user):
        account = make_user()
        with as_user(account):
            result = view_cart()
        assert result["success"] is True
        assert result["data"]["cart"]["item_count"] == 0
        assert result["data"]["cart"]["grand_total"] == "0" or \
            float(result["data"]["cart"]["grand_total"]) == 0
        assert "budget" in result["data"]["cart"]
        assert "budget_exceeded" in result["data"]["cart"]

    def test_cart_includes_eta(self, make_user, as_user):
        account = make_user()
        dish_id, _ = open_dish_source_id()
        with as_user(account):
            add_to_cart(dish_id, 1)
            result = view_cart()
        eta = result["data"]["eta"]
        assert eta is not None
        assert "total_minutes" in eta
        assert "approximate" in eta
        assert "per_restaurant" in eta
        # no customer coordinates -> fallback estimate
        assert eta["approximate"] is True


class TestAddToCart:
    def test_add_item(self, make_user, as_user):
        account = make_user()
        dish_id, _ = open_dish_source_id()
        with as_user(account):
            result = add_to_cart(dish_id, 2)
        assert result["success"] is True
        cart = result["data"]
        assert cart["item_count"] == 2
        item = cart["items"][0]
        assert item["dish_source_id"] == dish_id
        assert float(item["unit_price"]) > 0
        assert float(cart["grand_total"]) > 0

    def test_add_increments_quantity(self, make_user, as_user):
        account = make_user()
        dish_id, _ = open_dish_source_id()
        with as_user(account):
            add_to_cart(dish_id, 1)
            result = add_to_cart(dish_id, 2)
        assert result["data"]["item_count"] == 3

    def test_invalid_dish(self, make_user, as_user):
        account = make_user()
        with as_user(account):
            result = add_to_cart("D9999", 1)
        assert result["success"] is False
        assert result["error"]["code"] == "not_found"

    def test_invalid_quantity(self, make_user, as_user):
        account = make_user()
        dish_id, _ = open_dish_source_id()
        with as_user(account):
            result = add_to_cart(dish_id, 0)
        assert result["success"] is False

    def test_closed_restaurant_rejected(self, make_user, as_user):
        closed = closed_dish_source_id()
        if not closed:
            pytest.skip("no closed restaurant in dataset")
        dish_id, _ = closed
        account = make_user()
        with as_user(account):
            result = add_to_cart(dish_id, 1)
        assert result["success"] is False
        assert result["error"]["code"] == "conflict"
        assert "closed" in result["error"]["message"].lower()

    def test_allergen_conflict_blocked(self, make_user, as_user):
        """A dish declaring a profile allergen cannot be added."""
        from sqlalchemy import func, select

        from app.core.database import SessionLocal
        from app.models.restaurant import Dish, Restaurant

        # find a dish declaring a known allergen at an OPEN restaurant
        session = SessionLocal()
        try:
            dish = session.scalar(
                select(Dish)
                .join(Restaurant, Dish.restaurant_id == Restaurant.id)
                .where(
                    func.jsonb_array_length(Dish.allergens) > 0,
                    Restaurant.is_open.is_(True),
                )
                .order_by(Dish.source_id)
                .limit(1)
            )
            allergen = dish.allergens[0] if dish and dish.allergens else None
            dish_ref = dish.source_id if dish else None
        finally:
            session.close()
        if not dish_ref or not allergen:
            pytest.skip("no allergen-tagged dish found")
        account = make_user(allergens=[allergen])
        with as_user(account):
            result = add_to_cart(dish_ref, 1)
        assert result["success"] is False
        assert result["error"]["code"] == "conflict"
        assert "allergen" in result["error"]["message"].lower()

    def test_diet_conflict_blocked(self, make_user, as_user):
        """A jain user cannot add a non-veg dish."""
        from sqlalchemy import select

        from app.core.database import SessionLocal
        from app.models.restaurant import Dish, Restaurant

        session = SessionLocal()
        try:
            row = session.execute(
                select(Dish.source_id)
                .join(Restaurant, Dish.restaurant_id == Restaurant.id)
                .where(Dish.veg_type == "nonveg", Restaurant.is_open.is_(True))
                .limit(1)
            ).first()
            dish_ref = row[0] if row else None
        finally:
            session.close()
        if not dish_ref:
            pytest.skip("no nonveg dish at open restaurant")
        account = make_user(diet="jain")
        with as_user(account):
            result = add_to_cart(dish_ref, 1)
        assert result["success"] is False
        assert "diet" in result["error"]["message"].lower()

    def test_server_side_pricing(self, make_user, as_user):
        """Cart totals come from DB prices, not client input."""
        account = make_user()
        dish_id, _ = open_dish_source_id()
        with as_user(account):
            result = add_to_cart(dish_id, 1)
        cart = result["data"]
        item = cart["items"][0]
        assert float(item["line_total"]) == \
            float(item["unit_price"]) * item["quantity"]
        assert float(cart["items_subtotal"]) <= float(cart["grand_total"])
