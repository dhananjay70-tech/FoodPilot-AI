"""Offers — configured coupons and the user's own redemption history."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.user import User
from app.schemas.offer import OffersOut
from app.services import cart_service, coupon_service

router = APIRouter(prefix="/api/v1/offers", tags=["offers"])


@router.get("", response_model=OffersOut)
def list_offers(
    current_user: User = Depends(get_current_user), db: Session = Depends(get_db),
) -> OffersOut:
    subtotal = cart_service.get_cart(db, current_user)["items_subtotal"]
    return OffersOut(
        offers=coupon_service.list_offers(db, current_user, subtotal),
        history=coupon_service.history(db, current_user),
    )
