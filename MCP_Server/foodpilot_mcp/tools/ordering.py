"""Ordering tools: preview_order, place_order, track_order, cancel_order.

preview_order creates NO order — it returns an order summary plus a
single-use confirmation_id (5-minute TTL, persisted in
foodpilot.order_confirmations). place_order consumes that confirmation
exactly once, re-validates everything server-side, then delegates to the
existing transactional checkout.
"""

import uuid
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.models.restaurant import Restaurant
from app.services import cart_service, confirmation_service, eta_service, order_service
from app.services.cart_service import CartError
from app.services.confirmation_service import (
    BIG_ORDER_THRESHOLD,
    ConfirmationError,
)
from app.services.order_service import OrderError
from app.models.user import User

from ..config import config
from ..context import get_current_user
from ..errors import fail, ok, safe_error
from ..utils import to_jsonable


def _fingerprint_items(cart_payload: dict) -> list[dict]:
    """Items shaped for confirmation_service.cart_fingerprint."""
    return [
        {
            "dish_id": i["dish_id"],
            "quantity": i["quantity"],
            "unit_price": i["unit_price"],
            "restaurant_id": i["restaurant_id"],
        }
        for i in cart_payload["items"]
    ]


def _map_order_error(exc: OrderError) -> dict:
    code = {404: "not_found", 409: "conflict", 422: "validation_error"}.get(
        exc.status_code, "order_error"
    )
    return fail(code, exc.message)


def _map_confirmation_error(exc: ConfirmationError) -> dict:
    return fail(exc.code, exc.message)


def find_order_id(session: Session, user: User, ref: str) -> uuid.UUID | None:
    """A full order id, or the short number shown to the user among their own
    orders. None if it names no single order."""
    try:
        return uuid.UUID(ref)
    except (ValueError, AttributeError):
        short = ref.strip().lstrip("#").lower()
        recent, _ = order_service.list_orders(session, user, limit=50)
        matches = [o["id"] for o in recent
                   if len(short) >= 8 and str(o["id"]).startswith(short)]
        return matches[0] if len(matches) == 1 else None


def preview_order() -> dict:
    """Stage 1 of checkout: build an order summary + confirmation_id.

    No arguments. Creates NO order. Returns restaurant/dish/quantity/price
    details, subtotals, delivery fee, grand total, ETA estimate, warnings
    (e.g. budget exceeded) and a single-use `confirmation_id` valid for
    CONFIRMATION_TTL_SECONDS (default 300s). Orders above ₹2000 additionally
    require `confirm_high_value=true` on place_order.
    """
    user = get_current_user()
    session: Session = SessionLocal()
    user = session.get(User, user.id)  # fresh, session-bound user
    try:
        cart = cart_service.get_or_create_cart(session, user)
        payload = cart_service.build_cart_response(session, cart)
        if not payload["items"]:
            return fail("empty_cart", "Your cart is empty — add items before previewing an order")

        eta = eta_service.estimate_cart_eta(
            session, cart, *eta_service.profile_coordinates(user))

        warnings = []
        if payload.get("budget_exceeded"):
            warnings.append(
                f"Cart total exceeds your budget of {payload['budget']}"
            )
        closed = [
            i["restaurant_name"]
            for i in payload["items"]
            if not i["restaurant_is_open"]
        ]
        if closed:
            warnings.append(
                "Closed restaurant(s) in cart: " + ", ".join(sorted(set(closed)))
            )

        if payload.get("delivery_error"):
            warnings.append(payload["delivery_error"])

        total = Decimal(str(payload["grand_total"]))
        raw_token, record = confirmation_service.create_confirmation(
            session,
            user,
            _fingerprint_items(payload),
            total,
            ttl_seconds=config.confirmation_ttl_seconds,
        )

        # Map internal restaurant UUIDs to dataset source_ids (R001...) so
        # the agent-facing summary uses contract ids.
        rest_ids = [r["restaurant_id"] for r in payload["restaurant_subtotals"]]
        source_ids = dict(
            session.execute(
                select(Restaurant.id, Restaurant.source_id).where(
                    Restaurant.id.in_(rest_ids)
                )
            ).all()
        )

        summary = {
            "restaurants": [
                {
                    "restaurant_id": source_ids.get(r["restaurant_id"], str(r["restaurant_id"])),
                    "restaurant_name": r["restaurant_name"],
                    "subtotal": float(r["subtotal"]),
                    "item_count": r["item_count"],
                }
                for r in payload["restaurant_subtotals"]
            ],
            "items": [
                {
                    "dish_id": i["dish_source_id"],
                    "dish_name": i["dish_name"],
                    "quantity": i["quantity"],
                    "unit_price": float(i["unit_price"]),
                    "line_total": float(i["line_total"]),
                    "restaurant_name": i["restaurant_name"],
                }
                for i in payload["items"]
            ],
            "items_subtotal": float(payload["items_subtotal"]),
            "delivery_fee": float(payload["delivery_fee"]),
            "discount_amount": float(payload["discount_amount"]),
            "coupon_code": (payload["coupon"] or {}).get("code"),
            "grand_total": float(payload["grand_total"]),
            "eta": to_jsonable(eta),
            "warnings": warnings,
            "confirmation_id": raw_token,
            "expires_at": record.expires_at.isoformat(),
            "requires_second_confirmation": total > BIG_ORDER_THRESHOLD,
            "big_order_threshold": float(BIG_ORDER_THRESHOLD),
        }
        return ok(data=summary, message="Order summary ready — confirm to place")
    except CartError as exc:
        return fail("cart_error", exc.message)
    except Exception:
        import logging
        logging.getLogger("foodpilot_mcp.tools").exception("preview_order failed")
        return safe_error(RuntimeError("preview failed"))
    finally:
        session.close()


def place_order(confirmation_id: str, confirm_high_value: bool = False) -> dict:
    """Stage 2: place the order AFTER explicit user confirmation.

    Requires the `confirmation_id` returned by preview_order. The
    confirmation is bound to the user, cart contents, prices and expiry;
    it is single-use and consumed exactly once. If the cart changed since
    the preview, the confirmation is invalidated and a fresh preview is
    required. Orders above ₹2000 return status
    EXTRA_CONFIRMATION_REQUIRED unless `confirm_high_value=true`.
    """
    user = get_current_user()
    session: Session = SessionLocal()
    user = session.get(User, user.id)  # fresh, session-bound user
    try:
        record = confirmation_service.get_valid_confirmation(
            session, user, confirmation_id
        )

        # Re-read the cart and verify contents still match the preview
        cart = cart_service.get_or_create_cart(session, user)
        payload = cart_service.build_cart_response(session, cart)
        current_items = _fingerprint_items(payload)
        if not confirmation_service.fingerprint_matches(record, current_items):
            confirmation_service.invalidate_confirmation(session, record)
            return fail(
                "cart_changed",
                "Your cart changed since the order summary was created. "
                "Please preview the order again.",
            )
        if not payload["items"]:
            confirmation_service.invalidate_confirmation(session, record)
            return fail("empty_cart", "Your cart is empty")
        # the approval covers one total: a coupon applied, removed or run out
        # since the preview needs a fresh one
        if Decimal(str(payload["grand_total"])) != record.total_amount:
            confirmation_service.invalidate_confirmation(session, record)
            return fail(
                "cart_changed",
                "The order total changed since the order summary was created. "
                "Please preview the order again.",
            )

        # Big-order second confirmation
        if (
            confirmation_service.requires_big_order_confirmation(record.total_amount)
            and not record.big_order_acknowledged
        ):
            if confirm_high_value:
                confirmation_service.mark_big_order_acknowledged(session, record)
            else:
                return ok(
                    data={
                        "status": "EXTRA_CONFIRMATION_REQUIRED",
                        "confirmation_id": confirmation_id,
                        "grand_total": float(record.total_amount),
                        "message": (
                            "This order exceeds ₹2000. Ask the user to "
                            "explicitly confirm the high-value order, then "
                            "call place_order again with "
                            "confirm_high_value=true."
                        ),
                    },
                    message="Second confirmation required for high-value order",
                )

        # Authoritative checkout — revalidates guardrails, reprices,
        # snapshots, clears cart atomically
        try:
            order = order_service.place_order(
                session, user, expected_total=record.total_amount)
        except OrderError as exc:
            return _map_order_error(exc)

        confirmation_service.consume_confirmation(session, record)
        order_payload = order_service.build_order_payload(session, order)
        return ok(
            data=to_jsonable(order_payload),
            message=f"Order placed successfully (status: {order.status})",
        )
    except ConfirmationError as exc:
        return _map_confirmation_error(exc)
    except CartError as exc:
        return fail("cart_error", exc.message)
    except Exception:
        import logging
        logging.getLogger("foodpilot_mcp.tools").exception("place_order failed")
        return safe_error(RuntimeError("place order failed"))
    finally:
        session.close()


def track_order(order_id: str | None = None) -> dict:
    """Check order status. `order_id` optional — defaults to the latest order.

    Use for "track my order", "where is my order", "mera order kahan hai",
    "order track karo". Never ask the user for an order id first.
    Returns order id, status, items, totals and timestamps. Only the
    authenticated user's own orders are visible.
    """
    user = get_current_user()
    session: Session = SessionLocal()
    user = session.get(User, user.id)  # fresh, session-bound user
    try:
        if order_id:
            oid = find_order_id(session, user, order_id)
            if oid is None:
                return fail("validation_error",
                            "Unknown order_id; omit it for the latest order")
            payload = order_service.get_order(session, user, oid)
            if payload is None:
                return fail("not_found", "Order not found")
            return ok(data=to_jsonable(payload), message="Order status")

        orders, total = order_service.list_orders(session, user, limit=1)
        if not orders:
            return ok(data={"order": None}, message="No orders found")
        return ok(data=to_jsonable({"order": orders[0]}), message="Latest order status")
    except Exception:
        import logging
        logging.getLogger("foodpilot_mcp.tools").exception("track_order failed")
        return safe_error(RuntimeError("track order failed"))
    finally:
        session.close()


def cancel_order(order_id: str | None = None, reason: str | None = None) -> dict:
    """Cancel an order. `order_id` optional — defaults to the latest order.

    Cancellation is only allowed before preparation starts (status
    'placed' or 'confirmed'). `reason` is accepted for caller convenience
    but not persisted (no column exists for it).
    """
    user = get_current_user()
    session: Session = SessionLocal()
    user = session.get(User, user.id)  # fresh, session-bound user
    try:
        oid = None
        if order_id:
            try:
                oid = uuid.UUID(order_id)
            except (ValueError, AttributeError):
                return fail("validation_error", "order_id must be a UUID")
        else:
            orders, _ = order_service.list_orders(session, user, limit=1)
            if not orders:
                return fail("not_found", "No orders found")
            oid = orders[0]["id"]

        try:
            payload = order_service.cancel_order(session, user, oid)
        except OrderError as exc:
            return _map_order_error(exc)
        return ok(
            data=to_jsonable(payload),
            message="Order cancelled",
        )
    except Exception:
        import logging
        logging.getLogger("foodpilot_mcp.tools").exception("cancel_order failed")
        return safe_error(RuntimeError("cancel order failed"))
    finally:
        session.close()
