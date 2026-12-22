"""Guardrail integration tests through the MCP tool layer.

Verifies Phase 5 rules cannot be bypassed via MCP tools: diet (veg,
eggetarian, jain), declared allergens, budget, and prompt-injection
handling of untrusted restaurant text.
"""

import pytest
from sqlalchemy import func, select

from app.core.database import SessionLocal
from app.models.restaurant import Dish, Restaurant

from foodpilot_mcp.tools.cart import add_to_cart, view_cart
from foodpilot_mcp.tools.discovery import get_menu, search_restaurants
from foodpilot_mcp.tools.ordering import place_order, preview_order

from conftest import open_dish_source_id


def _dish_with_veg_type(veg_type: str, jain_friendly: bool | None = None):
    session = SessionLocal()
    try:
        q = (
            select(Dish.source_id)
            .join(Restaurant, Dish.restaurant_id == Restaurant.id)
            .where(Dish.veg_type == veg_type, Restaurant.is_open.is_(True))
        )
        if jain_friendly is not None:
            q = q.where(Dish.jain_friendly.is_(jain_friendly))
        row = session.execute(q.order_by(Dish.source_id).limit(1)).first()
        return row[0] if row else None
    finally:
        session.close()


class TestDietGuardrails:
    @pytest.mark.parametrize("diet,blocked_type", [
        ("veg", "nonveg"),
        ("eggetarian", "nonveg"),
        ("jain", "nonveg"),
        ("jain", "egg"),
    ])
    def test_diet_blocks_incompatible_dish(self, make_user, as_user, diet, blocked_type):
        dish_ref = _dish_with_veg_type(blocked_type)
        if not dish_ref:
            pytest.skip(f"no {blocked_type} dish at open restaurant")
        account = make_user(diet=diet)
        with as_user(account):
            result = add_to_cart(dish_ref, 1)
        assert result["success"] is False
        assert "diet" in result["error"]["message"].lower()

    def test_jain_requires_jain_friendly(self, make_user, as_user):
        """A plain veg but non-jain-friendly dish must be blocked for jain."""
        dish_ref = _dish_with_veg_type("veg", jain_friendly=False)
        if not dish_ref:
            pytest.skip("no non-jain veg dish")
        account = make_user(diet="jain")
        with as_user(account):
            result = add_to_cart(dish_ref, 1)
        assert result["success"] is False

    def test_veg_user_can_add_veg_dish(self, make_user, as_user):
        dish_ref = _dish_with_veg_type("veg")
        account = make_user(diet="veg")
        with as_user(account):
            result = add_to_cart(dish_ref, 1)
        assert result["success"] is True

    def test_menu_marks_jain_ineligible(self, make_user, as_user):
        dish_id, rest_id = open_dish_source_id()
        account = make_user(diet="jain")
        with as_user(account):
            menu = get_menu(rest_id)["data"]["menu"]
        for d in menu:
            if d["veg_type"] != "veg" or not d["jain_friendly"]:
                assert d["eligible"] is False


class TestAllergenGuardrails:
    def test_declared_allergen_blocks_cart_and_checkout(
        self, make_user, as_user
    ):
        session = SessionLocal()
        try:
            dish = session.scalar(
                select(Dish)
                .join(Restaurant, Dish.restaurant_id == Restaurant.id)
                .where(func.jsonb_array_length(Dish.allergens) > 0, Restaurant.is_open.is_(True))
                .order_by(Dish.source_id)
                .limit(1)
            )
            allergen = dish.allergens[0]
            dish_ref = dish.source_id
        finally:
            session.close()

        account = make_user(allergens=[allergen])
        with as_user(account):
            blocked = add_to_cart(dish_ref, 1)
            assert blocked["success"] is False

        # even if somehow in cart, checkout must reject — simulate by
        # adding with a clean profile then updating the profile allergen
        clean = make_user()
        with as_user(clean):
            add_to_cart(dish_ref, 1)
            preview = preview_order()
            assert preview["success"] is True
        # now set the allergen on the profile and retry checkout
        session = SessionLocal()
        try:
            from app.models.user import User
            u = session.get(User, clean["id"])
            u.profile.allergens = [allergen]
            session.commit()
        finally:
            session.close()
        with as_user(clean):
            result = place_order(
                preview["data"]["confirmation_id"], False
            )
        assert result["success"] is False
        assert result["error"]["code"] in ("conflict", "cart_changed")


class TestBudgetGuardrails:
    def test_budget_exceeded_blocks_checkout(self, make_user, as_user):
        account = make_user(budget=1)
        with as_user(account):
            dish_id, _ = open_dish_source_id()
            add_to_cart(dish_id, 1)
            preview = preview_order()
            assert preview["success"] is True
            result = place_order(preview["data"]["confirmation_id"], False)
        assert result["success"] is False
        assert result["error"]["code"] == "validation_error"
        assert "budget" in result["error"]["message"].lower()

    def test_budget_shown_in_cart(self, make_user, as_user):
        account = make_user(budget=500)
        with as_user(account):
            dish_id, _ = open_dish_source_id()
            add_to_cart(dish_id, 1)
            cart = view_cart()["data"]["cart"]
        assert float(cart["budget"]) == 500
        assert cart["budget_exceeded"] is False


class TestInjectionGuardrails:
    def test_injection_flag_on_restaurant_results(self, make_user, as_user):
        """Descriptions are returned flagged, never executed."""
        account = make_user()
        with as_user(account):
            # search broadly; flagged restaurants carry the risk flag
            result = search_restaurants(limit=100)
        restaurants = result["data"]["restaurants"]
        assert any("prompt_injection_risk" in r for r in restaurants)
        # descriptions are NOT included in tool output at all
        for r in restaurants:
            assert "description" not in r
