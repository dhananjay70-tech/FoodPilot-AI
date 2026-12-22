"""Order-confirmation business logic (preview -> confirm -> checkout).

Lifecycle:
1. `create_confirmation` — issued by preview_order; binds user_id, a
   cart fingerprint (dish ids + quantities + unit prices + restaurant ids),
   the displayed total, an expiry, and a single-use random token. Only the
   SHA-256 hash of the token is stored.
2. `get_valid_confirmation` — validates ownership, status and expiry.
3. `consume_confirmation` — atomic pending -> consumed flip; replay and
   concurrent use are rejected by the UPDATE's rowcount.

The cart fingerprint makes any cart change invalidate the confirmation:
the caller recomputes it at checkout and compares.
"""

import hashlib
import json
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.order import OrderConfirmation
from app.models.user import User

# Orders above this grand total require a second explicit confirmation.
BIG_ORDER_THRESHOLD = Decimal("2000")

CONFIRMATION_TTL_SECONDS = 300  # 5 minutes


class ConfirmationError(Exception):
    def __init__(self, message: str, code: str = "confirmation_error"):
        super().__init__(message)
        self.message = message
        self.code = code


def cart_fingerprint(items: list[dict]) -> str:
    """Stable hash of cart contents: dish ids, quantities, unit prices,
    restaurant ids. Any change produces a different fingerprint."""
    canonical = sorted(
        (
            {
                "dish_id": str(i["dish_id"]),
                "quantity": i["quantity"],
                "unit_price": str(i["unit_price"]),
                "restaurant_id": str(i["restaurant_id"]),
            }
            for i in items
        ),
        key=lambda d: d["dish_id"],
    )
    return hashlib.sha256(json.dumps(canonical, sort_keys=True).encode()).hexdigest()


def create_confirmation(
    session: Session,
    user: User,
    cart_items: list[dict],
    total_amount: Decimal,
    ttl_seconds: int = CONFIRMATION_TTL_SECONDS,
) -> tuple[str, OrderConfirmation]:
    """Create a pending confirmation. Returns (raw_token, record).

    The raw token is returned once and never stored — only its SHA-256 hash
    is persisted.
    """
    raw_token = "cnf_" + secrets.token_urlsafe(32)
    record = OrderConfirmation(
        token_hash=hashlib.sha256(raw_token.encode()).hexdigest(),
        user_id=user.id,
        cart_fingerprint=cart_fingerprint(cart_items),
        total_amount=total_amount,
        status="pending",
        expires_at=datetime.now(timezone.utc) + timedelta(seconds=ttl_seconds),
    )
    session.add(record)
    session.commit()
    session.refresh(record)
    return raw_token, record


def _hash(token: str) -> str:
    return hashlib.sha256(token.strip().encode()).hexdigest()


def get_valid_confirmation(
    session: Session, user: User, token: str
) -> OrderConfirmation:
    """Return the confirmation or raise ConfirmationError.

    Checks: exists, belongs to user, pending, not expired.
    """
    record = session.scalar(
        select(OrderConfirmation).where(
            OrderConfirmation.token_hash == _hash(token)
        )
    )
    if record is None or record.user_id != user.id:
        raise ConfirmationError("Confirmation not found", code="not_found")
    if record.status != "pending":
        raise ConfirmationError(
            "Confirmation has already been used or invalidated",
            code="already_consumed",
        )
    expires = record.expires_at
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=timezone.utc)
    if expires <= datetime.now(timezone.utc):
        record.status = "invalidated"
        session.commit()
        raise ConfirmationError("Confirmation has expired", code="expired")
    return record


def fingerprint_matches(record: OrderConfirmation, cart_items: list[dict]) -> bool:
    return record.cart_fingerprint == cart_fingerprint(cart_items)


def consume_confirmation(session: Session, record: OrderConfirmation) -> None:
    """Atomically mark the confirmation consumed. Raises if already used."""
    result = session.execute(
        update(OrderConfirmation)
        .where(
            OrderConfirmation.id == record.id,
            OrderConfirmation.status == "pending",
        )
        .values(status="consumed", consumed_at=datetime.now(timezone.utc))
    )
    if result.rowcount != 1:
        raise ConfirmationError(
            "Confirmation has already been used", code="already_consumed"
        )
    session.commit()


def invalidate_confirmation(session: Session, record: OrderConfirmation) -> None:
    """Mark a confirmation invalid (e.g. cart changed after preview)."""
    record.status = "invalidated"
    session.commit()


def mark_big_order_acknowledged(session: Session, record: OrderConfirmation) -> None:
    record.big_order_acknowledged = True
    session.commit()


def requires_big_order_confirmation(total: Decimal) -> bool:
    return total > BIG_ORDER_THRESHOLD
