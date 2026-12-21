"""Tests for the ETA estimation service and endpoints."""

import pytest

from app.core.config import settings
from app.core.database import SessionLocal
from app.models.restaurant import Restaurant


def _open_restaurant_with_coords():
    s = SessionLocal()
    try:
        return s.query(Restaurant).filter(
            Restaurant.is_open.is_(True),
            Restaurant.lat.isnot(None), Restaurant.lng.isnot(None),
        ).first()
    finally:
        s.close()


class TestRestaurantEta:
    def test_eta_without_coordinates_is_approximate(self, client):
        resp = client.get("/api/v1/restaurants/R001/eta")
        assert resp.status_code == 200
        body = resp.json()
        assert body["restaurant_id"]
        assert body["approximate"] is True
        assert body["distance_km"] is None
        assert body["travel_minutes"] == settings.eta_fallback_travel_minutes
        assert body["total_minutes"] == (
            body["prep_minutes"] + body["travel_minutes"] + settings.eta_buffer_minutes
        )
        assert body["prep_minutes"] > 0

    def test_eta_with_coordinates_is_distance_based(self, client):
        r = _open_restaurant_with_coords()
        # customer ~1km away (0.01 deg lat ~ 1.1km)
        lat = float(r.lat) + 0.01
        lng = float(r.lng)
        resp = client.get(
            f"/api/v1/restaurants/{r.source_id}/eta",
            params={"lat": lat, "lng": lng},
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["approximate"] is False
        assert body["distance_km"] is not None
        assert 0.5 < body["distance_km"] < 3.0
        assert body["travel_minutes"] is not None and body["travel_minutes"] >= 1

    def test_eta_by_uuid(self, client):
        r = _open_restaurant_with_coords()
        resp = client.get(f"/api/v1/restaurants/{r.id}/eta")
        assert resp.status_code == 200

    def test_eta_restaurant_not_found(self, client):
        assert client.get("/api/v1/restaurants/R999/eta").status_code == 404

    def test_eta_configurable_buffer(self, client, monkeypatch):
        monkeypatch.setattr(settings, "eta_buffer_minutes", 99)
        resp = client.get("/api/v1/restaurants/R001/eta")
        body = resp.json()
        assert body["total_minutes"] == (
            body["prep_minutes"] + body["travel_minutes"] + 99
        )

    def test_eta_invalid_coordinates_rejected(self, client):
        assert client.get(
            "/api/v1/restaurants/R001/eta", params={"lat": 200}
        ).status_code == 422

    def test_per_restaurant_breakdown_present(self, client):
        resp = client.get("/api/v1/restaurants/R001/eta")
        per = resp.json()["per_restaurant"]
        assert len(per) == 1
        assert per[0]["restaurant_name"] == "Chaat Hub 1"


class TestCartEta:
    def test_empty_cart_eta_rejected(self, client, make_user, auth_headers):
        user = make_user()
        resp = client.get("/api/v1/cart/eta", headers=auth_headers(user["token"]))
        assert resp.status_code == 409

    def test_cart_eta_requires_auth(self, client):
        assert client.get("/api/v1/cart/eta").status_code == 401

    def test_cart_eta_with_items(self, client, make_user, auth_headers):
        user = make_user()
        h = auth_headers(user["token"])
        client.post("/api/v1/cart/items", headers=h,
                    json={"dish_id": "D0001", "quantity": 1})
        resp = client.get("/api/v1/cart/eta", headers=h)
        assert resp.status_code == 200
        body = resp.json()
        assert body["cart_id"]
        assert body["approximate"] is True
        assert len(body["per_restaurant"]) == 1
        assert body["total_minutes"] > 0

    def test_cart_eta_with_coordinates(self, client, make_user, auth_headers):
        user = make_user()
        h = auth_headers(user["token"])
        client.post("/api/v1/cart/items", headers=h,
                    json={"dish_id": "D0001", "quantity": 1})
        # Bengaluru coords (R001 is in Bengaluru)
        resp = client.get("/api/v1/cart/eta",
                          params={"lat": 13.05, "lng": 77.62}, headers=h)
        body = resp.json()
        assert body["approximate"] is False
        assert body["distance_km"] is not None
