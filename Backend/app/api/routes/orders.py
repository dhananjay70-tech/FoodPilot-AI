"""Order routes — checkout, order history, order detail. Auth required."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.user import User
from app.schemas.commerce import (
    OrderItemOut,
    OrderListResponse,
    OrderOut,
    RestaurantSubtotal,
)
from app.services import order_service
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
        total_amount=payload["total_amount"],
        item_count=payload["item_count"],
        created_at=payload["created_at"],
        updated_at=payload["updated_at"],
    )


@router.post("", response_model=OrderOut, status_code=201)
def place_order(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderOut:
    """Checkout: convert the cart into an order in a single transaction.

    Prices are recalculated server-side, dish names/prices are snapshotted,
    and the cart is cleared only after the order is created. Empty carts and
    closed restaurants are rejected; a second checkout sees an empty cart.
    """
    try:
        order = order_service.place_order(db, current_user)
    except OrderError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from None
    payload = order_service.build_order_payload(db, order)
    return _order_out(payload)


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
