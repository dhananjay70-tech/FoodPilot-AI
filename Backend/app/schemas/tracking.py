import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field


class Position(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)


class RiderPosition(Position):
    # admins only: whose position this is, when an order has several riders
    partner_user_id: uuid.UUID | None = None


class PartnerAssignment(BaseModel):
    partner_user_id: uuid.UUID
    partner_name: str | None = Field(default=None, max_length=120)
    # shown to the customer for a call while the order is on its way
    partner_phone: str | None = Field(default=None, max_length=20, pattern=r"^\+?[0-9 \-]{6,20}$")
    vehicle_type: str | None = Field(default=None, max_length=40)
    # default: every restaurant in the order
    restaurant_ids: list[uuid.UUID] | None = None


class PickupDone(BaseModel):
    restaurant_id: uuid.UUID


class StatusChange(BaseModel):
    status: Literal["confirmed", "preparing", "out_for_delivery", "delivered"]


class Point(BaseModel):
    lat: float
    lng: float


class Item(BaseModel):
    name: str
    quantity: int
    line_total: Decimal


class Stop(BaseModel):
    id: uuid.UUID
    name: str
    city: str
    lat: float | None
    lng: float | None
    items: list[Item]
    sequence: int
    of: int
    picked_up: bool
    reason: str | None = None


class Location(BaseModel):
    lat: float
    lng: float
    updated_at: datetime
    stale: bool


class Rider(BaseModel):
    name: str | None
    vehicle_type: str | None
    phone: str | None
    location: Location | None
    delivered_at: datetime | None


class Route(BaseModel):
    available: bool
    from_rider: bool
    distance_km: float | None
    duration_minutes: int | None
    geometry: list[list[float]]
    direct_km: float | None
    reason: str | None


class Eta(BaseModel):
    at: datetime | None
    message: str


class Journey(BaseModel):
    key: str
    rider: Rider | None
    rider_message: str | None
    stops: list[Stop]
    route: Route
    eta: Eta


class Step(BaseModel):
    key: str
    label: str
    state: Literal["done", "current", "todo"]
    at: datetime | None


class TrackingOut(BaseModel):
    order_id: uuid.UUID
    status: str
    placed_at: datetime
    total_amount: Decimal
    delivery_address: str | None
    destination: Point | None
    can_set_destination: bool
    steps: list[Step]
    eta: Eta
    journeys: list[Journey]
    unreachable: list[Stop]
