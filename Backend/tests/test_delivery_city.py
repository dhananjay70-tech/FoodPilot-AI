"""The saved delivery city limits what can be ordered, for every city."""

import pytest
from sqlalchemy import select

from app.core.database import SessionLocal
from app.models.restaurant import Dish, Restaurant

@pytest.fixture(scope="module")
def dish_in():
    """One dish of an open restaurant in each city."""
    with SessionLocal() as session:
        rows = session.execute(
            select(Restaurant.city, Dish.source_id)
            .join(Dish, Dish.restaurant_id == Restaurant.id)
            .where(Restaurant.is_open.is_(True))
            .distinct(Restaurant.city)
            .order_by(Restaurant.city, Dish.source_id)
        ).all()
    return {r.city: r for r in rows}


@pytest.fixture
def customer(client, make_user, auth_headers):
    return auth_headers(make_user()["token"])


def _save(client, head, **profile):
    return client.put("/api/v1/profile", headers=head, json=profile)


def _add(client, head, dish):
    return client.post("/api/v1/cart/items", headers=head,
                       json={"dish_id": dish.source_id, "quantity": 1})


def test_each_city_can_be_saved_and_ordered_from(client, customer, dish_in):
    cities = [c["city"] for c in client.get("/api/v1/location/cities").json()]
    assert cities == sorted(dish_in)

    for i, city in enumerate(cities):
        here, elsewhere = dish_in[city], dish_in[cities[(i + 1) % len(cities)]]
        saved = _save(client, customer, city=city)
        assert (saved.status_code, saved.json()["city"]) == (200, city), saved.text
        me = client.get("/api/v1/auth/me", headers=customer).json()
        assert me["profile"]["city"] == city  # what the app reads after a refresh

        listed = client.get("/api/v1/restaurants", params={"city": city, "limit": 100}).json()
        assert listed["total"] > 0 and {r["city"] for r in listed["items"]} == {city}

        added = _add(client, customer, here)
        assert added.status_code < 300, added.text
        assert added.json()["delivery_error"] is None

        refused = _add(client, customer, elsewhere)
        assert refused.status_code == 409, refused.text
        assert f"does not deliver to {city}" in refused.json()["detail"]
        client.delete("/api/v1/cart", headers=customer)


def test_changing_city_stops_the_old_cart_and_reorder(client, customer, dish_in):
    _save(client, customer, city="Bengaluru")
    assert _add(client, customer, dish_in["Bengaluru"]).status_code < 300

    _save(client, customer, city="Pune")
    assert "Pune" in client.get("/api/v1/cart", headers=customer).json()["delivery_error"]
    refused = client.post("/api/v1/orders", headers=customer)
    assert refused.status_code == 409 and "Pune" in refused.json()["detail"]

    _save(client, customer, city="Bengaluru")
    order = client.post("/api/v1/orders", headers=customer)
    assert order.status_code == 201, order.text

    _save(client, customer, city="Pune")
    again = client.post(f"/api/v1/orders/{order.json()['id']}/reorder", headers=customer).json()
    assert again["added"] == [] and "Pune" in again["skipped"][0]["reason"]
