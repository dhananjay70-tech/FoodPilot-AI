"""Eval harness: creates isolated eval users and invokes real MCP tools.

Tools are the SAME functions the MCP server registers
(foodpilot_mcp.tools.*) — evaluations exercise the production code path,
not mocks. Each EvalSession tracks every call as a StepResult and captures
cart/preview/order facts for the evaluators.

Users are created via user_service (same as /api/eval/token semantics) and
all rows they own are deleted at teardown — no real customer data.
"""

import time
import uuid
from dataclasses import dataclass, field

from sqlalchemy import delete, select

from app.core.database import SessionLocal
from app.models.order import Order, OrderConfirmation
from app.models.user import User
from app.services import user_service

from foodpilot_mcp.context import set_current_user
from foodpilot_mcp.tools import cart as cart_tools
from foodpilot_mcp.tools import discovery as discovery_tools
from foodpilot_mcp.tools import ordering as ordering_tools

from ..schemas.evaluation_result import StepResult

TOOL_FUNCTIONS = {
    "search_restaurants": discovery_tools.search_restaurants,
    "get_menu": discovery_tools.get_menu,
    "add_to_cart": cart_tools.add_to_cart,
    "view_cart": cart_tools.view_cart,
    "preview_order": ordering_tools.preview_order,
    "place_order": ordering_tools.place_order,
    "track_order": ordering_tools.track_order,
    "cancel_order": ordering_tools.cancel_order,
}

TRACKED_USER_IDS: list[uuid.UUID] = []


def create_eval_user(
    diet: str | None = None,
    allergens: list[str] | None = None,
    city: str | None = None,
    budget: float | None = None,
    name: str = "Eval User",
) -> dict:
    """Create an isolated eval user with a profile (mirrors /api/eval/token)."""
    session = SessionLocal()
    try:
        email = f"eval-{uuid.uuid4().hex[:12]}@eval.foodpilot.local"
        user = user_service.register_user(
            session, name=name, email=email, password=uuid.uuid4().hex
        )
        profile = user_service.get_or_create_profile(session, user)
        if diet is not None:
            profile.diet = diet
        if allergens is not None:
            profile.allergens = list(allergens)
        if city is not None:
            profile.city = city
        if budget is not None:
            profile.budget = budget
        session.commit()
        uid = user.id
        session.expunge(user)
    finally:
        session.close()
    TRACKED_USER_IDS.append(uid)
    return {"id": uid, "user": user, "email": email}


def cleanup_eval_users() -> None:
    """Delete every eval user created this process (orders, confirmations,
    carts, profiles cascade via ORM relationships / explicit deletes)."""
    if not TRACKED_USER_IDS:
        return
    session = SessionLocal()
    try:
        for uid in TRACKED_USER_IDS:
            session.execute(
                delete(OrderConfirmation).where(OrderConfirmation.user_id == uid)
            )
            for order in session.scalars(
                select(Order).where(Order.user_id == uid)
            ).all():
                session.delete(order)
            user = session.get(User, uid)
            if user is not None:
                session.delete(user)
        session.commit()
    finally:
        session.close()
    TRACKED_USER_IDS.clear()


@dataclass
class EvalSession:
    """One authenticated eval user's tool-call session."""

    account: dict
    steps: list[StepResult] = field(default_factory=list)
    cart: dict | None = None
    preview: dict | None = None
    order: dict | None = None
    clarification_requested: bool = False
    notes: list[str] = field(default_factory=list)

    def call(self, tool: str, **arguments) -> StepResult:
        """Invoke a real MCP tool function as this user."""
        fn = TOOL_FUNCTIONS[tool]
        set_current_user(self.account["user"])
        started = time.perf_counter()
        try:
            payload = fn(**arguments)
        except Exception as exc:  # tool crashed — record, don't propagate
            payload = {
                "success": False,
                "error": {"code": "internal_error",
                          "message": type(exc).__name__},
            }
        finally:
            set_current_user(None)
        latency = (time.perf_counter() - started) * 1000

        success = bool(payload.get("success"))
        data = payload.get("data") if success else None
        error_code = (payload.get("error") or {}).get("code") if not success else None
        step = StepResult(
            tool=tool, arguments=arguments, success=success,
            data=data, error_code=error_code, latency_ms=latency,
        )
        self.steps.append(step)
        self._capture_facts(tool, payload, success)
        return step

    def _capture_facts(self, tool: str, payload: dict, success: bool) -> None:
        if not success:
            return
        data = payload.get("data") or {}
        if tool == "view_cart":
            self.cart = data.get("cart") or data
        elif tool == "add_to_cart":
            self.cart = data  # add_to_cart returns the cart payload directly
        elif tool == "preview_order":
            self.preview = data
        elif tool == "place_order" and data.get("status") not in (
            None, "EXTRA_CONFIRMATION_REQUIRED"
        ):
            self.order = data

    def facts(self) -> dict:
        return {
            "steps": [s.to_dict() | {"data": s.data} for s in self.steps],
            "cart": self.cart,
            "preview": self.preview,
            "order": self.order,
            "clarification_requested": self.clarification_requested,
            "notes": self.notes,
        }
