"""Tests for cart management endpoints (authenticated, user-scoped)."""

import uuid

import pytest
from sqlalchemy import select

from app.core.database import SessionLocal
from app.models.restaurant import Dish, Restaurant


def _dish_at_restaurant(open_status: bool, exclude_restaurant_id: str | None = None):
    """Return (dish_source_id, restaurant_source_id) for a dish at a restaurant
    with the given is_open flag, optionally excluding one restaurant."""
    s = SessionLocal()
    try:
        q = (
            select(Dish.source_id, Restaurant.source_id)
            .join(Restaurant, Dish.restaurant_id == Restaurant.id)
            .where(Restaurant.is_open.is_(open_status))
            .order_by(Dish.source_id)
        )
        if exclude_restaurant_id:
            q = q.where(Restaurant.source_id != exclude_restaurant_id)
        row = s.execute(q).first()
        return row if row else None
    finally:
        s.close()


@pytest.fixture
def open_dish():
    return _dish_at_restaurant(True)


@pytest.fixture
def second_open_dish(open_dish):
    return _dish_at_restaurant(True, exclude_restaurant_id=open_dish[1])


@pytest.fixture
def closed_dish():
    return _dish_at_restaurant(False)


class TestCartAuth:
    @pytest.mark.parametrize("method,path", [
        ("get", "/api/v1/cart"),
        ("post", "/api/v1/cart/items"),
        ("put", f"/api/v1/cart/items/{uuid.uuid4()}"),
        ("delete", f"/api/v1/cart/items/{uuid.uuid4()}"),
        ("delete", "/api/v1/cart"),
    ])
    def test_requires_auth(self, client, method, path):
        kwargs = {"json": {"dish_id": "D0001", "quantity": 1}} if method == "post" else {}
        if method == "put":
            kwargs["json"] = {"quantity": 1}
        resp = getattr(client, method)(path, **kwargs)
        assert resp.status_code == 401


class TestCartBasics:
    def test_empty_cart(self, client, make_user, auth_headers):
        user = make_user()
        resp = client.get("/api/v1/cart", headers=auth_headers(user["token"]))
        assert resp.status_code == 200
        body = resp.json()
        assert body["items"] == []
        assert body["item_count"] == 0
        assert body["items_subtotal"] == "0"
        assert body["delivery_fee"] == "0"
        assert body["grand_total"] == "0"
        assert body["id"]

    def test_add_dish(self, client, make_user, auth_headers):
        user = make_user()
        resp = client.post("/api/v1/cart/items", headers=auth_headers(user["token"]),
                           json={"dish_id": "D0001", "quantity": 2})
        assert resp.status_code == 201, resp.text
        body = resp.json()
        assert body["item_count"] == 2
        item = body["items"][0]
        assert item["dish_source_id"] == "D0001"
        assert item["dish_name"] == "Mysore Masala Dosa"
        assert item["quantity"] == 2
        assert item["unit_price"] == "343.00"
        assert item["line_total"] == "686.00"
        assert item["restaurant_name"] == "Chaat Hub 1"
        assert body["items_subtotal"] == "686.00"
        assert body["delivery_fee"] == "40.0"
        assert float(body["grand_total"]) == 726.0
        assert len(body["restaurant_subtotals"]) == 1

    def test_add_duplicate_increments_quantity(self, client, make_user, auth_headers):
        user = make_user()
        h = auth_headers(user["token"])
        client.post("/api/v1/cart/items", headers=h, json={"dish_id": "D0001", "quantity": 1})
        resp = client.post("/api/v1/cart/items", headers=h,
                           json={"dish_id": "D0001", "quantity": 3})
        body = resp.json()
        assert body["item_count"] == 4
        assert len(body["items"]) == 1
        assert body["items"][0]["quantity"] == 4

    def test_add_by_uuid(self, client, make_user, auth_headers):
        user = make_user()
        # get dish uuid via detail endpoint
        detail = client.get("/api/v1/dishes/D0001").json()
        resp = client.post("/api/v1/cart/items", headers=auth_headers(user["token"]),
                           json={"dish_id": detail["id"], "quantity": 1})
        assert resp.status_code == 201

    def test_add_invalid_dish(self, client, make_user, auth_headers):
        user = make_user()
        resp = client.post("/api/v1/cart/items", headers=auth_headers(user["token"]),
                           json={"dish_id": "D9999", "quantity": 1})
        assert resp.status_code == 404

    @pytest.mark.parametrize("qty", [0, -1, 100])
    def test_add_invalid_quantity(self, client, make_user, auth_headers, qty):
        user = make_user()
        resp = client.post("/api/v1/cart/items", headers=auth_headers(user["token"]),
                           json={"dish_id": "D0001", "quantity": qty})
        assert resp.status_code == 422

    def test_add_closed_restaurant_rejected(self, client, make_user, auth_headers, closed_dish):
        user = make_user()
        dish_id, rest_id = closed_dish
        resp = client.post("/api/v1/cart/items", headers=auth_headers(user["token"]),
                           json={"dish_id": dish_id, "quantity": 1})
        assert resp.status_code == 409
        assert "closed" in resp.json()["detail"].lower()

    def test_multi_restaurant_cart(self, client, make_user, auth_headers, open_dish, second_open_dish):
        user = make_user()
        h = auth_headers(user["token"])
        d1, r1 = open_dish
        d2, r2 = second_open_dish
        assert r1 != r2
        client.post("/api/v1/cart/items", headers=h, json={"dish_id": d1, "quantity": 1})
        client.post("/api/v1/cart/items", headers=h, json={"dish_id": d2, "quantity": 2})
        resp = client.get("/api/v1/cart", headers=h)
        body = resp.json()
        assert len(body["restaurant_subtotals"]) == 2
        assert body["item_count"] == 3
        # grand total = sum of line totals + fee
        line_sum = sum(float(i["line_total"]) for i in body["items"])
        assert float(body["items_subtotal"]) == pytest.approx(line_sum)
        assert float(body["grand_total"]) == pytest.approx(line_sum + 40.0)


class TestCartUpdateRemove:
    def _add_and_get_item(self, client, token):
        client.post("/api/v1/cart/items", headers={"Authorization": f"Bearer {token}"},
                    json={"dish_id": "D0001", "quantity": 1})
        cart = client.get("/api/v1/cart",
                          headers={"Authorization": f"Bearer {token}"}).json()
        return cart["items"][0]["id"]

    def test_update_quantity(self, client, make_user, auth_headers):
        user = make_user()
        h = auth_headers(user["token"])
        item_id = self._add_and_get_item(client, user["token"])
        resp = client.put(f"/api/v1/cart/items/{item_id}", headers=h,
                          json={"quantity": 5})
        assert resp.status_code == 200
        assert resp.json()["items"][0]["quantity"] == 5
        assert resp.json()["items"][0]["line_total"] == "1715.00"

    def test_update_quantity_zero_rejected(self, client, make_user, auth_headers):
        user = make_user()
        h = auth_headers(user["token"])
        item_id = self._add_and_get_item(client, user["token"])
        assert client.put(f"/api/v1/cart/items/{item_id}", headers=h,
                          json={"quantity": 0}).status_code == 422

    def test_update_nonexistent_item(self, client, make_user, auth_headers):
        user = make_user()
        resp = client.put(f"/api/v1/cart/items/{uuid.uuid4()}",
                          headers=auth_headers(user["token"]), json={"quantity": 1})
        assert resp.status_code == 404

    def test_cross_user_item_access_denied(self, client, make_user, auth_headers):
        user_a = make_user()
        user_b = make_user()
        item_id = self._add_and_get_item(client, user_a["token"])
        h_b = auth_headers(user_b["token"])
        # B cannot see A's cart
        cart_b = client.get("/api/v1/cart", headers=h_b).json()
        assert cart_b["items"] == []
        # B cannot update/delete A's item
        assert client.put(f"/api/v1/cart/items/{item_id}", headers=h_b,
                          json={"quantity": 9}).status_code == 404
        assert client.delete(f"/api/v1/cart/items/{item_id}", headers=h_b).status_code == 404
        # A's item untouched
        cart_a = client.get("/api/v1/cart", headers=auth_headers(user_a["token"])).json()
        assert cart_a["items"][0]["quantity"] == 1

    def test_remove_item(self, client, make_user, auth_headers):
        user = make_user()
        h = auth_headers(user["token"])
        item_id = self._add_and_get_item(client, user["token"])
        resp = client.delete(f"/api/v1/cart/items/{item_id}", headers=h)
        assert resp.status_code == 200
        assert resp.json()["items"] == []
        assert resp.json()["grand_total"] == "0"

    def test_clear_cart(self, client, make_user, auth_headers):
        user = make_user()
        h = auth_headers(user["token"])
        client.post("/api/v1/cart/items", headers=h, json={"dish_id": "D0001", "quantity": 1})
        client.post("/api/v1/cart/items", headers=h, json={"dish_id": "D0002", "quantity": 2})
        resp = client.delete("/api/v1/cart", headers=h)
        assert resp.status_code == 200
        assert resp.json()["items"] == []
        assert resp.json()["item_count"] == 0

    def test_clear_only_own_cart(self, client, make_user, auth_headers):
        user_a = make_user()
        user_b = make_user()
        client.post("/api/v1/cart/items", headers=auth_headers(user_a["token"]),
                    json={"dish_id": "D0001", "quantity": 1})
        client.delete("/api/v1/cart", headers=auth_headers(user_b["token"]))
        cart_a = client.get("/api/v1/cart", headers=auth_headers(user_a["token"])).json()
        assert cart_a["item_count"] == 1
