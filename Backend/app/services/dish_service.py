"""Dish/menu discovery business logic (reusable by routes and future MCP tools)."""

import uuid
from decimal import Decimal

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session, selectinload

from app.models.restaurant import Dish, Restaurant

MAX_PAGE_SIZE = 100

DIET_TO_VEG_TYPES = {
    "veg": ("veg",),
    "jain": ("veg",),  # jain handled via jain_friendly flag, not veg_type alone
    "eggetarian": ("veg", "egg"),
    "nonveg": ("veg", "egg", "nonveg"),
}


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
    """Map a user diet preference to allowed veg_type values.

    'jain' maps to veg dishes only; Jain compatibility additionally requires
    the dish's jain_friendly flag — callers must AND that condition in.
    'nonveg' imposes no restriction.
    """
    if diet is None or diet == "nonveg":
        return None
    return DIET_TO_VEG_TYPES.get(diet)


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
    sort: str = "name",
    limit: int = 20,
    offset: int = 0,
) -> tuple[list[Dish], int]:
    """Search/filter/sort/paginate dishes. Returns (items, total).

    `diet` applies the authenticated user's dietary preference:
    - veg/eggetarian/nonveg filter on veg_type
    - jain additionally requires jain_friendly=True (Jain is NOT plain veg)
    """
    limit, offset = _page(limit, offset)

    stmt: Select = select(Dish).options(selectinload(Dish.restaurant))
    count_stmt = select(func.count(Dish.id))

    def apply(cond) -> None:
        nonlocal stmt, count_stmt
        stmt = stmt.where(cond)
        count_stmt = count_stmt.where(cond)

    if q:
        apply(Dish.name.ilike(f"%{q.strip()}%"))
    if restaurant_id is not None:
        apply(Dish.restaurant_id == restaurant_id)
    if veg_type is not None:
        apply(Dish.veg_type == veg_type)
    if jain_only:
        apply(Dish.jain_friendly.is_(True))
    allowed = diet_veg_types(diet)
    if allowed is not None:
        apply(Dish.veg_type.in_(allowed))
        if diet == "jain":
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
    stmt = stmt.order_by(sort_map.get(sort, Dish.name.asc()))
    stmt = stmt.limit(limit).offset(offset)

    return list(session.scalars(stmt)), total


def get_dish_with_restaurant(session: Session, dish: Dish) -> Dish:
    """Ensure dish.restaurant is loaded for response serialization."""
    if "restaurant" not in dish.__dict__:
        session.refresh(dish, attribute_names=["restaurant"])
    return dish
