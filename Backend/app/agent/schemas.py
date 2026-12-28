"""Agent schemas: API contract + internal turn/state types."""

import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    """POST /api/v1/agent/chat body."""

    message: str = Field(min_length=1, max_length=4000)
    conversation_id: str | None = None
    # Explicit user approval of the pending order preview. The backend —
    # never the model — decides whether this authorizes place_order.
    confirm_order: bool = False
    # which preview (and which approval step) the user was looking at; a
    # mismatch with the pending one never places an order. step 0 = none.
    confirmation_id: str | None = Field(default=None, max_length=128)
    confirmation_step: int | None = Field(default=None, ge=0, le=2)
    # spoken messages need a more explicit phrase to approve an order
    input_mode: Literal["text", "voice"] = "text"
    # client-chosen id used to interrupt this turn
    request_id: str | None = Field(default=None, max_length=64)


class InterruptRequest(BaseModel):
    """POST /api/v1/agent/interrupt body."""

    request_id: str = Field(min_length=1, max_length=64)


class SpeakRequest(BaseModel):
    """POST /api/v1/agent/speak body."""

    text: str = Field(min_length=1, max_length=2500)
    language: Literal["en", "hi", "hinglish"] = "en"


class ToolCallSummary(BaseModel):
    name: str
    success: bool
    error_code: str | None = None


# --- Structured result cards (p10) ---------------------------------------
# Whitelisted projections of real MCP tool payloads — never raw tool
# output, never internal UUIDs, descriptions, or user data.

class DishResult(BaseModel):
    dish_id: str            # dataset source_id, e.g. 'D0001'
    name: str
    price: float
    rating: float | None = None
    veg_type: str | None = None
    jain_friendly: bool = False
    spice_level: int | None = None
    allergens: list[str] = Field(default_factory=list)
    eligible: bool | None = None          # per-user diet/allergen check
    ineligible_reason: str | None = None


class RestaurantResult(BaseModel):
    restaurant_id: str     # dataset source_id, e.g. 'R001'
    name: str
    city: str | None = None
    cuisine: str | None = None
    rating: float | None = None
    price_band: int | str | None = None   # dataset uses 1-3 tiers
    is_open: bool = True
    eta_minutes: int | None = None        # filled by eta_service when available
    dishes: list[DishResult] = Field(default_factory=list)


class AgentResults(BaseModel):
    """Recommendation cards derived from this turn's tool results."""
    restaurants: list[RestaurantResult] = Field(default_factory=list)


# --- Order cards -----------------------------------------------------------
# Display-only projections of real preview_order / order tool payloads.

class OrderLine(BaseModel):
    name: str
    quantity: int
    line_total: float
    restaurant_name: str | None = None


class OrderPreviewSummary(BaseModel):
    """The summary the pending confirmation is bound to."""
    items: list[OrderLine] = Field(default_factory=list)
    items_subtotal: float
    delivery_fee: float
    discount_amount: float = 0
    coupon_code: str | None = None
    grand_total: float
    expires_at: str | None = None
    requires_second_confirmation: bool = False


class OrderSummary(BaseModel):
    """An order placed, tracked, cancelled or listed during this turn."""
    id: str
    status: str
    created_at: str | None = None
    items: list[OrderLine] = Field(default_factory=list)
    items_subtotal: float
    delivery_fee: float
    discount_amount: float = 0
    coupon_code: str | None = None
    total_amount: float


class CartSummary(BaseModel):
    """The cart as the last cart tool of this turn left it."""
    items: list[OrderLine] = Field(default_factory=list)
    items_subtotal: float = 0
    delivery_fee: float = 0
    discount_amount: float = 0
    coupon_code: str | None = None
    grand_total: float = 0


class ChatResponse(BaseModel):
    conversation_id: str
    message: str
    tool_calls: list[ToolCallSummary] = Field(default_factory=list)
    results: AgentResults | None = None
    requires_confirmation: bool = False
    confirmation_id: str | None = None
    confirmation_step: int | None = None  # 2 = high-value second approval
    order_status: str | None = None
    order_preview: OrderPreviewSummary | None = None
    order: OrderSummary | None = None
    cart: CartSummary | None = None
    orders: list[OrderSummary] = Field(default_factory=list)  # order history
    # set while the reply is asking whether to cancel this order
    cancel_confirmation: OrderSummary | None = None
    language: str = "en"        # 'en' | 'hi' | 'hinglish'
    interrupted: bool = False


@dataclass
class PendingConfirmation:
    """Order preview awaiting explicit user approval."""

    confirmation_id: str
    grand_total: float | None
    requires_high_value: bool = False
    # set only after place_order returned EXTRA_CONFIRMATION_REQUIRED —
    # the orchestrer's second-ack gate for >₹2000 orders
    extra_confirmation_seen: bool = False
    # True only while the last reply was asking for this approval, so that
    # a bare "yes" to some other question never places the order
    awaiting_reply: bool = True
    preview: OrderPreviewSummary | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass
class PendingCancellation:
    """Order the user was just asked to confirm cancelling."""

    order_id: str
    order: OrderSummary


@dataclass
class Conversation:
    """In-memory conversation state scoped to one user."""

    conversation_id: str
    user_id: uuid.UUID
    contents: list = field(default_factory=list)  # google-genai Content turns
    display_history: list[dict] = field(default_factory=list)
    pending_confirmation: PendingConfirmation | None = None
    pending_cancellation: PendingCancellation | None = None
    # the last thing done here was placing an order: another "order kar do"
    # or "ok" is a repeat, not a request to order the same food again
    order_just_placed: bool = False
    language: str = "en"
    lock: threading.Lock = field(default_factory=threading.Lock, repr=False)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def touch(self) -> None:
        self.updated_at = datetime.now(timezone.utc)
