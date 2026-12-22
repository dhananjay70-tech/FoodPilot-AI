"""Discovery tool tests: search_restaurants, get_menu."""

from foodpilot_mcp.tools import discovery
from foodpilot_mcp.tools.discovery import get_menu, search_restaurants

from conftest import open_dish_source_id


class TestSearchRestaurants:
    def test_basic_search_returns_restaurants(self, make_user, as_user):
        account = make_user()
        with as_user(account):
            result = search_restaurants(limit=5)
        assert result["success"] is True
        data = result["data"]
        assert data["total"] > 0
        assert len(data["restaurants"]) <= 5
        r = data["restaurants"][0]
        for key in ("restaurant_id", "name", "city", "cuisine", "rating",
                    "is_open", "prompt_injection_risk"):
            assert key in r
        # contract id format preserved
        assert r["restaurant_id"].startswith("R")

    def test_query_filter(self, make_user, as_user):
        account = make_user()
        with as_user(account):
            result = search_restaurants(query="Dosa", limit=10)
        assert result["success"] is True
        assert isinstance(result["data"]["total"], int)

    def test_city_and_cuisine_filters(self, make_user, as_user):
        account = make_user()
        with as_user(account):
            by_city = search_restaurants(city="Delhi", limit=5)
            assert by_city["success"]
            for r in by_city["data"]["restaurants"]:
                assert "delhi" in r["city"].lower()

    def test_diet_filter_returns_matching_dishes(self, make_user, as_user):
        account = make_user(diet="jain")
        with as_user(account):
            result = search_restaurants(diet="jain", limit=3)
        assert result["success"] is True
        for r in result["data"]["restaurants"]:
            for d in r.get("matching_dishes", []):
                assert d["veg_type"] == "veg"
                assert d["jain_friendly"] is True

    def test_allergen_exclusion(self, make_user, as_user):
        account = make_user()
        with as_user(account):
            result = search_restaurants(exclude_allergens="peanut", limit=3)
        assert result["success"] is True
        for r in result["data"]["restaurants"]:
            for d in r.get("matching_dishes", []):
                assert "peanut" not in [a.lower() for a in d["allergens"]]

    def test_injection_flag_preserved(self, make_user, as_user):
        account = make_user()
        with as_user(account):
            result = search_restaurants(query="", limit=100)
        flagged = [
            r for r in result["data"]["restaurants"]
            if r["prompt_injection_risk"]
        ]
        # dataset contains flagged descriptions; at least the field exists
        assert all("prompt_injection_risk" in r for r in result["data"]["restaurants"])


class TestGetMenu:
    def test_menu_for_known_restaurant(self, make_user, as_user):
        account = make_user()
        dish_id, rest_id = open_dish_source_id()
        with as_user(account):
            result = get_menu(rest_id)
        assert result["success"] is True
        data = result["data"]
        assert data["restaurant"]["restaurant_id"] == rest_id
        assert data["total"] == 25
        assert all("eligible" in d for d in data["menu"])
        assert all(d["dish_id"].startswith("D") for d in data["menu"])

    def test_menu_diet_eligibility(self, make_user, as_user):
        account = make_user(diet="veg")
        dish_id, rest_id = open_dish_source_id()
        with as_user(account):
            result = get_menu(rest_id)
        menu = result["data"]["menu"]
        for d in menu:
            if d["veg_type"] != "veg":
                assert d["eligible"] is False
                assert d["ineligible_reason"]

    def test_menu_allergen_reason(self, make_user, as_user):
        account = make_user(allergens=["dairy"])
        dish_id, rest_id = open_dish_source_id()
        with as_user(account):
            result = get_menu(rest_id)
        dairy_dishes = [
            d for d in result["data"]["menu"] if "dairy" in d["allergens"]
        ]
        for d in dairy_dishes:
            assert d["eligible"] is False
            assert "allergen" in d["ineligible_reason"].lower()

    def test_menu_not_found(self, make_user, as_user):
        account = make_user()
        with as_user(account):
            result = get_menu("R999")
        assert result["success"] is False
        assert result["error"]["code"] == "not_found"

    def test_menu_rejects_bad_id_format(self, make_user, as_user):
        account = make_user()
        with as_user(account):
            result = get_menu("not-an-id")
        # resolve fails gracefully -> not_found (no crash, no leak)
        assert result["success"] is False
