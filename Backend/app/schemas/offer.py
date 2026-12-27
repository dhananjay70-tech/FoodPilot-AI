import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field


class CouponApply(BaseModel):
    code: str = Field(min_length=1, max_length=40)


class OfferOut(BaseModel):
    code: str
    description: str
    discount_type: str
    value: Decimal
    max_discount: Decimal | None = None
    min_order_amount: Decimal
    expires_at: datetime | None = None
    eligible: bool
    reason: str | None = None


class RedemptionOut(BaseModel):
    code: str
    order_id: uuid.UUID
    discount_amount: Decimal
    created_at: datetime
    order_status: str


class OffersOut(BaseModel):
    offers: list[OfferOut]
    history: list[RedemptionOut]
