"""Delivery locations, derived only from the restaurant records.

The dataset gives each restaurant a city - no localities or street addresses -
so a delivery location is one of those cities.
"""

import re

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.models.restaurant import Restaurant

# The dataset has no delivery-area boundaries. Restaurants lie within about
# 12 km of their city's middle; tracking treats a point this close as in that city.
SERVICE_RADIUS_KM = 30.0


def _matches(city: str, term: str) -> bool:
    """Part of the city's name ("beng"), or the name inside an address."""
    name = city.lower()
    return term in name or re.search(rf"\b{re.escape(name)}\b", term) is not None


def list_cities(session: Session, q: str | None = None) -> list[dict]:
    """Cities that have restaurants; with `q`, only those matching the search."""
    term = (q or "").strip().lower()
    rows = session.execute(
        select(Restaurant.city, func.count(Restaurant.id),
               func.sum(case((Restaurant.is_open.is_(True), 1), else_=0)))
        .group_by(Restaurant.city).order_by(Restaurant.city)
    ).all()
    return [{"city": c, "restaurant_count": n, "open_count": int(o or 0)}
            for c, n, o in rows if not term or _matches(c, term)]


def canonical_city(session: Session, name: str) -> str | None:
    """The stored spelling of a city that has restaurants, else None."""
    wanted = name.strip().lower()
    return session.scalar(
        select(Restaurant.city).where(func.lower(Restaurant.city) == wanted).limit(1))


def delivery_problem(restaurant: Restaurant, profile) -> str | None:
    """Why this restaurant cannot deliver to the saved city, else None.

    With no city saved there is nothing to compare, so nothing is refused.
    """
    city = getattr(profile, "city", None)
    if not city or restaurant.city.lower() == city.strip().lower():
        return None
    return (f"{restaurant.name} is in {restaurant.city} and does not deliver to {city}. "
            "Change your delivery location to order from it.")
