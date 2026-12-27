"""Cart routes — all endpoints require authentication and are user-scoped."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.user import User
from app.schemas.commerce import (
    CartItemAdd,
    CartItemOut,
    CartItemUpdate,
    CartOut,
    EtaOut,
    RestaurantSubtotal,
)
from app.schemas.offer import CouponApply
from app.services import cart_service, eta_service
from app.services.cart_service import CartError

router = APIRouter(prefix="/api/v1/cart", tags=["cart"])


def _cart_out(payload: dict) -> CartOut:
    return CartOut(
        id=payload["id"],
        items=[CartItemOut.model_validate(i) for i in payload["items"]],
        restaurant_subtotals=[
            RestaurantSubtotal.model_validate(r)
            for r in payload["restaurant_subtotals"]
        ],
        items_subtotal=payload["items_subtotal"],
        delivery_fee=payload["delivery_fee"],
        discount_amount=payload["discount_amount"],
        coupon=payload["coupon"],
        coupon_error=payload["coupon_error"],
        grand_total=payload["grand_total"],
        item_count=payload["item_count"],
        budget=payload.get("budget"),
        budget_exceeded=payload.get("budget_exceeded", False),
    )


def _handle(fn, *args, **kwargs) -> CartOut:
    try:
        return _cart_out(fn(*args, **kwargs))
    except CartError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from None


@router.get("", response_model=CartOut)
def get_cart(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartOut:
    """Return the authenticated user's cart (created empty if none exists)."""
    return _cart_out(cart_service.get_cart(db, current_user))


@router.post("/items", response_model=CartOut, status_code=201)
def add_item(
    payload: CartItemAdd,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartOut:
    """Add a dish to the cart. `dish_id` accepts UUID or source_id (e.g. 'D0001').

    If the dish is already in the cart its quantity is incremented.
    Dishes from closed restaurants are rejected.
    """
    return _handle(
        cart_service.add_item, db, current_user, payload.dish_id, payload.quantity
    )


@router.put("/items/{item_id}", response_model=CartOut)
def update_item(
    item_id: uuid.UUID,
    payload: CartItemUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartOut:
    """Set an item's quantity (positive integer). Use DELETE to remove."""
    return _handle(
        cart_service.update_item, db, current_user, item_id, payload.quantity
    )


@router.delete("/items/{item_id}", response_model=CartOut)
def remove_item(
    item_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartOut:
    """Remove a single item from the cart."""
    return _handle(cart_service.remove_item, db, current_user, item_id)


@router.delete("", response_model=CartOut)
def clear_cart(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartOut:
    """Remove all items from the cart."""
    return _handle(cart_service.clear_cart, db, current_user)


@router.post("/coupon", response_model=CartOut)
def apply_coupon(
    payload: CouponApply,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartOut:
    """Apply a coupon; refused with the reason if the cart does not qualify."""
    return _handle(cart_service.apply_coupon, db, current_user, payload.code)


@router.delete("/coupon", response_model=CartOut)
def remove_coupon(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartOut:
    return _handle(cart_service.remove_coupon, db, current_user)


@router.get("/eta", response_model=EtaOut)
def cart_eta(
    lat: float | None = Query(default=None, ge=-90, le=90),
    lng: float | None = Query(default=None, ge=-180, le=180),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EtaOut:
    """Estimated delivery time for the current cart (an estimate).

    Multi-restaurant carts report the worst-case restaurant ETA. Pass customer
    `lat`/`lng` for distance-based estimates; otherwise `approximate: true`.
    """
    cart = cart_service.get_or_create_cart(db, current_user)
    result = eta_service.estimate_cart_eta(db, cart, lat, lng)
    if result is None:
        raise HTTPException(status_code=409, detail="Cart is empty")
    return EtaOut.model_validate(result)
