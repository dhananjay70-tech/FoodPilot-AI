"""Restaurant discovery routes — public read-only endpoints."""

from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.auth import DIET_VALUES
from app.schemas.commerce import (
    DishListResponse,
    DishOut,
    EtaOut,
    RestaurantListResponse,
    RestaurantOut,
)
from app.services import dish_service, eta_service, restaurant_service

router = APIRouter(prefix="/api/v1/restaurants", tags=["restaurants"])

_SORTS = ("name", "name_desc", "rating", "rating_asc",
          "price_band", "price_band_desc", "city")


def _dish_out(dish) -> DishOut:
    rest = dish.restaurant if "restaurant" in dish.__dict__ else None
    return DishOut(
        **{c.name: getattr(dish, c.name) for c in dish.__table__.columns},
        restaurant_is_open=rest.is_open if rest else None,
    )


@router.get("", response_model=RestaurantListResponse)
def list_restaurants(
    q: str | None = Query(default=None, max_length=100),
    city: str | None = Query(default=None, max_length=100),
    cuisine: str | None = Query(default=None, max_length=100),
    veg_only: bool = False,
    price_band: int | None = Query(default=None, ge=1, le=4),
    min_rating: Decimal | None = Query(default=None, ge=0, le=5),
    is_open: bool | None = None,
    sort: str = Query(default="name"),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> RestaurantListResponse:
    """Search and filter restaurants with pagination."""
    if sort not in _SORTS:
        raise HTTPException(status_code=422, detail=f"sort must be one of {_SORTS}")
    items, total = restaurant_service.list_restaurants(
        db, q=q, city=city, cuisine=cuisine, veg_only=veg_only,
        price_band=price_band, min_rating=min_rating, is_open=is_open,
        sort=sort, limit=limit, offset=offset,
    )
    return RestaurantListResponse(
        items=[RestaurantOut.model_validate(r) for r in items],
        total=total, limit=min(limit, 100), offset=offset,
    )


@router.get("/cuisines", response_model=list[str])
def list_cuisines(db: Session = Depends(get_db)) -> list[str]:
    """Cuisines present in the catalog."""
    return restaurant_service.list_cuisines(db)


@router.get("/{restaurant_id}", response_model=RestaurantOut)
def get_restaurant(
    restaurant_id: str, db: Session = Depends(get_db)
) -> RestaurantOut:
    """Restaurant detail. Accepts UUID or dataset source_id (e.g. 'R001')."""
    restaurant = restaurant_service.get_restaurant(db, restaurant_id)
    if restaurant is None:
        raise HTTPException(status_code=404, detail="Restaurant not found")
    return RestaurantOut.model_validate(restaurant)


@router.get("/{restaurant_id}/dishes", response_model=DishListResponse)
def list_restaurant_dishes(
    restaurant_id: str,
    q: str | None = Query(default=None, max_length=100),
    veg_type: str | None = Query(default=None),
    jain_only: bool = False,
    min_spice: int | None = Query(default=None, ge=0, le=5),
    max_spice: int | None = Query(default=None, ge=0, le=5),
    min_price: Decimal | None = Query(default=None, ge=0),
    max_price: Decimal | None = Query(default=None, ge=0),
    sort: str = Query(default="name"),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    diet: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> DishListResponse:
    """Menu for one restaurant with dish filters and pagination."""
    restaurant = restaurant_service.get_restaurant(db, restaurant_id)
    if restaurant is None:
        raise HTTPException(status_code=404, detail="Restaurant not found")
    if veg_type is not None and veg_type not in ("veg", "egg", "nonveg"):
        raise HTTPException(status_code=422, detail="veg_type must be veg|egg|nonveg")
    if diet is not None and diet not in DIET_VALUES:
        raise HTTPException(status_code=422, detail=f"diet must be one of {DIET_VALUES}")
    items, total = dish_service.list_dishes(
        db, restaurant_id=restaurant.id, q=q, veg_type=veg_type,
        jain_only=jain_only, diet=diet, min_spice=min_spice,
        max_spice=max_spice, min_price=min_price, max_price=max_price,
        sort=sort, limit=limit, offset=offset,
    )
    return DishListResponse(
        items=[_dish_out(d) for d in items],
        total=total, limit=min(limit, 100), offset=offset,
    )


@router.get("/{restaurant_id}/eta", response_model=EtaOut)
def restaurant_eta(
    restaurant_id: str,
    lat: float | None = Query(default=None, ge=-90, le=90),
    lng: float | None = Query(default=None, ge=-180, le=180),
    db: Session = Depends(get_db),
) -> EtaOut:
    """Estimated delivery time for this restaurant (an estimate, not a guarantee).

    Pass customer `lat`/`lng` for a distance-based estimate; without them a
    documented fallback estimate is returned with `approximate: true`.
    """
    result = eta_service.estimate_restaurant_eta(db, restaurant_id, lat, lng)
    if result is None:
        raise HTTPException(status_code=404, detail="Restaurant not found")
    return EtaOut.model_validate(result)
