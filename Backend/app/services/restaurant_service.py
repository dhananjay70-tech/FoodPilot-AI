"""Restaurant discovery business logic (reusable by routes and future MCP tools)."""

import uuid
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.guardrails import injection as injection_rules
from app.models.restaurant import Dish, Restaurant

MAX_PAGE_SIZE = 100


def _page(limit: int, offset: int) -> tuple[int, int]:
    return min(max(limit, 1), MAX_PAGE_SIZE), max(offset, 0)


def resolve_restaurant(session: Session, ref: str) -> Restaurant | None:
    """Resolve a restaurant by UUID primary key or dataset source_id (e.g. 'R001')."""
    try:
        return session.get(Restaurant, uuid.UUID(ref))
    except (ValueError, AttributeError):
        pass
    return session.scalar(
        select(Restaurant).where(Restaurant.source_id == ref.strip().upper())
    )


def list_restaurants(
    session: Session,
    *,
    q: str | None = None,
    city: str | None = None,
    cuisine: str | None = None,
    veg_only: bool = False,
    price_band: int | None = None,
    min_rating: Decimal | None = None,
    is_open: bool | None = None,
    sort: str = "name",
    limit: int = 20,
    offset: int = 0,
) -> tuple[list[Restaurant], int]:
    """Search/filter/sort/paginate restaurants. Returns (items, total)."""
    limit, offset = _page(limit, offset)

    stmt = select(Restaurant)
    count_stmt = select(func.count(Restaurant.id))

    if q:
        pattern = f"%{q.strip()}%"
        cond = (
            Restaurant.name.ilike(pattern)
            | Restaurant.city.ilike(pattern)
            | Restaurant.cuisine.ilike(pattern)
        )
        stmt = stmt.where(cond)
        count_stmt = count_stmt.where(cond)
    if city:
        cond = Restaurant.city.ilike(f"%{city.strip()}%")
        stmt = stmt.where(cond)
        count_stmt = count_stmt.where(cond)
    if cuisine:
        cond = Restaurant.cuisine.ilike(f"%{cuisine.strip()}%")
        stmt = stmt.where(cond)
        count_stmt = count_stmt.where(cond)
    if veg_only:
        has_veg = (
            select(Dish.id)
            .where(Dish.restaurant_id == Restaurant.id, Dish.veg_type == "veg")
            .exists()
        )
        stmt = stmt.where(has_veg)
        count_stmt = count_stmt.where(has_veg)
    if price_band is not None:
        stmt = stmt.where(Restaurant.price_band == price_band)
        count_stmt = count_stmt.where(Restaurant.price_band == price_band)
    if min_rating is not None:
        stmt = stmt.where(Restaurant.rating >= min_rating)
        count_stmt = count_stmt.where(Restaurant.rating >= min_rating)
    if is_open is not None:
        stmt = stmt.where(Restaurant.is_open.is_(is_open))
        count_stmt = count_stmt.where(Restaurant.is_open.is_(is_open))

    total = session.scalar(count_stmt) or 0

    sort_map = {
        "name": Restaurant.name.asc(),
        "name_desc": Restaurant.name.desc(),
        "rating": Restaurant.rating.desc().nulls_last(),
        "rating_asc": Restaurant.rating.asc().nulls_last(),
        "price_band": Restaurant.price_band.asc().nulls_last(),
        "price_band_desc": Restaurant.price_band.desc().nulls_last(),
        "city": Restaurant.city.asc(),
    }
    # cities and ratings repeat: without a tie-breaker, pages overlap
    stmt = stmt.order_by(sort_map.get(sort, Restaurant.name.asc()),
                         Restaurant.source_id, Restaurant.id)
    stmt = stmt.limit(limit).offset(offset)

    items = list(session.scalars(stmt))
    _attach_dish_counts(session, items)
    return items, total


def _attach_dish_counts(session: Session, restaurants: list[Restaurant]) -> None:
    """Attach transient `dish_count` and `prompt_injection_risk` attributes."""
    for r in restaurants:
        r.prompt_injection_risk = injection_rules.contains_injection(r.description)
    if not restaurants:
        return
    counts = dict(
        session.execute(
            select(Dish.restaurant_id, func.count(Dish.id))
            .where(Dish.restaurant_id.in_([r.id for r in restaurants]))
            .group_by(Dish.restaurant_id)
        ).all()
    )
    for r in restaurants:
        r.dish_count = counts.get(r.id, 0)


def get_restaurant(session: Session, ref: str) -> Restaurant | None:
    """Resolve a restaurant (UUID or source_id) with dish_count attached."""
    restaurant = resolve_restaurant(session, ref)
    if restaurant is not None:
        _attach_dish_counts(session, [restaurant])
    return restaurant


def list_restaurant_dishes(
    session: Session,
    restaurant: Restaurant,
    **dish_filters,
) -> tuple[list[Dish], int]:
    """Delegate to dish_service to avoid duplicating dish filter logic."""
    from app.services import dish_service

    return dish_service.list_dishes(
        session, restaurant_id=restaurant.id, **dish_filters
    )


def list_cuisines(session: Session) -> list[str]:
    return list(session.scalars(
        select(Restaurant.cuisine).where(Restaurant.cuisine.is_not(None))
        .distinct().order_by(Restaurant.cuisine)
    ))
