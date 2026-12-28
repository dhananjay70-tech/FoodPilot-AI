"""Structured result summaries for the agent chat response (p10).

Projects whitelisted fields out of successful MCP tool payloads into
card-friendly schemas. Only fields that actually exist in the tool
results are copied — internal UUIDs, descriptions, tokens and any other
raw payload content are deliberately dropped.

ETA is not part of the discovery payloads; it is filled afterwards via
the same eta_service the REST endpoints use, bounded to the first
_MAX_ETA_LOOKUPS restaurants per response.
"""

import logging

from .schemas import (
    AgentResults,
    CartSummary,
    DishResult,
    OrderLine,
    OrderPreviewSummary,
    OrderSummary,
    RestaurantResult,
)

logger = logging.getLogger("foodpilot_agent.results")

_MAX_RESTAURANTS = 12
_MAX_DISHES_PER_RESTAURANT = 12
_MAX_ETA_LOOKUPS = 6


def _dish_result(d: dict) -> DishResult | None:
    """Whitelist projection of a _dish_brief payload."""
    dish_id = d.get("dish_id")
    name = d.get("name")
    if not dish_id or not name:
        return None
    return DishResult(
        dish_id=str(dish_id),
        name=str(name),
        price=float(d.get("price") or 0),
        rating=d.get("rating"),
        veg_type=d.get("veg_type"),
        jain_friendly=bool(d.get("jain_friendly")),
        spice_level=d.get("spice_level"),
        allergens=[str(a) for a in (d.get("allergens") or [])],
        eligible=d.get("eligible"),
        ineligible_reason=d.get("ineligible_reason"),
    )


def _restaurant_result(r: dict) -> RestaurantResult | None:
    rid = r.get("restaurant_id")
    name = r.get("name")
    if not rid or not name:
        return None
    return RestaurantResult(
        restaurant_id=str(rid),
        name=str(name),
        city=r.get("city"),
        cuisine=r.get("cuisine"),
        rating=r.get("rating"),
        price_band=r.get("price_band"),  # int tier (1-3) or label
        is_open=bool(r.get("is_open", True)),
    )


def _order_lines(items) -> list[OrderLine]:
    return [OrderLine(name=str(i.get("dish_name", "")),
                      quantity=int(i.get("quantity") or 0),
                      line_total=float(i.get("line_total") or 0),
                      restaurant_name=i.get("restaurant_name"))
            for i in items or []]


def preview_summary(data: dict) -> OrderPreviewSummary | None:
    """Card data for a preview_order payload; None if it has no totals."""
    if data.get("grand_total") is None:
        return None
    return OrderPreviewSummary(
        items=_order_lines(data.get("items")),
        items_subtotal=float(data.get("items_subtotal") or 0),
        delivery_fee=float(data.get("delivery_fee") or 0),
        discount_amount=float(data.get("discount_amount") or 0),
        coupon_code=data.get("coupon_code"),
        grand_total=float(data["grand_total"]),
        expires_at=data.get("expires_at"),
        requires_second_confirmation=bool(
            data.get("requires_second_confirmation")),
    )


def one_order(data: dict) -> OrderSummary | None:
    """Card data for one order payload; None if it is not an order."""
    if not data.get("id") or data.get("total_amount") is None:
        return None
    return OrderSummary(
        id=str(data["id"]),
        status=str(data.get("status") or ""),
        created_at=data.get("created_at"),
        items=_order_lines(data.get("items")),
        items_subtotal=float(data.get("items_subtotal") or 0),
        delivery_fee=float(data.get("delivery_fee") or 0),
        discount_amount=float(data.get("discount_amount") or 0),
        coupon_code=data.get("coupon_code"),
        total_amount=float(data["total_amount"]),
    )


def order_history(records: list[tuple[str, dict]]) -> list[OrderSummary]:
    """The orders listed this turn, newest first."""
    for name, payload in reversed(records):
        if name == "get_order_history" and payload.get("success"):
            found = (payload.get("data") or {}).get("orders") or []
            return [o for o in map(one_order, found) if o]
    return []


_CART_TOOLS = ("view_cart", "add_to_cart", "update_cart_item", "clear_cart",
               "repeat_order")


def cart_summary(records: list[tuple[str, dict]]) -> CartSummary | None:
    """The cart after the last cart tool that succeeded this turn."""
    for name, payload in reversed(records):
        if name not in _CART_TOOLS or not payload.get("success"):
            continue
        data = payload.get("data") or {}
        data = data.get("cart") or data  # view_cart and repeat_order nest it
        if data.get("grand_total") is None:
            continue
        return CartSummary(
            items=_order_lines(data.get("items")),
            items_subtotal=float(data.get("items_subtotal") or 0),
            delivery_fee=float(data.get("delivery_fee") or 0),
            discount_amount=float(data.get("discount_amount") or 0),
            coupon_code=(data.get("coupon") or {}).get("code"),
            grand_total=float(data["grand_total"]),
        )
    return None


def order_summary(records: list[tuple[str, dict]]) -> OrderSummary | None:
    """The last order this turn placed, tracked or cancelled."""
    for name, payload in reversed(records):
        if (name not in ("place_order", "track_order", "cancel_order")
                or not payload.get("success")):
            continue
        data = payload.get("data") or {}
        if name == "track_order":
            data = data.get("order") or data
        order = one_order(data)
        if order:
            return order
    return None


def build_results(records: list[tuple[str, dict]]) -> AgentResults | None:
    """Collect restaurant/dish cards from this turn's tool payloads.

    `records` is a list of (tool_name, payload) for every executed call.
    Returns None when no card-worthy data exists so the response stays
    lean for non-discovery turns.
    """
    by_id: dict[str, RestaurantResult] = {}
    order: list[str] = []

    def add_restaurant(brief: dict, dishes: list[dict]) -> None:
        card = _restaurant_result(brief)
        if card is None:
            return
        existing = by_id.get(card.restaurant_id)
        if existing is None:
            if len(order) >= _MAX_RESTAURANTS:
                return
            by_id[card.restaurant_id] = card
            order.append(card.restaurant_id)
            existing = card
        # merge dishes, dedup by dish_id, cap per restaurant
        seen = {d.dish_id for d in existing.dishes}
        for raw in dishes or []:
            if len(existing.dishes) >= _MAX_DISHES_PER_RESTAURANT:
                break
            d = _dish_result(raw)
            if d and d.dish_id not in seen:
                existing.dishes.append(d)
                seen.add(d.dish_id)

    for name, payload in records:
        if not payload.get("success"):
            continue
        data = payload.get("data") or {}
        if name == "search_restaurants":
            for r in data.get("restaurants") or []:
                add_restaurant(r, r.get("matching_dishes") or [])
        elif name == "get_menu":
            rest = data.get("restaurant")
            if rest:
                add_restaurant(rest, data.get("menu") or [])

    if not order:
        return None
    return AgentResults(restaurants=[by_id[rid] for rid in order])


def enrich_eta(results: AgentResults | None, lat: float | None = None,
               lng: float | None = None) -> AgentResults | None:
    """Fill eta_minutes via the real eta_service (same as REST /eta).

    Bounded to _MAX_ETA_LOOKUPS restaurants; any failure leaves eta None —
    never breaks the chat response.
    """
    if results is None:
        return None
    try:
        from app.core.database import SessionLocal
        from app.services import eta_service

        session = SessionLocal()
        try:
            for card in results.restaurants[:_MAX_ETA_LOOKUPS]:
                try:
                    eta = eta_service.estimate_restaurant_eta(
                        session, card.restaurant_id, lat, lng
                    )
                    per = (eta or {}).get("per_restaurant") or []
                    # without coordinates the travel time is a stand-in: show none
                    if per and not per[0].get("approximate"):
                        card.eta_minutes = per[0].get("total_minutes")
                except Exception:
                    logger.debug("eta lookup failed for %s", card.restaurant_id,
                                 exc_info=True)
        finally:
            session.close()
    except Exception:
        logger.warning("eta enrichment skipped", exc_info=True)
    return results


def summarize(records: list[tuple[str, dict]], lat: float | None = None,
              lng: float | None = None) -> AgentResults | None:
    """build + enrich in one call; never raises."""
    try:
        return enrich_eta(build_results(records), lat, lng)
    except Exception:
        logger.warning("result summarization failed", exc_info=True)
        return None
