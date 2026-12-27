"""Pydantic schemas for commerce APIs (restaurants, dishes, cart, orders, ETA)."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, field_validator

# ---------- Shared ----------


class PaginatedMeta(BaseModel):
    total: int
    limit: int
    offset: int


# ---------- Checkout ----------


class CheckoutRequest(BaseModel):
    """Optional POST /orders body. Only the method id is accepted; card and
    UPI details are never collected."""

    payment_method: str = Field(default="cod", max_length=20)
    # the total the user was shown; checkout is refused if it has changed
    expected_total: Decimal | None = None


# ---------- Restaurants ----------


class RestaurantOut(BaseModel):
    id: uuid.UUID
    source_id: str
    name: str
    city: str
    cuisine: str
    description: str | None = None
    lat: Decimal | None = None
    lng: Decimal | None = None
    rating: Decimal | None = None
    open_hours: str | None = None
    is_open: bool
    price_band: int | None = None
    dish_count: int | None = None
    prompt_injection_risk: bool = False

    model_config = {"from_attributes": True}


class RestaurantListResponse(BaseModel):
    items: list[RestaurantOut]
    total: int
    limit: int
    offset: int


# ---------- Dishes ----------


class DishOut(BaseModel):
    id: uuid.UUID
    source_id: str
    restaurant_id: uuid.UUID
    name: str
    veg_type: Literal["veg", "egg", "nonveg"]
    jain_friendly: bool
    spice_level: int
    allergens: list[str]
    price: Decimal
    prep_minutes: int
    rating: Decimal | None = None
    restaurant_is_open: bool | None = None
    restaurant_name: str | None = None

    model_config = {"from_attributes": True}


class DishListResponse(BaseModel):
    items: list[DishOut]
    total: int
    limit: int
    offset: int


# ---------- ETA ----------


class EtaOut(BaseModel):
    restaurant_id: uuid.UUID | None = None
    cart_id: uuid.UUID | None = None
    prep_minutes: int
    travel_minutes: int | None = None
    total_minutes: int
    distance_km: float | None = None
    approximate: bool
    per_restaurant: list["RestaurantEta"] | None = None


class RestaurantEta(BaseModel):
    restaurant_id: uuid.UUID
    restaurant_name: str
    prep_minutes: int
    travel_minutes: int | None = None
    total_minutes: int
    distance_km: float | None = None
    approximate: bool


# ---------- Cart ----------


class CartItemAdd(BaseModel):
    dish_id: str = Field(min_length=1, max_length=64)
    quantity: int = Field(default=1, ge=1, le=99)


class CartItemUpdate(BaseModel):
    quantity: int = Field(ge=1, le=99)


class CartItemOut(BaseModel):
    id: uuid.UUID
    dish_id: uuid.UUID
    dish_source_id: str
    dish_name: str
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: list[str]
    unit_price: Decimal
    quantity: int
    line_total: Decimal
    restaurant_id: uuid.UUID
    restaurant_name: str
    restaurant_is_open: bool


class RestaurantSubtotal(BaseModel):
    restaurant_id: uuid.UUID
    restaurant_name: str
    subtotal: Decimal
    item_count: int


class CartOut(BaseModel):
    id: uuid.UUID
    items: list[CartItemOut]
    restaurant_subtotals: list[RestaurantSubtotal]
    items_subtotal: Decimal
    delivery_fee: Decimal
    discount_amount: Decimal = Decimal("0")
    coupon: dict | None = None  # {code, description}
    coupon_error: str | None = None
    delivery_error: str | None = None
    grand_total: Decimal
    item_count: int
    budget: Decimal | None = None
    budget_exceeded: bool = False

    model_config = {"from_attributes": True}


# ---------- Orders ----------


class OrderItemOut(BaseModel):
    id: uuid.UUID
    dish_id: uuid.UUID
    dish_name: str
    unit_price: Decimal
    quantity: int
    line_total: Decimal
    restaurant_id: uuid.UUID
    restaurant_name: str


class OrderOut(BaseModel):
    id: uuid.UUID
    status: str
    items: list[OrderItemOut]
    restaurant_subtotals: list[RestaurantSubtotal]
    items_subtotal: Decimal
    delivery_fee: Decimal
    discount_amount: Decimal = Decimal("0")
    coupon_code: str | None = None
    total_amount: Decimal
    item_count: int
    created_at: datetime
    updated_at: datetime


class OrderListResponse(BaseModel):
    items: list[OrderOut]
    total: int
    limit: int
    offset: int


# Resolve forward ref for EtaOut.per_restaurant
EtaOut.model_rebuild()


class MonthlySpend(BaseModel):
    month: str  # YYYY-MM in the caller's timezone
    orders: int
    spent: Decimal


class OrderStatsOut(BaseModel):
    order_count: int  # not counting cancelled orders
    cancelled_count: int
    total_spent: Decimal
    total_saved: Decimal = Decimal("0")
    monthly: list[MonthlySpend]
