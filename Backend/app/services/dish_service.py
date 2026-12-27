"""Dish/menu discovery business logic (reusable by routes and future MCP tools)."""

import uuid
from decimal import Decimal

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session, selectinload

from app.guardrails import diet as diet_rules
from app.models.restaurant import Dish, Restaurant

MAX_PAGE_SIZE = 100


def _page(limit: int, offset: int) -> tuple[int, int]:
    return min(max(limit, 1), MAX_PAGE_SIZE), max(offset, 0)


def resolve_dish(session: Session, ref: str) -> Dish | None:
    """Resolve a dish by UUID primary key or dataset source_id (e.g. 'D0001')."""
    try:
        return session.get(Dish, uuid.UUID(ref))
    except (ValueError, AttributeError):
        pass
    return session.scalar(select(Dish).where(Dish.source_id == ref.strip().upper()))


def diet_veg_types(diet: str | None) -> tuple[str, ...] | None:
    """ veg_type values allowed by a diet (delegates to guardrails.diet)."""
    return diet_rules.allowed_veg_types(diet)


def list_dishes(
    session: Session,
    *,
    q: str | None = None,
    restaurant_id: uuid.UUID | None = None,
    veg_type: str | None = None,
    jain_only: bool = False,
    diet: str | None = None,
    min_spice: int | None = None,
    max_spice: int | None = None,
    min_price: Decimal | None = None,
    max_price: Decimal | None = None,
    open_only: bool = False,
    cuisine: str | None = None,
    city: str | None = None,
    excluded_allergens: list[str] | None = None,
    sort: str = "name",
    limit: int = 20,
    offset: int = 0,
    q_restaurants: bool = False,
    max_rows: int = MAX_PAGE_SIZE,
) -> tuple[list[Dish], int]:
    """Search/filter/sort/paginate dishes. Returns (items, total).

    `diet` applies the authenticated user's dietary preference:
    - veg/eggetarian/nonveg filter on veg_type
    - jain additionally requires jain_friendly=True (Jain is NOT plain veg)
    `excluded_allergens` removes dishes declaring any of those allergens.
    """
    limit, offset = min(max(limit, 1), max_rows), max(offset, 0)

    stmt: Select = select(Dish).options(selectinload(Dish.restaurant))
    count_stmt = select(func.count(Dish.id))

    def apply(cond) -> None:
        nonlocal stmt, count_stmt
        stmt = stmt.where(cond)
        count_stmt = count_stmt.where(cond)

    if q:
        pattern = f"%{q.strip()}%"
        cond = Dish.name.ilike(pattern)
        if q_restaurants:  # also a restaurant's own name or cuisine
            cond = cond | Dish.restaurant.has(
                Restaurant.name.ilike(pattern) | Restaurant.cuisine.ilike(pattern))
        apply(cond)
    if restaurant_id is not None:
        apply(Dish.restaurant_id == restaurant_id)
    if veg_type is not None:
        apply(Dish.veg_type == veg_type)
    if jain_only:
        apply(Dish.jain_friendly.is_(True))
    allowed = diet_veg_types(diet)
    if allowed is not None:
        apply(Dish.veg_type.in_(allowed))
        if diet_rules.requires_jain_friendly(diet):
            apply(Dish.jain_friendly.is_(True))
    if min_spice is not None:
        apply(Dish.spice_level >= min_spice)
    if max_spice is not None:
        apply(Dish.spice_level <= max_spice)
    if min_price is not None:
        apply(Dish.price >= min_price)
    if max_price is not None:
        apply(Dish.price <= max_price)
    if open_only:
        apply(Restaurant.is_open.is_(True))
        # join needed for the restaurant filter
        stmt = stmt.join(Restaurant, Dish.restaurant_id == Restaurant.id)
        count_stmt = count_stmt.join(Restaurant, Dish.restaurant_id == Restaurant.id)
    if cuisine:
        # cuisine belongs to the restaurant; EXISTS keeps one row per dish
        apply(Dish.restaurant.has(Restaurant.cuisine == cuisine.strip()))
    if city:
        apply(Dish.restaurant.has(Restaurant.city.ilike(f"%{city.strip()}%")))
    if excluded_allergens:
        # exclude dishes declaring ANY of the given allergens (jsonb array overlap)
        cond = ~func.jsonb_exists_any(Dish.allergens, excluded_allergens)
        apply(cond)

    total = session.scalar(count_stmt) or 0

    sort_map = {
        "name": Dish.name.asc(),
        "name_desc": Dish.name.desc(),
        "price": Dish.price.asc(),
        "price_desc": Dish.price.desc(),
        "rating": Dish.rating.desc().nulls_last(),
        "spice_level": Dish.spice_level.asc(),
        "prep_minutes": Dish.prep_minutes.asc(),
    }
    # names, prices and ratings repeat: without a tie-breaker, pages overlap
    stmt = stmt.order_by(sort_map.get(sort, Dish.name.asc()), Dish.source_id, Dish.id)
    stmt = stmt.limit(limit).offset(offset)

    return list(session.scalars(stmt)), total


def get_dish_with_restaurant(session: Session, dish: Dish) -> Dish:
    """Ensure dish.restaurant is loaded for response serialization."""
    if "restaurant" not in dish.__dict__:
        session.refresh(dish, attribute_names=["restaurant"])
    return dish
