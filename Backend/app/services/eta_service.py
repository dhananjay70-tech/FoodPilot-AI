"""Delivery ETA estimation service.

Reusable by routes and future MCP tools — no FastAPI dependencies.

Method (documented assumptions):
- If customer coordinates (lat/lng) are supplied AND the restaurant has
  coordinates, distance is computed with the Haversine formula, travel time
  = distance / ETA_AVG_SPEED_KMH, prep time = the max prep_minutes of the
  relevant dishes (worst-case single order), plus ETA_BUFFER_MINUTES.
- If customer coordinates are missing, distance/travel are NOT fabricated:
  travel falls back to ETA_FALLBACK_TRAVEL_MINUTES and the result is marked
  approximate=True.
- ETA is always an estimate, never a guaranteed delivery time.
"""

import math
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import settings
from app.models.cart import Cart, CartItem
from app.models.restaurant import Dish, Restaurant
from app.services.restaurant_service import resolve_restaurant

_EARTH_RADIUS_KM = 6371.0


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Great-circle distance between two points in kilometres."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * _EARTH_RADIUS_KM * math.asin(math.sqrt(a))


def _prep_minutes_for_dishes(session: Session, restaurant_id: uuid.UUID,
                             dish_ids: list[uuid.UUID] | None = None) -> int:
    """Max prep_minutes across the relevant dishes (worst-case prep time)."""
    stmt = select(Dish.prep_minutes).where(Dish.restaurant_id == restaurant_id)
    if dish_ids:
        stmt = stmt.where(Dish.id.in_(dish_ids))
    values = [v for (v,) in session.execute(stmt).all() if v is not None]
    return max(values) if values else 0


def _restaurant_eta(
    session: Session,
    restaurant: Restaurant,
    customer_lat: float | None,
    customer_lng: float | None,
    dish_ids: list[uuid.UUID] | None = None,
) -> dict:
    prep = _prep_minutes_for_dishes(session, restaurant.id, dish_ids)

    distance_km: float | None = None
    travel_minutes: int | None = None
    approximate = True

    if (
        customer_lat is not None
        and customer_lng is not None
        and restaurant.lat is not None
        and restaurant.lng is not None
    ):
        distance_km = haversine_km(
            customer_lat, customer_lng, float(restaurant.lat), float(restaurant.lng)
        )
        travel_minutes = max(
            1, round(distance_km / settings.eta_avg_speed_kmh * 60)
        )
        approximate = False
    else:
        travel_minutes = settings.eta_fallback_travel_minutes

    total = prep + travel_minutes + settings.eta_buffer_minutes
    return {
        "restaurant_id": restaurant.id,
        "restaurant_name": restaurant.name,
        "prep_minutes": prep,
        "travel_minutes": travel_minutes,
        "total_minutes": total,
        "distance_km": round(distance_km, 2) if distance_km is not None else None,
        "approximate": approximate,
    }


def estimate_restaurant_eta(
    session: Session,
    restaurant_ref: str,
    customer_lat: float | None = None,
    customer_lng: float | None = None,
) -> dict | None:
    """ETA for a whole restaurant menu (uses worst-case prep across dishes)."""
    restaurant = resolve_restaurant(session, restaurant_ref)
    if restaurant is None:
        return None
    per = _restaurant_eta(session, restaurant, customer_lat, customer_lng)
    return {
        "restaurant_id": restaurant.id,
        "prep_minutes": per["prep_minutes"],
        "travel_minutes": per["travel_minutes"],
        "total_minutes": per["total_minutes"],
        "distance_km": per["distance_km"],
        "approximate": per["approximate"],
        "per_restaurant": [per],
    }


def profile_coordinates(user) -> tuple[float | None, float | None]:
    """The user's saved delivery position, or (None, None)."""
    profile = getattr(user, "profile", None)
    lat = getattr(profile, "latitude", None)
    lng = getattr(profile, "longitude", None)
    if lat is None or lng is None:
        return None, None
    return float(lat), float(lng)


def estimate_cart_eta(
    session: Session,
    cart: Cart,
    customer_lat: float | None = None,
    customer_lng: float | None = None,
) -> dict | None:
    """ETA for a cart. Multi-restaurant carts take the worst-case restaurant ETA
    (orders arrive when the slowest restaurant's order arrives)."""
    if not cart.items:
        return None

    # eager-load items -> dish -> restaurant in one query
    cart = session.scalar(
        select(Cart)
        .where(Cart.id == cart.id)
        .options(
            selectinload(Cart.items)
            .selectinload(CartItem.dish)
            .selectinload(Dish.restaurant)
        )
    )

    # group dish ids per restaurant
    by_restaurant: dict[uuid.UUID, list[uuid.UUID]] = {}
    restaurants: dict[uuid.UUID, Restaurant] = {}
    for item in cart.items:
        dish = item.dish
        if dish is None:
            continue
        rest = dish.restaurant
        by_restaurant.setdefault(rest.id, []).append(dish.id)
        restaurants[rest.id] = rest

    if not by_restaurant:
        return None

    per_restaurant = [
        _restaurant_eta(
            session, restaurants[rid], customer_lat, customer_lng, dish_ids
        )
        for rid, dish_ids in by_restaurant.items()
    ]
    worst = max(per_restaurant, key=lambda e: e["total_minutes"])
    overall_approx = any(e["approximate"] for e in per_restaurant)

    return {
        "cart_id": cart.id,
        "prep_minutes": worst["prep_minutes"],
        "travel_minutes": worst["travel_minutes"],
        "total_minutes": worst["total_minutes"],
        "distance_km": worst["distance_km"],
        "approximate": overall_approx,
        "per_restaurant": per_restaurant,
    }
