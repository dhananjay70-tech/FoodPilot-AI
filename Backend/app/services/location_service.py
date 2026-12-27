"""Delivery locations, derived only from the restaurant records.

The dataset gives each restaurant a city and coordinates - no localities or
street addresses - so a delivery location is one of those cities.
"""

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.models.restaurant import Restaurant
from app.services.eta_service import haversine_km

# The dataset has no delivery-area boundaries. Restaurants lie within about
# 12 km of their city's middle, so a position this close to one is in that city.
SERVICE_RADIUS_KM = 30.0


def list_cities(session: Session) -> list[dict]:
    rows = session.execute(
        select(Restaurant.city, func.count(Restaurant.id),
               func.sum(case((Restaurant.is_open.is_(True), 1), else_=0)))
        .group_by(Restaurant.city).order_by(Restaurant.city)
    ).all()
    return [{"city": c, "restaurant_count": n, "open_count": int(o or 0)}
            for c, n, o in rows]


def canonical_city(session: Session, name: str) -> str | None:
    """The stored spelling of a city that has restaurants, else None."""
    wanted = name.strip().lower()
    return session.scalar(
        select(Restaurant.city).where(func.lower(Restaurant.city) == wanted).limit(1))


def nearest_city(session: Session, lat: float, lon: float) -> dict | None:
    """City of the restaurant closest to these coordinates."""
    rows = session.execute(
        select(Restaurant.city, Restaurant.lat, Restaurant.lng)
        .where(Restaurant.lat.is_not(None), Restaurant.lng.is_not(None))
    ).all()
    if not rows:
        return None
    km, city = min((haversine_km(lat, lon, float(a), float(b)), c) for c, a, b in rows)
    return {"city": city, "distance_km": round(km, 1),
            "supported": km <= SERVICE_RADIUS_KM}
