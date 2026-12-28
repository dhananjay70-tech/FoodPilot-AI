"""Cart tools: add_to_cart, view_cart."""

from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.services import cart_service, eta_service
from app.services.cart_service import CartError
from app.models.user import User

from ..context import get_current_user
from ..errors import fail, ok, safe_error
from ..utils import to_jsonable


def _map_cart_error(exc: CartError) -> dict:
    code = {404: "not_found", 409: "conflict", 422: "validation_error"}.get(
        exc.status_code, "cart_error"
    )
    return fail(code, exc.message)


def add_to_cart(dish_id: str, quantity: int = 1) -> dict:
    """Add a dish to the authenticated user's cart.

    `dish_id` accepts the dataset id (e.g. 'D0001') or UUID. `quantity`
    defaults to 1; adding an existing dish increments its quantity.
    Changes user data. Requires authentication. Guardrails enforced:
    closed restaurants, declared allergens, diet preference — all checked
    server-side against the user's profile.
    """
    user = get_current_user()
    session: Session = SessionLocal()
    user = session.get(User, user.id)  # fresh, session-bound user
    try:
        payload = cart_service.add_item(session, user, dish_id, quantity)
        return ok(
            data=to_jsonable(payload),
            message="Item added to cart",
        )
    except CartError as exc:
        return _map_cart_error(exc)
    except Exception:
        import logging
        logging.getLogger("foodpilot_mcp.tools").exception("add_to_cart failed")
        return safe_error(RuntimeError("add to cart failed"))
    finally:
        session.close()


def view_cart() -> dict:
    """Return the authenticated user's cart with totals and ETA estimate.

    No arguments. Use for "show my cart", "cart dikhao", "what is my total",
    "ab total batao" — call it again each time, the cart may have changed.
    Read-only (creates an empty cart row if none exists).
    Requires authentication. Response includes per-restaurant subtotals,
    delivery fee, grand total, budget status and an approximate ETA.
    """
    user = get_current_user()
    session: Session = SessionLocal()
    user = session.get(User, user.id)  # fresh, session-bound user
    try:
        cart = cart_service.get_or_create_cart(session, user)
        payload = cart_service.build_cart_response(session, cart)
        eta = eta_service.estimate_cart_eta(
            session, cart, *eta_service.profile_coordinates(user))
        return ok(
            data=to_jsonable({"cart": payload, "eta": eta}),
            message="Cart retrieved",
        )
    except Exception:
        import logging
        logging.getLogger("foodpilot_mcp.tools").exception("view_cart failed")
        return safe_error(RuntimeError("view cart failed"))
    finally:
        session.close()
