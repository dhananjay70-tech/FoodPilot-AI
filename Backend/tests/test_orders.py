"""Tests for checkout and order management endpoints."""

import uuid

import pytest
from sqlalchemy import select

from app.core.database import SessionLocal
from app.models.cart import Cart, CartItem
from app.models.restaurant import Dish, Restaurant


def _add_dish(client, token, dish_id="D0001", quantity=1):
    return client.post(
        "/api/v1/cart/items",
        headers={"Authorization": f"Bearer {token}"},
        json={"dish_id": dish_id, "quantity": quantity},
    )


def _closed_restaurant_dish_id():
    """source_id of a dish belonging to a closed restaurant."""
    s = SessionLocal()
    try:
        row = s.execute(
            select(Dish.source_id)
            .join(Restaurant, Dish.restaurant_id == Restaurant.id)
            .where(Restaurant.is_open.is_(False))
            .order_by(Dish.source_id)
            .limit(1)
        ).first()
        return row[0] if row else None
    finally:
        s.close()


def _dish_price(source_id: str) -> float:
    s = SessionLocal()
    try:
        return float(s.scalar(select(Dish.price).where(Dish.source_id == source_id)))
    finally:
        s.close()


class TestCheckout:
    def test_empty_cart_rejected(self, client, make_user, auth_headers):
        user = make_user()
        resp = client.post("/api/v1/orders", headers=auth_headers(user["token"]))
        assert resp.status_code == 409
        assert "empty" in resp.json()["detail"].lower()

    def test_checkout_requires_auth(self, client):
        assert client.post("/api/v1/orders").status_code == 401

    def test_successful_checkout(self, client, make_user, auth_headers):
        user = make_user()
        h = auth_headers(user["token"])
        _add_dish(client, user["token"], "D0001", 2)
        _add_dish(client, user["token"], "D0002", 1)

        price1 = _dish_price("D0001")
        price2 = _dish_price("D0002")
        expected_subtotal = price1 * 2 + price2
        expected_total = expected_subtotal + 40.0

        resp = client.post("/api/v1/orders", headers=h)
        assert resp.status_code == 201, resp.text
        order = resp.json()
        assert order["status"] == "placed"
        assert order["id"]
        assert float(order["items_subtotal"]) == pytest.approx(expected_subtotal)
        assert float(order["delivery_fee"]) == 40.0
        assert float(order["total_amount"]) == pytest.approx(expected_total)
        assert order["item_count"] == 3
        assert len(order["items"]) == 2

        # price snapshots stored on order items
        item1 = next(i for i in order["items"] if i["dish_name"] == "Mysore Masala Dosa")
        assert float(item1["unit_price"]) == price1
        assert item1["quantity"] == 2
        assert float(item1["line_total"]) == pytest.approx(price1 * 2)
        assert item1["restaurant_name"] == "Chaat Hub 1"

        # cart cleared after successful checkout
        cart = client.get("/api/v1/cart", headers=h).json()
        assert cart["items"] == []
        assert cart["item_count"] == 0

    def test_duplicate_checkout_sees_empty_cart(self, client, make_user, auth_headers):
        user = make_user()
        h = auth_headers(user["token"])
        _add_dish(client, user["token"], "D0001", 1)
        r1 = client.post("/api/v1/orders", headers=h)
        assert r1.status_code == 201
        r2 = client.post("/api/v1/orders", headers=h)
        assert r2.status_code == 409  # cart now empty -> no duplicate order
        # exactly one order exists
        orders = client.get("/api/v1/orders", headers=h).json()
        assert orders["total"] == 1

    def test_checkout_closed_restaurant_rolls_back(self, client, make_user, auth_headers):
        """Inject a cart item for a closed-restaurant dish directly (bypassing
        add_item validation), then verify checkout rejects AND cart is preserved."""
        user = make_user()
        h = auth_headers(user["token"])
        dish_source = _closed_restaurant_dish_id()
        assert dish_source, "expected at least one closed restaurant dish"

        s = SessionLocal()
        try:
            cart = s.scalar(select(Cart).where(Cart.user_id == user["id"]))
            if cart is None:
                cart = Cart(user_id=user["id"])
                s.add(cart)
                s.flush()
            dish = s.scalar(select(Dish).where(Dish.source_id == dish_source))
            s.add(CartItem(cart_id=cart.id, dish_id=dish.id, quantity=1))
            s.commit()
        finally:
            s.close()

        resp = client.post("/api/v1/orders", headers=h)
        assert resp.status_code == 409
        assert "closed" in resp.json()["detail"].lower()

        # rollback: no order created, cart item preserved
        orders = client.get("/api/v1/orders", headers=h).json()
        assert orders["total"] == 0
        cart = client.get("/api/v1/cart", headers=h).json()
        assert cart["item_count"] == 1

        # cleanup the injected cart row happens via user cascade in fixture

    def test_multi_restaurant_order(self, client, make_user, auth_headers):
        """Order spanning two restaurants groups subtotals correctly."""
        user = make_user()
        h = auth_headers(user["token"])
        s = SessionLocal()
        try:
            rows = s.execute(
                select(Dish.source_id, Restaurant.source_id)
                .join(Restaurant, Dish.restaurant_id == Restaurant.id)
                .where(Restaurant.is_open.is_(True))
                .order_by(Dish.source_id)
                .limit(60)
            ).all()
            # pick first dish of two distinct restaurants
            seen, picks = set(), []
            for d_id, r_id in rows:
                if r_id not in seen:
                    seen.add(r_id)
                    picks.append(d_id)
                if len(picks) == 2:
                    break
        finally:
            s.close()
        assert len(picks) == 2
        for d in picks:
            _add_dish(client, user["token"], d, 1)

        resp = client.post("/api/v1/orders", headers=h)
        assert resp.status_code == 201, resp.text
        order = resp.json()
        assert len(order["restaurant_subtotals"]) == 2
        assert order["item_count"] == 2


class TestOrderRetrieval:
    def test_order_history_and_detail(self, client, make_user, auth_headers):
        user = make_user()
        h = auth_headers(user["token"])
        _add_dish(client, user["token"], "D0001", 1)
        order = client.post("/api/v1/orders", headers=h).json()

        listing = client.get("/api/v1/orders", headers=h).json()
        assert listing["total"] == 1
        assert listing["items"][0]["id"] == order["id"]

        detail = client.get(f"/api/v1/orders/{order['id']}", headers=h)
        assert detail.status_code == 200
        assert detail.json()["status"] == "placed"
        assert detail.json()["created_at"]

    def test_cross_user_order_access_denied(self, client, make_user, auth_headers):
        user_a = make_user()
        user_b = make_user()
        _add_dish(client, user_a["token"], "D0001", 1)
        order = client.post("/api/v1/orders",
                            headers=auth_headers(user_a["token"])).json()

        # B cannot see A's order in list or detail
        listing_b = client.get("/api/v1/orders", headers=auth_headers(user_b["token"])).json()
        assert listing_b["total"] == 0
        detail = client.get(f"/api/v1/orders/{order['id']}",
                            headers=auth_headers(user_b["token"]))
        assert detail.status_code == 404
        # nonexistent order also 404
        assert client.get(f"/api/v1/orders/{uuid.uuid4()}",
                          headers=auth_headers(user_a["token"])).status_code == 404

    def test_order_history_pagination(self, client, make_user, auth_headers):
        user = make_user()
        h = auth_headers(user["token"])
        for _ in range(3):
            _add_dish(client, user["token"], "D0001", 1)
            assert client.post("/api/v1/orders", headers=h).status_code == 201
        page = client.get("/api/v1/orders", params={"limit": 2, "offset": 0},
                          headers=h).json()
        assert page["total"] == 3
        assert len(page["items"]) == 2

    def test_list_requires_auth(self, client):
        assert client.get("/api/v1/orders").status_code == 401
        assert client.get(f"/api/v1/orders/{uuid.uuid4()}").status_code == 401
