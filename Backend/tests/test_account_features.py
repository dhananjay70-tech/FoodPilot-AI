"""Favorites, saved addresses and reorder: real database, per-user isolation."""

import uuid

import pytest
from sqlalchemy import select

from app.core.database import SessionLocal
from app.models.restaurant import Dish, Restaurant


@pytest.fixture(scope="module")
def dishes():
    """Two dishes from open restaurants, without declared allergens."""
    with SessionLocal() as s:
        rows = s.execute(
            select(Dish.source_id, Restaurant.source_id, Dish.price)
            .join(Restaurant)
            .where(Restaurant.is_open, Dish.price < 300, Dish.veg_type == "veg")
            .order_by(Dish.source_id).limit(2)
        ).all()
    return [{"dish": d, "restaurant": r, "price": p} for d, r, p in rows]


@pytest.fixture
def users(make_user, auth_headers):
    return auth_headers(make_user()["token"]), auth_headers(make_user()["token"])


@pytest.mark.parametrize("method,path", [
    ("get", "/api/v1/favorites"), ("put", "/api/v1/favorites/dishes/D0001"),
    ("get", "/api/v1/addresses"), ("post", "/api/v1/addresses"),
    ("delete", f"/api/v1/addresses/{uuid.uuid4()}"),
    ("post", f"/api/v1/orders/{uuid.uuid4()}/reorder"),
])
def test_requires_authentication(client, method, path):
    assert getattr(client, method)(path).status_code == 401


def test_favorites_are_idempotent_and_private(client, users, dishes):
    mine, theirs = users
    d, r = dishes[0]["dish"], dishes[0]["restaurant"]
    for _ in range(2):
        assert client.put(f"/api/v1/favorites/dishes/{d}", headers=mine).status_code == 204
        assert client.put(f"/api/v1/favorites/restaurants/{r}", headers=mine).status_code == 204
    saved = client.get("/api/v1/favorites", headers=mine).json()
    assert [x["source_id"] for x in saved["dishes"]] == [d]
    assert [x["source_id"] for x in saved["restaurants"]] == [r]
    assert saved["dishes"][0]["restaurant_name"]
    assert client.get("/api/v1/favorites", headers=theirs).json() == {"restaurants": [], "dishes": []}
    # another user's delete only touches their own list
    client.delete(f"/api/v1/favorites/dishes/{d}", headers=theirs)
    assert len(client.get("/api/v1/favorites", headers=mine).json()["dishes"]) == 1
    for _ in range(2):
        assert client.delete(f"/api/v1/favorites/dishes/{d}", headers=mine).status_code == 204
    assert client.get("/api/v1/favorites", headers=mine).json()["dishes"] == []


def test_unknown_favorite_is_404(client, users):
    assert client.put("/api/v1/favorites/dishes/D999999", headers=users[0]).status_code == 404
    assert client.put("/api/v1/favorites/users/D0001", headers=users[0]).status_code == 422


def _address(client, headers, **over):
    body = {"label": "Home", "address_line": "12 MG Road", "city": "Delhi", **over}
    return client.post("/api/v1/addresses", json=body, headers=headers)


def test_one_default_address_mirrored_to_the_profile(client, users):
    mine, theirs = users
    profile = lambda: client.get("/api/v1/profile", headers=mine).json()  # noqa: E731
    home = _address(client, mine).json()
    assert home["is_default"] and profile()["address"] == "12 MG Road"
    work = _address(client, mine, label="Work", address_line="7 Brigade Road",
                    city="Bengaluru", locality="Ashok Nagar").json()
    assert not work["is_default"] and profile()["city"] == "Delhi"

    assert client.post(f"/api/v1/addresses/{work['id']}/default", headers=mine).status_code == 204
    rows = client.get("/api/v1/addresses", headers=mine).json()
    assert [(a["label"], a["is_default"]) for a in rows] == [("Work", True), ("Home", False)]
    assert (profile()["city"], profile()["locality"]) == ("Bengaluru", "Ashok Nagar")

    edited = client.put(f"/api/v1/addresses/{work['id']}", headers=mine, json={
        "label": "Work", "address_line": "9 Church Street", "city": "Bengaluru"})
    assert edited.status_code == 200 and profile()["address"] == "9 Church Street"

    # someone else's address is not there for them
    assert client.delete(f"/api/v1/addresses/{home['id']}", headers=theirs).status_code == 404
    assert client.post(f"/api/v1/addresses/{home['id']}/default", headers=theirs).status_code == 404
    assert client.get("/api/v1/addresses", headers=theirs).json() == []

    client.delete(f"/api/v1/addresses/{work['id']}", headers=mine)
    assert profile()["address"] == "12 MG Road"  # the remaining one took over
    client.delete(f"/api/v1/addresses/{home['id']}", headers=mine)
    assert profile()["address"] is None


def test_blank_address_fields_are_rejected(client, users):
    assert _address(client, users[0], city="   ").status_code == 422
    assert _address(client, users[0], label="").status_code == 422


def _place(client, headers, dishes):
    for d, qty in zip(dishes, (2, 1)):
        client.post("/api/v1/cart/items", headers=headers,
                    json={"dish_id": d["dish"], "quantity": qty}).raise_for_status()
    return client.post("/api/v1/orders", headers=headers).json()


def test_reorder_fills_the_cart_and_places_nothing(client, users, dishes):
    mine, theirs = users
    order = _place(client, mine, dishes)
    url = f"/api/v1/orders/{order['id']}/reorder"
    assert client.post(url, headers=theirs).status_code == 404

    result = client.post(url, headers=mine)
    assert result.status_code == 200, result.text
    body = result.json()
    assert len(body["added"]) == 2 and body["skipped"] == []
    assert body["cart"]["item_count"] == 3
    assert client.get("/api/v1/orders", headers=mine).json()["total"] == 1


def test_reorder_respects_current_dietary_rules(client, users, dishes):
    mine, _ = users
    order = _place(client, mine, dishes)
    # a diet the veg dishes may not satisfy: only Jain-friendly ones pass
    client.put("/api/v1/profile", headers=mine, json={"diet": "jain"}).raise_for_status()
    body = client.post(f"/api/v1/orders/{order['id']}/reorder", headers=mine).json()
    with SessionLocal() as s:
        jain = {x for x in s.scalars(select(Dish.name).where(
            Dish.source_id.in_([d["dish"] for d in dishes]), Dish.jain_friendly))}
    assert set(body["added"]) <= jain
    assert len(body["added"]) + len(body["skipped"]) == 2
    assert all("diet" in s["reason"] for s in body["skipped"])


@pytest.mark.parametrize("typed,stored", [
    (["tree nut", "Peanuts"], ["tree_nut", "peanut"]),
    (["Tree-Nuts", "soya"], ["tree_nut", "soy"]),
    (["Dairy", "dairy"], ["dairy"]),
])
def test_allergens_are_saved_as_the_menu_tags(client, users, typed, stored):
    response = client.put("/api/v1/profile", headers=users[0], json={"allergens": typed})
    assert response.json()["allergens"] == stored
