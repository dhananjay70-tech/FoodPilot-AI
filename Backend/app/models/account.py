"""Per-user saved data: favorites and delivery addresses."""

import uuid

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Index, String, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin, UUIDPrimaryKeyMixin
from app.models.restaurant import Dish, Restaurant
from app.models.user import FOOTPILOT_SCHEMA


def _fk(target: str) -> ForeignKey:
    return ForeignKey(f"{FOOTPILOT_SCHEMA}.{target}.id", ondelete="CASCADE")


class Favorite(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """One saved restaurant or one saved dish."""

    __tablename__ = "favorites"
    __table_args__ = (
        CheckConstraint("(restaurant_id IS NULL) <> (dish_id IS NULL)", name="ck_favorites_one_target"),
        UniqueConstraint("user_id", "restaurant_id", name="uq_favorites_user_restaurant"),
        UniqueConstraint("user_id", "dish_id", name="uq_favorites_user_dish"),
        {"schema": FOOTPILOT_SCHEMA},
    )

    user_id: Mapped[uuid.UUID] = mapped_column(_fk("users"), nullable=False)
    restaurant_id: Mapped[uuid.UUID | None] = mapped_column(_fk("restaurants"), index=True)
    dish_id: Mapped[uuid.UUID | None] = mapped_column(_fk("dishes"), index=True)

    restaurant: Mapped[Restaurant | None] = relationship()
    dish: Mapped[Dish | None] = relationship()


class UserAddress(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A saved delivery address. At most one per user is the default."""

    __tablename__ = "user_addresses"
    __table_args__ = (
        Index("uq_user_addresses_default", "user_id", unique=True,
              postgresql_where=text("is_default")),
        {"schema": FOOTPILOT_SCHEMA},
    )

    user_id: Mapped[uuid.UUID] = mapped_column(_fk("users"), index=True, nullable=False)
    label: Mapped[str] = mapped_column(String(40), nullable=False)
    address_line: Mapped[str] = mapped_column(String(500), nullable=False)
    locality: Mapped[str | None] = mapped_column(String(120))
    city: Mapped[str] = mapped_column(String(100), nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
