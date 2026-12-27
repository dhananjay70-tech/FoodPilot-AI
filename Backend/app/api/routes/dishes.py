"""Dish discovery routes — public read-only endpoints."""

import uuid
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_optional_user
from app.core.database import get_db
from app.guardrails import allergens as allergen_rules
from app.models.user import User
from app.schemas.auth import DIET_VALUES
from app.schemas.commerce import DishListResponse, DishOut
from app.services import dish_service

router = APIRouter(prefix="/api/v1/dishes", tags=["dishes"])

_DISH_SORTS = ("name", "name_desc", "price", "price_desc",
               "rating", "spice_level", "prep_minutes")


def _dish_out(dish) -> DishOut:
    rest = dish.restaurant if "restaurant" in dish.__dict__ else None
    return DishOut(
        **{c.name: getattr(dish, c.name) for c in dish.__table__.columns},
        restaurant_is_open=rest.is_open if rest else None,
        restaurant_name=rest.name if rest else None,
    )


@router.get("", response_model=DishListResponse)
def list_dishes(
    q: str | None = Query(default=None, max_length=100),
    restaurant_id: str | None = Query(default=None, max_length=64),
    veg_type: str | None = Query(default=None),
    jain_only: bool = False,
    min_spice: int | None = Query(default=None, ge=0, le=5),
    max_spice: int | None = Query(default=None, ge=0, le=5),
    min_price: Decimal | None = Query(default=None, ge=0),
    max_price: Decimal | None = Query(default=None, ge=0),
    open_only: bool = False,
    cuisine: str | None = Query(default=None, max_length=100),
    city: str | None = Query(default=None, max_length=100),
    allergens: str | None = Query(
        default=None,
        description="Comma-separated allergens to exclude (e.g. 'peanut,dairy')",
    ),
    sort: str = Query(default="name"),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    diet: str | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_user),
) -> DishListResponse:
    """Search and filter dishes.

    Optional `diet` query param (veg|jain|eggetarian|nonveg) applies dietary
    filtering; when omitted, the authenticated user's profile diet is used if
    a valid token is supplied. Jain diet requires jain_friendly dishes.
    """
    if veg_type is not None and veg_type not in ("veg", "egg", "nonveg"):
        raise HTTPException(status_code=422, detail="veg_type must be veg|egg|nonveg")
    if diet is not None and diet not in DIET_VALUES:
        raise HTTPException(status_code=422, detail=f"diet must be one of {DIET_VALUES}")
    if sort not in _DISH_SORTS:
        raise HTTPException(status_code=422, detail=f"sort must be one of {_DISH_SORTS}")

    # Resolve restaurant_id (UUID or source_id like R001)
    rest_uuid: uuid.UUID | None = None
    if restaurant_id:
        from app.services.restaurant_service import resolve_restaurant

        rest = resolve_restaurant(db, restaurant_id)
        if rest is None:
            raise HTTPException(status_code=404, detail="Restaurant not found")
        rest_uuid = rest.id

    # Diet: explicit query param wins; else use profile diet of logged-in user
    effective_diet = diet
    profile = current_user.profile if current_user is not None else None
    if effective_diet is None and profile is not None and profile.diet in DIET_VALUES:
        effective_diet = profile.diet

    # Allergens: explicit param wins; else exclude the caller's profile
    # allergens when authenticated (declared tags only — not an allergy-safety claim)
    if allergens is not None:
        excluded = sorted(allergen_rules.normalize_allergens(allergens.split(",")))
    elif profile is not None:
        excluded = sorted(allergen_rules.normalize_allergens(profile.allergens))
    else:
        excluded = None

    items, total = dish_service.list_dishes(
        db, q=q, restaurant_id=rest_uuid, veg_type=veg_type,
        jain_only=jain_only, diet=effective_diet, min_spice=min_spice,
        max_spice=max_spice, min_price=min_price, max_price=max_price,
        open_only=open_only, cuisine=cuisine, city=city, excluded_allergens=excluded,
        sort=sort, limit=limit, offset=offset,
    )
    return DishListResponse(
        items=[_dish_out(d) for d in items],
        total=total, limit=min(limit, 100), offset=offset,
    )


@router.get("/{dish_id}", response_model=DishOut)
def get_dish(
    dish_id: str, db: Session = Depends(get_db)
) -> DishOut:
    """Dish detail. Accepts UUID or dataset source_id (e.g. 'D0001')."""
    dish = dish_service.resolve_dish(db, dish_id)
    if dish is None:
        raise HTTPException(status_code=404, detail="Dish not found")
    dish_service.get_dish_with_restaurant(db, dish)
    return _dish_out(dish)
