"""Tests for p11 location support: profile location fields + geocoding routes."""

import json
import uuid
from collections import Counter
from pathlib import Path

import pytest
from auth_helpers import register_body
from fastapi.testclient import TestClient

from app.main import app
from app.services import geocoding_service
from app.services.geocoding_service import GeocodeError, PlaceSuggestion

PASSWORD = "TestPassw0rd!"


@pytest.fixture(scope="module")
def client():
    return TestClient(app)


def _register(client, cleanup_users):
    email = f"loc-{uuid.uuid4().hex[:12]}@example.com"
    resp = client.post(
        "/api/v1/auth/register",
        json=register_body("Loc User", email, PASSWORD),
    )
    assert resp.status_code == 201, resp.text
    uid = uuid.UUID(resp.json()["id"])
    cleanup_users.append(uid)
    login = client.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD})
    assert login.status_code == 200, login.text
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_profile_update_persists_location(client, cleanup_users):
    headers = _register(client, cleanup_users)
    resp = client.put(
        "/api/v1/profile",
        json={
            "city": "Bengaluru",
            "locality": "Indiranagar",
            "latitude": 12.9784,
            "longitude": 77.6408,
        },
        headers=headers,
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["city"] == "Bengaluru"
    assert body["locality"] == "Indiranagar"
    assert float(body["latitude"]) == pytest.approx(12.9784)
    assert float(body["longitude"]) == pytest.approx(77.6408)

    me = client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["profile"]["locality"] == "Indiranagar"
    assert float(me.json()["profile"]["latitude"]) == pytest.approx(12.9784)


def test_lat_without_lng_rejected(client, cleanup_users):
    headers = _register(client, cleanup_users)
    resp = client.put(
        "/api/v1/profile",
        json={"latitude": 12.9},
        headers=headers,
    )
    assert resp.status_code == 422


def test_out_of_range_coords_rejected(client, cleanup_users):
    headers = _register(client, cleanup_users)
    resp = client.put(
        "/api/v1/profile",
        json={"latitude": 91, "longitude": 0},
        headers=headers,
    )
    assert resp.status_code == 422


def test_location_routes_require_auth(client):
    assert client.get("/api/v1/location/search?q=delhi").status_code == 401
    assert client.get("/api/v1/location/reverse?lat=1&lon=1").status_code == 401


def test_search_places_returns_suggestions(client, cleanup_users, monkeypatch):
    headers = _register(client, cleanup_users)
    monkeypatch.setattr(
        geocoding_service,
        "search_places",
        lambda q, limit=6: [
            PlaceSuggestion(
                display_name="Indiranagar, Bengaluru, Karnataka, India",
                lat=12.9784, lon=77.6408, city="Bengaluru", locality="Indiranagar",
            )
        ],
    )
    resp = client.get("/api/v1/location/search?q=indiranagar", headers=headers)
    assert resp.status_code == 200
    rows = resp.json()
    assert rows[0]["city"] == "Bengaluru"
    assert rows[0]["lat"] == pytest.approx(12.9784)


def test_search_places_geocode_error_is_502(client, cleanup_users, monkeypatch):
    headers = _register(client, cleanup_users)

    def boom(q, limit=6):
        raise GeocodeError("network down")

    monkeypatch.setattr(geocoding_service, "search_places", boom)
    resp = client.get("/api/v1/location/search?q=xyz", headers=headers)
    assert resp.status_code == 502


def test_reverse_geocode_returns_city_locality(client, cleanup_users, monkeypatch):
    headers = _register(client, cleanup_users)
    monkeypatch.setattr(
        geocoding_service,
        "reverse_geocode",
        lambda lat, lon: {
            "lat": lat, "lon": lon, "city": "Mumbai", "locality": "Andheri West",
            "state": "Maharashtra", "postal_code": "400053",
            "display_name": "Andheri West, Mumbai",
        },
    )
    resp = client.get("/api/v1/location/reverse?lat=19.1&lon=72.8", headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["city"] == "Mumbai"
    assert body["locality"] == "Andheri West"


def test_agent_profile_context_includes_locality():
    from app.agent.orchestrator import _profile_context

    class Profile:
        diet = "veg"
        city = "Pune"
        locality = "Kothrud"
        allergens = []
        budget = None

    class User:
        profile = Profile()

    ctx = _profile_context(User())
    assert "location=Kothrud" in ctx


def test_agent_profile_context_falls_back_to_city():
    from app.agent.orchestrator import _profile_context

    class Profile:
        diet = None
        city = "Delhi"
        locality = None
        allergens = []
        budget = None

    class User:
        profile = Profile()

    assert "location=Delhi" in _profile_context(User())


# ---------------------------------------------------------------------------
# Delivery cities come from the restaurant records
# ---------------------------------------------------------------------------

def _dataset_restaurants():
    path = Path(__file__).resolve().parents[2] / "dataset" / "restaurants.json"
    return json.loads(path.read_text(encoding="utf-8"))


def test_cities_and_counts_match_the_dataset(client):
    expected = Counter(r["city"] for r in _dataset_restaurants())
    rows = client.get("/api/v1/location/cities").json()
    assert {r["city"]: r["restaurant_count"] for r in rows} == dict(expected)


def test_profile_city_must_have_restaurants(client, cleanup_users):
    headers = _register(client, cleanup_users)
    assert client.put("/api/v1/profile", json={"city": "Gurugram"}, headers=headers).status_code == 422
    resp = client.put("/api/v1/profile", json={"city": "  mumbai "}, headers=headers)
    assert resp.json()["city"] == "Mumbai"
    address = {"label": "Home", "address_line": "1 Main Road", "city": "Atlantis"}
    assert client.post("/api/v1/addresses", json=address, headers=headers).status_code == 422


def test_changing_city_leaves_the_old_place_behind(client, cleanup_users):
    headers = _register(client, cleanup_users)
    address = {"label": "Home", "address_line": "1 Main Road", "city": "Delhi",
               "locality": "Saket"}
    assert client.post("/api/v1/addresses", json=address, headers=headers).status_code == 201
    client.put("/api/v1/profile", json={"latitude": 28.5, "longitude": 77.2}, headers=headers)

    body = client.put("/api/v1/profile", json={"city": "Pune"}, headers=headers).json()
    assert [body[k] for k in ("address", "locality", "latitude", "longitude")] == [None] * 4
    # the saved address itself is untouched, and comes back with its city
    assert len(client.get("/api/v1/addresses", headers=headers).json()) == 1
    body = client.put("/api/v1/profile", json={"city": "Delhi"}, headers=headers).json()
    assert body["address"] == "1 Main Road"


def test_dishes_filter_by_city(client):
    from app.core.database import SessionLocal
    from app.services import dish_service

    ids = {r["id"] for r in _dataset_restaurants() if r["city"] == "Chennai"}
    with SessionLocal() as session:
        items, total = dish_service.list_dishes(session, city="Chennai", limit=100)
        assert total == 25 * len(ids)
        assert {d.restaurant.source_id for d in items} <= ids
    assert client.get("/api/v1/dishes?city=Chennai&limit=1").json()["total"] == total


def test_agent_search_stays_in_the_delivery_city():
    from app.agent.tool_registry import delivery_city_args

    class User:
        class profile:
            city = "Pune"

    def city_for(args, *said, reply=""):
        return delivery_city_args(args, User, list(said), reply)[0].get("city")

    assert city_for({"query": "dal"}, "dal please") == "Pune"
    # the model widening on its own is ignored, and it is told so
    args, note = delivery_city_args({"city": "any"}, User, ["suggest biryani"])
    assert args == {"city": "Pune"} and "Pune" in note
    assert city_for({"city": "Delhi"}, "suggest biryani") == "Pune"
    # the user asking is what widens it
    assert city_for({"city": "Delhi"}, "biryani in delhi") == "Delhi"
    assert city_for({"city": "any"}, "search all cities") is None
    assert city_for({"city": "any"}, "biryani", "yes please",
                    reply="Shall I look in other cities?") is None
    assert delivery_city_args({}, object(), [])[0] == {}


def test_city_suggestions_come_from_restaurant_records(client):
    every = {r["city"]: r for r in client.get("/api/v1/location/cities").json()}
    assert every

    def suggest(q):
        resp = client.get("/api/v1/location/cities", params={"q": q})
        assert resp.status_code == 200, resp.text
        return resp.json()

    for city, row in every.items():
        # part of the name, any case, and an address that names the city
        for q in (city[:4], city.upper(), f"  {city} ", f"12 Station Road, {city} 400001"):
            assert row in suggest(q), q
        assert all(r == every[r["city"]] for r in suggest(city[:2]))


def test_city_suggestions_are_empty_for_unknown_places(client):
    for q in ("Gurgaon", "Indiranagar", "%", "_", ".*"):
        assert client.get("/api/v1/location/cities", params={"q": q}).json() == [], q
    assert client.get("/api/v1/location/cities", params={"q": "x" * 201}).status_code == 422
