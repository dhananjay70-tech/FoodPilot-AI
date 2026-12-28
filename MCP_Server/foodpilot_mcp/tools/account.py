"""Tools for the in-app assistant only: order history, repeat order, cart
edits and profile.

The public MCP server keeps its eight contract tools (see server.py). These
are registered by the backend agent's tool registry and use the same services,
guardrails and per-request user as the rest.
"""

import logging

from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.models.user import User
from app.services import cart_service, order_service
from app.services.cart_service import CartError
from app.services.order_service import OrderError

from ..context import get_current_user
from ..errors import fail, ok, safe_error
from ..utils import to_jsonable
from .cart import _map_cart_error
from .ordering import _map_order_error, find_order_id

logger = logging.getLogger("foodpilot_mcp.tools")

_MAX_HISTORY = 10


def _order_brief(order: dict) -> dict:
    keys = ("id", "status", "created_at", "items_subtotal", "delivery_fee",
            "discount_amount", "coupon_code", "total_amount")
    return {
        **{k: order[k] for k in keys},
        "items": [
            {k: i[k] for k in
             ("dish_name", "quantity", "line_total", "restaurant_name")}
            for i in order["items"]
        ],
    }


def get_order_history(limit: int = 5) -> dict:
    """List the user's past orders, newest first. Read-only.

    Use for "my orders", "order history", "what did I order before",
    "meri order history dikhao". For where ONE order is right now, use
    track_order instead.
    """
    user = get_current_user()
    session: Session = SessionLocal()
    try:
        user = session.get(User, user.id)
        orders, total = order_service.list_orders(
            session, user, limit=min(max(limit, 1), _MAX_HISTORY))
        return ok(
            data=to_jsonable(
                {"orders": [_order_brief(o) for o in orders], "total": total}),
            message=f"{total} order(s) in total",
        )
    except Exception:
        logger.exception("get_order_history failed")
        return safe_error(RuntimeError("order history failed"))
    finally:
        session.close()


def repeat_order(order_id: str | None = None) -> dict:
    """Put a past order's dishes into the cart again. Places NO order.

    Use for "repeat my last order", "order the same again", "pichla order
    repeat kar do". Omit `order_id` for the latest order that was not
    cancelled. The dishes are added to whatever is already in the cart, at
    today's prices; dishes that can no longer be ordered are listed in
    `skipped` with the reason.
    """
    user = get_current_user()
    session: Session = SessionLocal()
    try:
        user = session.get(User, user.id)
        if order_id:
            oid = find_order_id(session, user, order_id)
            if oid is None:
                return fail("not_found", "Order not found")
        else:
            orders, _ = order_service.list_orders(session, user, limit=20)
            latest = next(
                (o for o in orders if o["status"] != "cancelled"), None)
            if latest is None:
                return fail("not_found", "No past order to repeat")
            oid = latest["id"]
        try:
            result = order_service.reorder(session, user, oid)
        except OrderError as exc:
            return _map_order_error(exc)
        if not result["added"]:
            return fail("nothing_added", "Nothing could be added: " + "; ".join(
                f"{s['name']}: {s['reason']}" for s in result["skipped"]))
        return ok(data=to_jsonable(result),
                  message="Past order added to the cart. No order was placed.")
    except Exception:
        logger.exception("repeat_order failed")
        return safe_error(RuntimeError("repeat order failed"))
    finally:
        session.close()


def _find_line(items: list[dict], wanted: str) -> list[dict]:
    """Cart lines matching a dish id or a dish name (exact name first)."""
    wanted = wanted.strip().lower()
    if not wanted:
        return []
    exact = [i for i in items if wanted in (
        str(i["id"]).lower(), str(i["dish_id"]).lower(),
        str(i["dish_source_id"]).lower(), i["dish_name"].lower())]
    return exact or [i for i in items if wanted in i["dish_name"].lower()]


def update_cart_item(dish: str, quantity: int) -> dict:
    """Change how many of a dish ALREADY in the cart there are, or remove it.

    `dish` is the dish id or name as shown in the cart. `quantity` is the new
    total, not an amount to add; 0 removes the dish. Use for "remove the
    dosa", "make it 3", "cart se hata do". To add more of a dish use
    add_to_cart.
    """
    user = get_current_user()
    session: Session = SessionLocal()
    try:
        user = session.get(User, user.id)
        cart = cart_service.get_cart(session, user)
        lines = _find_line(cart["items"], dish)
        if len(lines) != 1:
            names = ", ".join(i["dish_name"] for i in cart["items"]) or "nothing"
            if not lines:
                return fail("not_found",
                            f"That dish is not in the cart. It holds: {names}")
            return fail("ambiguous",
                        "More than one dish matches; ask which one: "
                        + ", ".join(i["dish_name"] for i in lines))
        try:
            if quantity == 0:
                payload = cart_service.remove_item(
                    session, user, lines[0]["id"])
            else:
                payload = cart_service.update_item(
                    session, user, lines[0]["id"], quantity)
        except CartError as exc:
            return _map_cart_error(exc)
        return ok(data=to_jsonable(payload), message="Cart updated")
    except Exception:
        logger.exception("update_cart_item failed")
        return safe_error(RuntimeError("cart update failed"))
    finally:
        session.close()


def clear_cart() -> dict:
    """Remove EVERY dish from the cart.

    Only when the user asks to empty or clear the whole cart ("cart khaali
    kar do"). To remove one dish use update_cart_item.
    """
    user = get_current_user()
    session: Session = SessionLocal()
    try:
        user = session.get(User, user.id)
        return ok(data=to_jsonable(cart_service.clear_cart(session, user)),
                  message="Cart emptied")
    except Exception:
        logger.exception("clear_cart failed")
        return safe_error(RuntimeError("clear cart failed"))
    finally:
        session.close()


def get_profile() -> dict:
    """The user's saved food preferences and delivery area. Read-only.

    Use for "show my profile", "what is my diet/budget/city", "meri profile
    dikhao". Name, phone, email and street address are not available here;
    the Profile page in the app shows them.
    """
    user = get_current_user()
    session: Session = SessionLocal()
    try:
        user = session.get(User, user.id)
        profile = user.profile
        return ok(data=to_jsonable({
            "diet": getattr(profile, "diet", None),
            "allergens": list(getattr(profile, "allergens", None) or []),
            "budget": getattr(profile, "budget", None),
            "city": getattr(profile, "city", None),
            "locality": getattr(profile, "locality", None),
            "has_delivery_address": bool(getattr(profile, "address", None)),
        }), message="Profile retrieved")
    except Exception:
        logger.exception("get_profile failed")
        return safe_error(RuntimeError("profile lookup failed"))
    finally:
        session.close()


AGENT_ONLY_TOOLS = (
    get_order_history, repeat_order, update_cart_item, clear_cart, get_profile,
)
