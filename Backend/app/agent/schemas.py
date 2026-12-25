"""Agent schemas: API contract + internal turn/state types."""

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    """POST /api/v1/agent/chat body."""

    message: str = Field(min_length=1, max_length=4000)
    conversation_id: str | None = None
    # Explicit user approval of the pending order preview. The backend —
    # never the model — decides whether this authorizes place_order.
    confirm_order: bool = False


class ToolCallSummary(BaseModel):
    name: str
    success: bool
    error_code: str | None = None


class ChatResponse(BaseModel):
    conversation_id: str
    message: str
    tool_calls: list[ToolCallSummary] = Field(default_factory=list)
    requires_confirmation: bool = False
    confirmation_id: str | None = None
    order_status: str | None = None


@dataclass
class PendingConfirmation:
    """Order preview awaiting explicit user approval."""

    confirmation_id: str
    grand_total: float | None
    requires_high_value: bool = False
    # set only after place_order returned EXTRA_CONFIRMATION_REQUIRED —
    # the orchestrer's second-ack gate for >₹2000 orders
    extra_confirmation_seen: bool = False
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass
class Conversation:
    """In-memory conversation state scoped to one user."""

    conversation_id: str
    user_id: uuid.UUID
    contents: list = field(default_factory=list)  # google-genai Content turns
    display_history: list[dict] = field(default_factory=list)
    pending_confirmation: PendingConfirmation | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def touch(self) -> None:
        self.updated_at = datetime.now(timezone.utc)
