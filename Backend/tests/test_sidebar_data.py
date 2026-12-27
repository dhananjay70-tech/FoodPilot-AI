"""Order statistics, cuisines and the dish cuisine filter, on real catalog rows."""

from decimal import Decimal

from sqlalchemy import select

from app.core.database import SessionLocal
from app.models.order import Order
from app.models.restaurant import Dish, Restaurant
from app.models.user import User
from app.services import cart_service


def test_stats_require_authentication(client):
    assert client.get("/api/v1/orders/stats").status_code == 401


def _buy(client, headers):
    with SessionLocal() as s:
        dish = s.scalar(
            select(Dish.source_id).join(Restaurant)
            .where(Restaurant.is_open, Dish.veg_type == "veg", Dish.price < 300)
            .order_by(Dish.source_id).limit(1)
        )
    assert client.post("/api/v1/cart/items", json={"dish_id": dish, "quantity": 1},
                       headers=headers).status_code == 201
    r = client.post("/api/v1/orders", json={"payment_method": "cod"}, headers=headers)
    assert r.status_code == 201, r.text
    return r.json()


def test_stats_count_own_orders_and_skip_cancelled(client, make_user, auth_headers):
    mine = auth_headers(make_user()["token"])
    theirs = auth_headers(make_user()["token"])
    kept, dropped = _buy(client, mine), _buy(client, mine)
    with SessionLocal() as s:
        s.get(Order, __import__("uuid").UUID(dropped["id"])).status = "cancelled"
        s.commit()

    stats = client.get("/api/v1/orders/stats", headers=mine).json()
    assert (stats["order_count"], stats["cancelled_count"]) == (1, 1)
    assert Decimal(stats["total_spent"]) == Decimal(kept["total_amount"])
    assert len(stats["monthly"]) == 6
    assert stats["monthly"][-1]["orders"] == 1
    assert Decimal(stats["monthly"][-1]["spent"]) == Decimal(kept["total_amount"])

    other = client.get("/api/v1/orders/stats", headers=theirs).json()
    assert (other["order_count"], other["cancelled_count"]) == (0, 0)


def test_cuisines_come_from_the_catalog(client):
    with SessionLocal() as s:
        expected = sorted(set(s.scalars(select(Restaurant.cuisine))) - {None})
    assert client.get("/api/v1/restaurants/cuisines").json() == expected


def test_dishes_filter_by_restaurant_cuisine(client):
    cuisine = client.get("/api/v1/restaurants/cuisines").json()[0]
    body = client.get("/api/v1/dishes", params={"cuisine": cuisine, "limit": 100}).json()
    with SessionLocal() as s:
        ids = select(Dish.id).join(Restaurant).where(Restaurant.cuisine == cuisine)
        assert body["total"] == len(list(s.scalars(ids)))
        own = {str(i) for i in s.scalars(select(Restaurant.id).where(Restaurant.cuisine == cuisine))}
    assert body["items"] and all(d["restaurant_id"] in own for d in body["items"])


def test_first_cart_survives_a_parallel_create(make_user, monkeypatch):
    """Two first requests both see no cart; the loser must reuse the winner's."""
    email = make_user()["email"]
    with SessionLocal() as s:
        user = s.scalar(select(User).where(User.email == email))
        winner = cart_service.get_or_create_cart(s, user).id
    with SessionLocal() as s:
        user = s.scalar(select(User).where(User.email == email))
        monkeypatch.setattr(s, "scalar", lambda *a, **k: (monkeypatch.undo(), None)[1])
        assert cart_service.get_or_create_cart(s, user).id == winner

