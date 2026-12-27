"""Coupon rules. Every discount is worked out here, on the server.

A discount applies to the items subtotal, never to the delivery fee. A
cancelled order gives the use back.
"""

import uuid
from datetime import datetime, timezone
from decimal import ROUND_DOWN, Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.offer import Coupon, CouponRedemption
from app.models.order import Order
from app.models.user import User

ZERO = Decimal("0")


def normalize(code: str) -> str:
    return (code or "").strip().upper()


def find(session: Session, code: str) -> Coupon | None:
    return session.scalar(select(Coupon).where(Coupon.code == normalize(code)))


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def _uses(session: Session, coupon: Coupon, user_id: uuid.UUID | None = None) -> int:
    query = (
        select(func.count(CouponRedemption.id))
        .join(Order, Order.id == CouponRedemption.order_id)
        .where(CouponRedemption.coupon_id == coupon.id, Order.status != "cancelled")
    )
    if user_id is not None:
        query = query.where(CouponRedemption.user_id == user_id)
    return session.scalar(query) or 0


def unusable_reason(session: Session, coupon: Coupon, user: User) -> str | None:
    """Why this user cannot use the coupon at all, ignoring the cart."""
    now = datetime.now(timezone.utc)
    if not coupon.is_active:
        return "This coupon is no longer active."
    if coupon.starts_at and _aware(coupon.starts_at) > now:
        return "This coupon is not active yet."
    if coupon.expires_at and _aware(coupon.expires_at) <= now:
        return "This coupon has expired."
    if _uses(session, coupon, user.id) >= coupon.per_user_limit:
        return "You have already used this coupon."
    if coupon.total_limit is not None and _uses(session, coupon) >= coupon.total_limit:
        return "This coupon has been fully claimed."
    return None


def rejection(session: Session, coupon: Coupon, user: User, subtotal: Decimal) -> str | None:
    """Why the coupon cannot be applied to a cart of `subtotal`; None if it can."""
    reason = unusable_reason(session, coupon, user)
    if reason:
        return reason
    if subtotal <= 0:
        return "Add dishes to your cart first."
    if subtotal < coupon.min_order_amount:
        return (f"Add ₹{coupon.min_order_amount - subtotal:.2f} more to use this coupon "
                f"(minimum ₹{coupon.min_order_amount:.2f}).")
    return None


def discount_for(coupon: Coupon, subtotal: Decimal) -> Decimal:
    if coupon.discount_type == "percent":
        amount = subtotal * coupon.value / Decimal("100")
    else:
        amount = coupon.value
    if coupon.max_discount is not None:
        amount = min(amount, coupon.max_discount)
    return max(ZERO, min(amount, subtotal)).quantize(Decimal("0.01"), rounding=ROUND_DOWN)


def list_offers(session: Session, user: User, subtotal: Decimal) -> list[dict]:
    """Coupons the user could use now, with what is missing for this cart."""
    offers = []
    for coupon in session.scalars(
        select(Coupon).where(Coupon.is_active).order_by(Coupon.min_order_amount, Coupon.code)
    ):
        if unusable_reason(session, coupon, user):
            continue
        reason = rejection(session, coupon, user, subtotal)
        offers.append({
            "code": coupon.code, "description": coupon.description,
            "discount_type": coupon.discount_type, "value": coupon.value,
            "max_discount": coupon.max_discount,
            "min_order_amount": coupon.min_order_amount,
            "expires_at": coupon.expires_at,
            "eligible": reason is None, "reason": reason,
        })
    return offers


def history(session: Session, user: User) -> list[dict]:
    rows = session.execute(
        select(CouponRedemption, Order.status)
        .join(Order, Order.id == CouponRedemption.order_id)
        .where(CouponRedemption.user_id == user.id)
        .order_by(CouponRedemption.created_at.desc())
        .limit(50)
    ).all()
    return [
        {"code": r.code, "order_id": r.order_id, "discount_amount": r.discount_amount,
         "created_at": r.created_at, "order_status": status}
        for r, status in rows
    ]
