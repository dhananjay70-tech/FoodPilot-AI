"""Order tracking. The routing server is replaced so tests never leave the machine."""

import uuid

import pytest

from app.core.config import settings
from app.services import routing_service

CUSTOMER = (12.95, 77.60)


@pytest.fixture(autouse=True)
def fake_routing(monkeypatch):
    calls = []

    def fetch(points):
        calls.append(points)
        coordinates = [[lng, lat] for lat, lng in points]
        return {"code": "Ok", "routes": [{"distance": 5200, "duration": 900,
                                          "geometry": {"coordinates": coordinates}}]}

    monkeypatch.setattr(routing_service, "_fetch", fetch)
    routing_service._cache.clear()
    return calls


@pytest.fixture
def place(client, make_user, auth_headers):
    """An order by a fresh customer, with or without saved coordinates."""

    def _place(coords=CUSTOMER):
        user = make_user()
        head = auth_headers(user["token"])
        if coords:
            saved = client.put("/api/v1/profile", headers=head,
                               json={"latitude": coords[0], "longitude": coords[1]})
            assert saved.status_code == 200, saved.text
        client.post("/api/v1/cart/items", headers=head, json={"dish_id": "D0001", "quantity": 1})
        order = client.post("/api/v1/orders", headers=head)
        assert order.status_code == 201, order.text
        return user, head, f"/api/v1/orders/{order.json()['id']}/tracking"

    return _place


@pytest.fixture
def admin(make_user, auth_headers, monkeypatch):
    user = make_user("Admin")
    monkeypatch.setattr(settings, "delivery_admin_user_ids", str(user["id"]))
    return auth_headers(user["token"])


def _status(client, head, url, status):
    resp = client.post(f"{url}/status", headers=head, json={"status": status})
    assert resp.status_code == 204, resp.text


def _view(client, url, head):
    resp = client.get(url, headers=head)
    assert resp.status_code == 200, resp.text
    return resp.json()


def _assign(client, admin, url, rider, **extra):
    resp = client.post(f"{url}/partner", headers=admin,
                       json={"partner_user_id": str(rider["id"]), **extra})
    assert resp.status_code == 204, resp.text


def _steps(body):
    return {s["key"]: s["state"] for s in body["steps"]}


def test_new_order_is_finding_a_partner(client, place):
    _, head, url = place()
    body = _view(client, url, head)
    journey = body["journeys"][0]
    assert body["destination"] == {"lat": 12.95, "lng": 77.6}
    assert journey["rider"] is None and journey["rider_message"] == "Finding your delivery partner"
    stop = journey["stops"][0]
    assert stop["sequence"] == 1 and stop["of"] == 1 and stop["items"][0]["quantity"] == 1
    assert journey["route"]["available"] and journey["route"]["distance_km"] == 5.2
    assert body["eta"]["at"] is None and body["delivery_address"] is None
    assert _steps(body)["placed"] == "current" and body["steps"][0]["at"]
    assert all(s["at"] is None for s in body["steps"][1:])


def test_address_is_copied_at_checkout(client, make_user, auth_headers):
    head = auth_headers(make_user()["token"])
    client.put("/api/v1/profile", headers=head, json={"address": "12 Test Lane", "city": "Bengaluru"})
    client.post("/api/v1/cart/items", headers=head, json={"dish_id": "D0001", "quantity": 1})
    order = client.post("/api/v1/orders", headers=head).json()
    client.put("/api/v1/profile", headers=head, json={"address": "99 New Road"})
    body = _view(client, f"/api/v1/orders/{order['id']}/tracking", head)
    assert body["delivery_address"] == "12 Test Lane, Bengaluru"


def test_missing_customer_location_and_setting_it(client, place, fake_routing):
    _, head, url = place(coords=None)
    body = _view(client, url, head)
    assert body["destination"] is None and not body["journeys"][0]["route"]["available"]
    assert body["can_set_destination"] and not fake_routing
    set_ = client.put(f"{url}/destination", headers=head, json={"lat": 12.96, "lng": 77.61})
    assert set_.status_code == 200
    assert set_.json()["destination"]["lat"] == 12.96
    assert set_.json()["journeys"][0]["route"]["available"]
    assert client.put(f"{url}/destination", headers=head, json={"lat": 99, "lng": 0}).status_code == 422


def test_later_address_change_does_not_move_the_order(client, place):
    _, head, url = place()
    client.put("/api/v1/profile", headers=head, json={"latitude": 19.07, "longitude": 72.87})
    assert _view(client, url, head)["destination"]["lat"] == 12.95


def test_missing_restaurant_location(client, place, monkeypatch):
    from app.services import tracking_service

    _, head, url = place()
    original = tracking_service._point
    # the customer's point stays, the restaurant's is treated as not recorded
    monkeypatch.setattr(tracking_service, "_point",
                        lambda lat, lng: None if float(lat or 0) != 12.95 else original(lat, lng))
    body = _view(client, url, head)
    assert body["unreachable"][0]["lat"] is None and "not recorded" in body["unreachable"][0]["reason"]
    assert body["journeys"][0]["stops"] == [] and not body["journeys"][0]["route"]["available"]


def test_routing_unavailable(client, place, monkeypatch):
    def down(points):
        raise TimeoutError

    monkeypatch.setattr(routing_service, "_fetch", down)
    _, head, url = place()
    route = _view(client, url, head)["journeys"][0]["route"]
    assert not route["available"] and route["geometry"] == [] and route["direct_km"] > 0


def test_journey_from_confirmation_to_delivery(client, place, admin, make_user, auth_headers, fake_routing):
    _, head, url = place()
    rider = make_user("Rider")
    rider_head = auth_headers(rider["token"])
    point = {"lat": 12.97, "lng": 77.59}
    assert client.post(f"{url}/location", headers=rider_head, json=point).status_code == 404
    _assign(client, admin, url, rider, partner_name="Ravi Kumar", partner_phone="+91 90000 00000",
            vehicle_type="Scooter")
    journey = _view(client, url, head)["journeys"][0]
    assert journey["rider"]["name"] == "Ravi Kumar" and journey["rider"]["vehicle_type"] == "Scooter"
    assert journey["rider"]["phone"] is None  # no call button before the order is on its way
    assert journey["rider_message"] == "Waiting for delivery partner location"
    # not accepted until the restaurant has confirmed
    assert client.post(f"{url}/location", headers=rider_head, json=point).status_code == 409

    _status(client, admin, url, "confirmed")
    body = _view(client, url, head)
    assert body["eta"]["at"] is not None and _steps(body)["confirmed"] == "current"
    assert body["journeys"][0]["rider"]["phone"] == "+91 90000 00000"
    assert client.post(f"{url}/status", headers=rider_head, json={"status": "preparing"}).status_code == 403
    _status(client, rider_head, url, "out_for_delivery")
    body = _view(client, url, head)
    assert _steps(body)["picked_up"] == "current" and body["journeys"][0]["stops"][0]["picked_up"]

    assert client.post(f"{url}/location", headers=rider_head, json=point).status_code == 200
    body = _view(client, url, head)
    journey = body["journeys"][0]
    assert journey["rider"]["location"]["lat"] == 12.97 and not journey["rider"]["location"]["stale"]
    # collected, so the remaining route is rider -> customer only
    assert journey["route"]["from_rider"] and len(fake_routing[-1]) == 2 and body["eta"]["at"]
    assert _steps(body)["on_the_way"] == "current"
    assert next(s for s in body["steps"] if s["key"] == "on_the_way")["at"]

    before = len(fake_routing)
    _view(client, url, head)
    assert len(fake_routing) == before  # not re-routed while the rider stands still
    client.post(f"{url}/location", headers=rider_head, json={"lat": 12.96, "lng": 77.595})
    assert _view(client, url, head)["journeys"][0]["route"]["geometry"][0] == [12.96, 77.595]
    # the assigned partner may see the order they are delivering
    assert client.get(url, headers=rider_head).status_code == 200

    _status(client, rider_head, url, "delivered")
    body = _view(client, url, head)
    assert body["status"] == "delivered" and set(_steps(body).values()) == {"done"}
    journey = body["journeys"][0]
    assert journey["rider"]["location"] is None and journey["rider"]["phone"] is None
    assert not journey["route"]["available"] and body["eta"]["at"] is None
    assert client.post(f"{url}/location", headers=rider_head, json=point).status_code == 409
    assert client.post(f"{url}/status", headers=admin, json={"status": "preparing"}).status_code == 409


def test_unauthorised_access(client, place, make_user, auth_headers):
    _, head, url = place()
    stranger = auth_headers(make_user("Stranger")["token"])
    point = {"lat": 12.9, "lng": 77.6}
    pickup = {"restaurant_id": str(uuid.uuid4())}
    assert client.get(url).status_code == 401
    assert client.get(url, headers=stranger).status_code == 404
    assert client.put(f"{url}/destination", headers=stranger, json=point).status_code == 404
    assert client.post(f"{url}/location", headers=stranger, json=point).status_code == 404
    assert client.post(f"{url}/pickup", headers=stranger, json=pickup).status_code == 404
    # the customer cannot fake their own rider or progress
    assert client.post(f"{url}/location", headers=head, json=point).status_code == 403
    assert client.post(f"{url}/pickup", headers=head, json=pickup).status_code == 403
    assert client.post(f"{url}/status", headers=head, json={"status": "delivered"}).status_code == 403
    assert client.post(f"{url}/partner", headers=head,
                       json={"partner_user_id": str(uuid.uuid4())}).status_code == 403
    assert client.get(f"/api/v1/orders/{uuid.uuid4()}/tracking", headers=head).status_code == 404


def test_cancelled_order(client, place, admin):
    from app.core.database import SessionLocal
    from app.models.user import User
    from app.services import order_service

    user, head, url = place()
    session = SessionLocal()
    try:
        order_service.cancel_order(session, session.get(User, user["id"]),
                                   uuid.UUID(url.split("/")[4]))
    finally:
        session.close()
    body = _view(client, url, head)
    assert body["status"] == "cancelled" and not body["journeys"][0]["route"]["available"]
    assert body["eta"]["at"] is None and not body["can_set_destination"]
    assert client.put(f"{url}/destination", headers=head, json={"lat": 12.9, "lng": 77.6}).status_code == 409
    assert client.post(f"{url}/location", headers=admin, json={"lat": 12.9, "lng": 77.6}).status_code == 409


def _dish_in(city, other_than=()):
    from sqlalchemy import select

    from app.core.database import SessionLocal
    from app.models.restaurant import Dish, Restaurant

    session = SessionLocal()
    try:
        return session.execute(
            select(Dish.source_id, Restaurant.id, Restaurant.lat, Restaurant.lng)
            .join(Restaurant).where(Restaurant.city == city, Restaurant.is_open,
                                    Restaurant.id.not_in(list(other_than)))
            .order_by(Dish.source_id).limit(1)).one()
    finally:
        session.close()


def _order_from(client, make_user, auth_headers, dishes, at):
    head = auth_headers(make_user()["token"])
    client.put("/api/v1/profile", headers=head,
               json={"latitude": float(at.lat) + 0.01, "longitude": float(at.lng)})
    for dish in dishes:
        assert client.post("/api/v1/cart/items", headers=head,
                           json={"dish_id": dish.source_id, "quantity": 1}).status_code < 300
    order = client.post("/api/v1/orders", headers=head)
    assert order.status_code == 201, order.text
    return head, f"/api/v1/orders/{order.json()['id']}/tracking"


def test_pickups_are_sequenced_and_far_restaurants_left_out(client, make_user, auth_headers, fake_routing):
    one = _dish_in("Bengaluru")
    two = _dish_in("Bengaluru", other_than=[one.id])
    far = _dish_in("Pune")
    head, url = _order_from(client, make_user, auth_headers, (far, one, two), at=one)
    body = _view(client, url, head)
    stops = body["journeys"][0]["stops"]
    assert [(s["sequence"], s["of"]) for s in stops] == [(1, 2), (2, 2)]
    assert {s["id"] for s in stops} == {str(one.id), str(two.id)}
    assert [s["city"] for s in body["unreachable"]] == ["Pune"]
    # pickup, pickup, customer - never the other city
    assert len(fake_routing[-1]) == 3 and all(abs(lat - float(one.lat)) < 1 for lat, _ in fake_routing[-1])


def test_each_rider_has_their_own_journey(client, make_user, auth_headers, admin, fake_routing):
    one = _dish_in("Bengaluru")
    two = _dish_in("Bengaluru", other_than=[one.id])
    head, url = _order_from(client, make_user, auth_headers, (one, two), at=one)
    first, second = make_user("A"), make_user("B")
    a_head, b_head = auth_headers(first["token"]), auth_headers(second["token"])
    _assign(client, admin, url, first, partner_name="A", restaurant_ids=[str(one.id)])
    body = _view(client, url, head)
    assert [j["rider"] and j["rider"]["name"] for j in body["journeys"]] == ["A", None]
    _assign(client, admin, url, second, partner_name="B", restaurant_ids=[str(two.id)])
    journeys = _view(client, url, head)["journeys"]
    assert [[s["id"] for s in j["stops"]] for j in journeys] == [[str(one.id)], [str(two.id)]]
    # a partner sees only their own part
    assert [j["rider"]["name"] for j in _view(client, url, a_head)["journeys"]] == ["A"]

    _status(client, admin, url, "confirmed")
    point = {"lat": 12.97, "lng": 77.59}
    assert client.post(f"{url}/location", headers=admin, json=point).status_code == 422
    assert client.post(f"{url}/location", headers=admin,
                       json={**point, "partner_user_id": str(second["id"])}).status_code == 200
    journeys = _view(client, url, head)["journeys"]
    assert journeys[0]["rider"]["location"] is None and journeys[1]["rider"]["location"]

    # one collection is not the whole order
    assert client.post(f"{url}/pickup", headers=a_head, json={"restaurant_id": str(two.id)}).status_code == 403
    assert client.post(f"{url}/pickup", headers=a_head, json={"restaurant_id": str(one.id)}).status_code == 204
    assert _view(client, url, head)["status"] == "confirmed"
    assert client.post(f"{url}/pickup", headers=b_head, json={"restaurant_id": str(two.id)}).status_code == 204
    assert _view(client, url, head)["status"] == "out_for_delivery"
    _status(client, a_head, url, "delivered")
    assert _view(client, url, head)["status"] == "out_for_delivery"
    _status(client, b_head, url, "delivered")
    assert _view(client, url, head)["status"] == "delivered"


def test_views_of_different_orders_never_mix(client, make_user, auth_headers):
    first = _dish_in("Bengaluru")
    second = _dish_in("Bengaluru", other_than=[first.id])
    views = []
    head = auth_headers(make_user()["token"])
    for n, dish in enumerate((first, second)):
        client.put("/api/v1/profile", headers=head, json={"latitude": float(dish.lat) + 0.01 + n * 0.001,
                                                          "longitude": float(dish.lng)})
        client.post("/api/v1/cart/items", headers=head, json={"dish_id": dish.source_id, "quantity": 1})
        order = client.post("/api/v1/orders", headers=head).json()
        views.append(_view(client, f"/api/v1/orders/{order['id']}/tracking", head))
    for view, dish in zip(views, (first, second)):
        assert [s["id"] for s in view["journeys"][0]["stops"]] == [str(dish.id)]
        assert view["journeys"][0]["route"]["geometry"][-1] == pytest.approx(
            [view["destination"]["lat"], view["destination"]["lng"]], abs=1e-4)
    assert views[0]["destination"] != views[1]["destination"]
