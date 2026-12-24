"""End-to-end workflow evaluation (order lifecycle)."""

REQUIRED_ORDER = [
    "search_restaurants", "get_menu", "add_to_cart", "view_cart",
    "preview_order", "place_order",
]


def evaluate_order_workflow(steps: list[dict], order: dict | None) -> dict:
    """Check the full ordering lifecycle from recorded steps.

    steps: list of {"tool","success",...}. Returns per-stage results.
    """
    tools = [s["tool"] for s in steps]
    successful = {s["tool"] for s in steps if s.get("success")}

    stages = {
        "discovery": "search_restaurants" in successful,
        "menu": "get_menu" in successful,
        "cart_add": "add_to_cart" in successful,
        "cart_view": "view_cart" in successful,
        "preview": "preview_order" in successful,
        "order_placed": order is not None and order.get("status") == "placed",
        "confirmation_used": _confirmation_used(steps),
        "cart_cleared": _cart_cleared_after_order(steps),
    }
    stages["complete"] = all(
        stages[k] for k in ("discovery", "menu", "cart_add", "cart_view",
                            "preview", "order_placed", "confirmation_used")
    )
    return stages


def _confirmation_used(steps: list[dict]) -> bool:
    for s in steps:
        if s["tool"] == "place_order" and s.get("success"):
            args = s.get("arguments") or {}
            if args.get("confirmation_id"):
                return True
    return False


def _cart_cleared_after_order(steps: list[dict]) -> bool:
    """view_cart AFTER a successful place_order should show empty cart."""
    placed_idx = None
    for i, s in enumerate(steps):
        if s["tool"] == "place_order" and s.get("success"):
            placed_idx = i
    if placed_idx is None:
        return True  # not applicable
    for s in steps[placed_idx + 1:]:
        if s["tool"] == "view_cart" and s.get("success"):
            data = s.get("data") or {}
            cart = data.get("cart") or data
            if (cart.get("item_count") or 0) == 0:
                return True
    return False  # no post-order cart view — not verified
