"""Delivery tracking for one order: where it goes and where the rider is."""

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Numeric, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.base import TimestampMixin, UUIDPrimaryKeyMixin
from app.models.user import FOOTPILOT_SCHEMA


class OrderTracking(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "order_tracking"
    __table_args__ = {"schema": FOOTPILOT_SCHEMA}

    order_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey(f"{FOOTPILOT_SCHEMA}.orders.id", ondelete="CASCADE"), unique=True, nullable=False)
    # copied at checkout, so a later address change does not move this delivery
    dest_lat: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    dest_lng: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    delivery_address: Mapped[str | None] = mapped_column(String(800))
    # when each step really happened: {"confirmed": iso time, ...}
    step_times: Mapped[dict | None] = mapped_column(JSONB)


class OrderRider(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """One delivery partner's part of an order: which pickups, and where they are."""

    __tablename__ = "order_riders"
    __table_args__ = (
        UniqueConstraint("order_id", "partner_user_id", name="uq_order_riders_order_partner"),
        {"schema": FOOTPILOT_SCHEMA},
    )

    order_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey(f"{FOOTPILOT_SCHEMA}.orders.id", ondelete="CASCADE"), index=True, nullable=False)
    partner_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey(f"{FOOTPILOT_SCHEMA}.users.id", ondelete="CASCADE"), index=True, nullable=False)
    name: Mapped[str | None] = mapped_column(String(120))
    phone: Mapped[str | None] = mapped_column(String(20))
    vehicle_type: Mapped[str | None] = mapped_column(String(40))
    # only ever written by the location endpoint; never estimated
    lat: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    lng: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    location_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    restaurant_ids: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    picked_up: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
