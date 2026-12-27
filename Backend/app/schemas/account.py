"""Schemas for favorites, saved addresses and reorder."""

import uuid

from pydantic import BaseModel, Field, field_validator

from app.schemas.commerce import CartOut, DishOut, RestaurantOut


class FavoriteDishOut(DishOut):
    restaurant_name: str


class FavoritesOut(BaseModel):
    restaurants: list[RestaurantOut]
    dishes: list[FavoriteDishOut]


class AddressIn(BaseModel):
    label: str = Field(min_length=1, max_length=40)
    address_line: str = Field(min_length=1, max_length=500)
    locality: str | None = Field(default=None, max_length=120)
    city: str = Field(min_length=1, max_length=100)
    make_default: bool = False

    @field_validator("label", "address_line", "city", "locality", mode="before")
    @classmethod
    def _trim(cls, value):
        return (value.strip() or None) if isinstance(value, str) else value


class AddressOut(BaseModel):
    id: uuid.UUID
    label: str
    address_line: str
    locality: str | None = None
    city: str
    is_default: bool

    model_config = {"from_attributes": True}


class SkippedItem(BaseModel):
    name: str
    reason: str


class ReorderOut(BaseModel):
    added: list[str]
    skipped: list[SkippedItem]
    cart: CartOut
