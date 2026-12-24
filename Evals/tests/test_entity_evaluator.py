"""Baseline interpreter entity-extraction tests (offline)."""

from Evals.interpreters.baseline import interpret


class TestEntities:
    def test_budget_extraction(self):
        r = interpret("find food under 500")
        assert r.entities["budget"] == 500.0

    def test_rupee_budget(self):
        r = interpret("jain lunch under ₹350")
        assert r.entities["budget"] == 350.0

    def test_diet_extraction(self):
        assert interpret("vegetarian dinner").entities["diet"] == "veg"
        assert interpret("jain food").entities["diet"] == "jain"
        assert interpret("eggetarian option").entities["diet"] == "eggetarian"

    def test_allergen_extraction(self):
        r = interpret("chinese food, allergic to soy and peanuts")
        assert set(r.entities["allergens"]) == {"soy", "peanut"}

    def test_city_extraction(self):
        assert interpret("food in Delhi").entities["city"] == "Delhi"
        assert interpret("bangalore restaurants").entities["city"] == "Bengaluru"

    def test_no_invented_entities(self):
        """Missing info must not be hallucinated."""
        r = interpret("something nice")
        assert "city" not in r.entities
        assert "budget" not in r.entities
        assert "diet" not in r.entities


class TestIntents:
    def test_cancel(self):
        assert interpret("cancel my order").intent == "cancel_order"

    def test_track(self):
        assert interpret("where is my order").intent == "track_order"

    def test_menu(self):
        assert interpret("show me the menu at R001").intent == "view_menu"

    def test_cart(self):
        assert interpret("add dosa to my cart").intent == "manage_cart"

    def test_preview(self):
        assert interpret("what is my order total").intent == "preview_order"

    def test_search(self):
        assert interpret("find chinese food").intent == "search_food"

    def test_vague_needs_clarification(self):
        assert interpret("something nice").clarifying_needed is True
        assert interpret("make it two").clarifying_needed is True

    def test_order_food_detected(self):
        assert interpret("chicken biryani for two").intent == "order_food"
        assert interpret("order 10 paneer biryanis").intent == "order_food"

    def test_multi_turn_context(self):
        """Follow-up keeps working via history param."""
        first = interpret("I want vegetarian food")
        assert first.entities["diet"] == "veg"
        second = interpret("find something under 400", history=["veg request"])
        assert second.entities["budget"] == 400.0
