"""Order routes — checkout, order history, order detail. Auth required."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.user import User
from app.schemas.account import ReorderOut
from app.schemas.commerce import (
    CheckoutRequest,
    OrderItemOut,
    OrderListResponse,
    OrderOut,
    OrderStatsOut,
    RestaurantSubtotal,
)
from app.services import order_service, payment_service
from app.services.order_service import OrderError

router = APIRouter(prefix="/api/v1/orders", tags=["orders"])


def _order_out(payload: dict) -> OrderOut:
    return OrderOut(
        id=payload["id"],
        status=payload["status"],
        items=[OrderItemOut.model_validate(i) for i in payload["items"]],
        restaurant_subtotals=[
            RestaurantSubtotal.model_validate(r)
            for r in payload["restaurant_subtotals"]
        ],
        items_subtotal=payload["items_subtotal"],
        delivery_fee=payload["delivery_fee"],
        discount_amount=payload["discount_amount"],
        coupon_code=payload["coupon_code"],
        total_amount=payload["total_amount"],
        item_count=payload["item_count"],
        created_at=payload["created_at"],
        updated_at=payload["updated_at"],
    )


@router.post("", response_model=OrderOut, status_code=201)
def place_order(
    body: CheckoutRequest | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderOut:
    """Checkout: convert the cart into an order in a single transaction.

    Prices are recalculated server-side, dish names/prices are snapshotted,
    and the cart is cleared only after the order is created. Empty carts and
    closed restaurants are rejected; a second checkout sees an empty cart.
    """
    if body and not payment_service.is_available(body.payment_method):
        raise HTTPException(status_code=400,
                            detail=payment_service.UNAVAILABLE_MESSAGE)
    try:
        order = order_service.place_order(
            db, current_user, expected_total=body.expected_total if body else None)
    except OrderError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from None
    payload = order_service.build_order_payload(db, order)
    return _order_out(payload)


@router.post("/{order_id}/reorder", response_model=ReorderOut)
def reorder(
    order_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ReorderOut:
    """Add a past order's dishes to the cart. Does not place an order."""
    try:
        return ReorderOut.model_validate(order_service.reorder(db, current_user, order_id))
    except OrderError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from None


@router.get("", response_model=OrderListResponse)
def list_orders(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderListResponse:
    """List the authenticated user's orders (newest first)."""
    items, total = order_service.list_orders(db, current_user, limit, offset)
    return OrderListResponse(
        items=[_order_out(o) for o in items],
        total=total, limit=limit, offset=offset,
    )


@router.get("/stats", response_model=OrderStatsOut)
def order_stats(
    tz_offset_minutes: int = Query(default=0, ge=-840, le=840),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderStatsOut:
    """The authenticated user's order count and spending."""
    return OrderStatsOut(**order_service.order_stats(db, current_user, tz_offset_minutes))


@router.get("/{order_id}", response_model=OrderOut)
def get_order(
    order_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderOut:
    """Order detail. Returns 404 for missing or other users' orders."""
    payload = order_service.get_order(db, current_user, order_id)
    if payload is None:
        raise HTTPException(status_code=404, detail="Order not found")
    return _order_out(payload)
