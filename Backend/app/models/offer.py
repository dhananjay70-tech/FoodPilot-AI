"""Coupons, the coupon applied to a cart, and where each was used."""

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean, CheckConstraint, DateTime, ForeignKey, Integer, Numeric, String,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin, UUIDPrimaryKeyMixin
from app.models.user import FOOTPILOT_SCHEMA


class Coupon(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A discount configured by the operator (`python -m app.seed.coupons`)."""

    __tablename__ = "coupons"
    __table_args__ = (
        CheckConstraint("discount_type IN ('percent', 'flat')", name="ck_coupons_type"),
        CheckConstraint("value > 0 AND (discount_type <> 'percent' OR value <= 100)",
                        name="ck_coupons_value"),
        CheckConstraint("min_order_amount >= 0 AND per_user_limit > 0", name="ck_coupons_limits"),
        {"schema": FOOTPILOT_SCHEMA},
    )

    code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)  # upper case
    description: Mapped[str] = mapped_column(String(200), nullable=False)
    discount_type: Mapped[str] = mapped_column(String(10), nullable=False)
    value: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    max_discount: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    min_order_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=0, nullable=False)
    starts_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    per_user_limit: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    total_limit: Mapped[int | None] = mapped_column(Integer)


class CartCoupon(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """The one coupon applied to a cart."""

    __tablename__ = "cart_coupons"
    __table_args__ = {"schema": FOOTPILOT_SCHEMA}

    cart_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey(f"{FOOTPILOT_SCHEMA}.carts.id", ondelete="CASCADE"), unique=True, nullable=False)
    coupon_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey(f"{FOOTPILOT_SCHEMA}.coupons.id", ondelete="CASCADE"), index=True, nullable=False)

    coupon: Mapped[Coupon] = relationship()


class CouponRedemption(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A discount given on an order. One per order."""

    __tablename__ = "coupon_redemptions"
    __table_args__ = {"schema": FOOTPILOT_SCHEMA}

    # RESTRICT: a used coupon is disabled, never deleted
    coupon_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey(f"{FOOTPILOT_SCHEMA}.coupons.id", ondelete="RESTRICT"), index=True, nullable=False)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey(f"{FOOTPILOT_SCHEMA}.users.id", ondelete="CASCADE"), index=True, nullable=False)
    order_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey(f"{FOOTPILOT_SCHEMA}.orders.id", ondelete="CASCADE"), unique=True, nullable=False)
    code: Mapped[str] = mapped_column(String(40), nullable=False)
    discount_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
