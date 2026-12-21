"""Tests for restaurant and dish discovery endpoints (public APIs)."""

import pytest

from app.core.database import SessionLocal
from app.models.restaurant import Dish, Restaurant


def _first_open_restaurant():
    s = SessionLocal()
    try:
        return s.query(Restaurant).filter(Restaurant.is_open.is_(True)).first()
    finally:
        s.close()


class TestRestaurantList:
    def test_list_returns_paginated_results(self, client):
        resp = client.get("/api/v1/restaurants", params={"limit": 5})
        assert resp.status_code == 200
        body = resp.json()
        assert len(body["items"]) == 5
        assert body["total"] == 120
        assert body["limit"] == 5
        assert body["offset"] == 0
        item = body["items"][0]
        for field in ("id", "source_id", "name", "city", "cuisine", "is_open",
                      "price_band", "dish_count"):
            assert field in item

    def test_pagination_offset(self, client):
        r1 = client.get("/api/v1/restaurants", params={"limit": 10, "offset": 0}).json()
        r2 = client.get("/api/v1/restaurants", params={"limit": 10, "offset": 10}).json()
        ids1 = {i["id"] for i in r1["items"]}
        ids2 = {i["id"] for i in r2["items"]}
        assert not ids1 & ids2

    def test_search_by_name(self, client):
        resp = client.get("/api/v1/restaurants", params={"q": "Chaat Hub"})
        assert resp.status_code == 200
        body = resp.json()
        assert body["total"] >= 1
        assert all("chaat hub" in i["name"].lower() for i in body["items"])

    def test_search_by_city_and_cuisine(self, client):
        resp = client.get("/api/v1/restaurants",
                          params={"city": "Mumbai", "cuisine": "Biryani"})
        body = resp.json()
        assert body["total"] >= 1
        for i in body["items"]:
            assert "mumbai" in i["city"].lower()
            assert "biryani" in i["cuisine"].lower()

    def test_filter_price_band_and_rating(self, client):
        resp = client.get("/api/v1/restaurants",
                          params={"price_band": 1, "min_rating": 4.0})
        body = resp.json()
        for i in body["items"]:
            assert i["price_band"] == 1
            assert float(i["rating"]) >= 4.0

    def test_filter_closed_restaurants(self, client):
        resp = client.get("/api/v1/restaurants", params={"is_open": "false"})
        body = resp.json()
        assert body["total"] == 9
        assert all(i["is_open"] is False for i in body["items"])

    def test_veg_only_filter(self, client):
        resp = client.get("/api/v1/restaurants", params={"veg_only": "true"})
        body = resp.json()
        assert body["total"] >= 1

    def test_sort_by_rating_desc(self, client):
        resp = client.get("/api/v1/restaurants",
                          params={"sort": "rating", "limit": 10}).json()
        ratings = [float(i["rating"]) for i in resp["items"] if i["rating"]]
        assert ratings == sorted(ratings, reverse=True)

    def test_sort_by_price_band(self, client):
        resp = client.get("/api/v1/restaurants",
                          params={"sort": "price_band", "limit": 100}).json()
        bands = [i["price_band"] for i in resp["items"] if i["price_band"]]
        assert bands == sorted(bands)

    @pytest.mark.parametrize("params", [
        {"sort": "bogus"},
        {"price_band": 9},
        {"min_rating": 6},
        {"limit": 0},
        {"limit": 101},
        {"offset": -1},
    ])
    def test_invalid_params_rejected(self, client, params):
        assert client.get("/api/v1/restaurants", params=params).status_code == 422


class TestRestaurantDetail:
    def test_detail_by_source_id(self, client):
        resp = client.get("/api/v1/restaurants/R001")
        assert resp.status_code == 200
        body = resp.json()
        assert body["source_id"] == "R001"
        assert body["name"] == "Chaat Hub 1"
        assert body["dish_count"] == 25

    def test_detail_by_uuid(self, client):
        r = _first_open_restaurant()
        resp = client.get(f"/api/v1/restaurants/{r.id}")
        assert resp.status_code == 200
        assert resp.json()["source_id"] == r.source_id

    def test_detail_not_found(self, client):
        assert client.get("/api/v1/restaurants/R999").status_code == 404
        assert client.get("/api/v1/restaurants/not-a-uuid").status_code == 404


class TestRestaurantDishes:
    def test_menu_returns_25_dishes(self, client):
        resp = client.get("/api/v1/restaurants/R001/dishes")
        assert resp.status_code == 200
        body = resp.json()
        assert body["total"] == 25
        assert len(body["items"]) == 25
        assert all(i["restaurant_id"] for i in body["items"])

    def test_menu_dish_filters(self, client):
        resp = client.get("/api/v1/restaurants/R001/dishes",
                          params={"veg_type": "veg", "max_spice": 2})
        body = resp.json()
        for d in body["items"]:
            assert d["veg_type"] == "veg"
            assert d["spice_level"] <= 2

    def test_menu_pagination(self, client):
        r1 = client.get("/api/v1/restaurants/R001/dishes",
                        params={"limit": 10, "offset": 0}).json()
        r2 = client.get("/api/v1/restaurants/R001/dishes",
                        params={"limit": 10, "offset": 10}).json()
        assert not {i["id"] for i in r1["items"]} & {i["id"] for i in r2["items"]}

    def test_menu_restaurant_not_found(self, client):
        assert client.get("/api/v1/restaurants/R999/dishes").status_code == 404

    def test_menu_invalid_veg_type(self, client):
        resp = client.get("/api/v1/restaurants/R001/dishes",
                          params={"veg_type": "vegan"})
        assert resp.status_code == 422


class TestDishList:
    def test_list_all_dishes_paginated(self, client):
        resp = client.get("/api/v1/dishes", params={"limit": 5})
        assert resp.status_code == 200
        body = resp.json()
        assert body["total"] == 3000
        assert len(body["items"]) == 5

    def test_filter_veg_type(self, client):
        resp = client.get("/api/v1/dishes", params={"veg_type": "nonveg", "limit": 50})
        body = resp.json()
        assert all(d["veg_type"] == "nonveg" for d in body["items"])

    def test_filter_spice_range(self, client):
        resp = client.get("/api/v1/dishes",
                          params={"min_spice": 4, "max_spice": 5, "limit": 50})
        body = resp.json()
        for d in body["items"]:
            assert 4 <= d["spice_level"] <= 5

    def test_filter_price_range(self, client):
        resp = client.get("/api/v1/dishes",
                          params={"min_price": 100, "max_price": 200, "limit": 50})
        body = resp.json()
        for d in body["items"]:
            assert 100 <= float(d["price"]) <= 200

    def test_search_by_name(self, client):
        resp = client.get("/api/v1/dishes", params={"q": "masala dosa", "limit": 50})
        body = resp.json()
        assert body["total"] >= 1
        assert all("masala dosa" in d["name"].lower() for d in body["items"])

    def test_filter_by_restaurant_source_id(self, client):
        resp = client.get("/api/v1/dishes", params={"restaurant_id": "R001"})
        body = resp.json()
        assert body["total"] == 25

    def test_jain_only_filter(self, client):
        resp = client.get("/api/v1/dishes", params={"jain_only": "true", "limit": 50})
        body = resp.json()
        assert all(d["jain_friendly"] is True for d in body["items"])
        assert body["total"] > 0

    def test_open_only_excludes_closed_restaurants(self, client):
        resp = client.get("/api/v1/dishes", params={"open_only": "true", "limit": 100})
        body = resp.json()
        assert body["total"] < 3000  # closed restaurants' dishes excluded
        assert all(d["restaurant_is_open"] is True for d in body["items"])

    def test_sort_by_price(self, client):
        resp = client.get("/api/v1/dishes",
                          params={"sort": "price", "limit": 50}).json()
        prices = [float(d["price"]) for d in resp["items"]]
        assert prices == sorted(prices)

    @pytest.mark.parametrize("params", [
        {"veg_type": "vegan"},
        {"min_spice": 6},
        {"sort": "bogus"},
        {"restaurant_id": "R999"},
    ])
    def test_invalid_params_rejected(self, client, params):
        assert client.get("/api/v1/dishes", params=params).status_code in (404, 422)


class TestDishDetail:
    def test_detail_by_source_id(self, client):
        resp = client.get("/api/v1/dishes/D0001")
        assert resp.status_code == 200
        body = resp.json()
        assert body["source_id"] == "D0001"
        assert body["name"] == "Mysore Masala Dosa"
        assert body["restaurant_is_open"] is True

    def test_detail_by_uuid(self, client):
        s = SessionLocal()
        try:
            dish = s.query(Dish).first()
            did = dish.id
        finally:
            s.close()
        resp = client.get(f"/api/v1/dishes/{did}")
        assert resp.status_code == 200

    def test_detail_not_found(self, client):
        assert client.get("/api/v1/dishes/D9999").status_code == 404


class TestDietAwareFiltering:
    """Diet query param + profile diet personalization."""

    def test_explicit_diet_veg(self, client):
        resp = client.get("/api/v1/dishes", params={"diet": "veg", "limit": 50})
        assert all(d["veg_type"] == "veg" for d in resp.json()["items"])

    def test_explicit_diet_eggetarian(self, client):
        resp = client.get("/api/v1/dishes", params={"diet": "eggetarian", "limit": 50})
        assert all(d["veg_type"] in ("veg", "egg") for d in resp.json()["items"])

    def test_explicit_diet_jain_requires_jain_friendly(self, client):
        resp = client.get("/api/v1/dishes", params={"diet": "jain", "limit": 100})
        body = resp.json()
        assert body["total"] > 0
        for d in body["items"]:
            assert d["veg_type"] == "veg"
            assert d["jain_friendly"] is True

    def test_explicit_diet_nonveg_no_restriction(self, client):
        resp = client.get("/api/v1/dishes", params={"diet": "nonveg", "limit": 10})
        assert resp.status_code == 200
        assert resp.json()["total"] == 3000

    def test_invalid_diet_rejected(self, client):
        assert client.get("/api/v1/dishes", params={"diet": "vegan"}).status_code == 422

    def test_profile_diet_used_when_authenticated(self, client, make_user, auth_headers):
        user = make_user()
        # set diet=jain on profile
        client.put("/api/v1/profile", headers=auth_headers(user["token"]),
                   json={"diet": "jain"})
        resp = client.get("/api/v1/dishes", params={"limit": 50},
                          headers=auth_headers(user["token"]))
        body = resp.json()
        for d in body["items"]:
            assert d["veg_type"] == "veg" and d["jain_friendly"] is True

    def test_explicit_diet_overrides_profile(self, client, make_user, auth_headers):
        user = make_user()
        client.put("/api/v1/profile", headers=auth_headers(user["token"]),
                   json={"diet": "jain"})
        resp = client.get("/api/v1/dishes", params={"diet": "nonveg", "limit": 5},
                          headers=auth_headers(user["token"]))
        assert resp.status_code == 200
        assert resp.json()["total"] == 3000
