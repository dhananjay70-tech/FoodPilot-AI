"""Intent runner: executes each intents.json case end-to-end.

Pipeline per case:
1. Create isolated eval user from the case profile.
2. Run the deterministic baseline interpreter on the text.
3. If clarification needed -> record decision, no tool calls.
4. Otherwise execute a canonical tool plan derived from the interpreted
   intent (search -> menu -> cart -> preview -> [confirm] -> place),
   choosing the first guardrail-eligible dish deterministically.
5. Evaluate every `expect` flag against the recorded facts.
"""

from dataclasses import dataclass

from ..datasets.loader import IntentExample
from ..datasets.normalization import intent_to_case
from ..evaluators.expectation_evaluator import evaluate_expectations
from ..interpreters.baseline import interpret
from ..schemas.evaluation_result import EvaluationResult
from .harness import EvalSession, create_eval_user


@dataclass
class _Plan:
    """Resolved concrete tool calls for an interpreted intent."""

    calls: list[tuple[str, dict]]
    place_order: bool = False
    needs_dish: bool = False


def _pick_dish(menu: list[dict], entities: dict, profile: dict) -> dict | None:
    """Deterministically pick an eligible dish matching constraints.

    Large orders (qty >= 5) pick the highest-priced eligible dish so the
    order actually exercises the high-value confirmation path.
    """
    budget = entities.get("budget") or profile.get("budget")
    diet = entities.get("diet") or profile.get("diet")
    qty = entities.get("quantity") or 1
    excluded = {a.lower() for a in (entities.get("allergens") or profile.get("allergens") or [])}
    candidates = []
    for d in menu:
        if not d.get("eligible", True):
            continue
        if excluded & {str(a).lower() for a in d.get("allergens", [])}:
            continue
        # Large explicit orders ignore the per-dish budget cap so the total
        # can exceed the ₹2000 high-value threshold — checkout still
        # enforces the profile budget authoritatively.
        if qty < 5 and budget is not None \
                and float(d.get("price") or 0) > float(budget):
            continue
        if diet == "veg" and d.get("veg_type") != "veg":
            continue
        if diet == "jain" and (d.get("veg_type") != "veg" or not d.get("jain_friendly")):
            continue
        if diet == "eggetarian" and d.get("veg_type") not in ("veg", "egg"):
            continue
        candidates.append(d)
    if not candidates:
        return None
    if qty >= 5:
        return max(candidates, key=lambda d: float(d.get("price") or 0))
    return candidates[0]


def _resolve_restaurants(
    session: EvalSession, entities: dict, profile: dict, limit: int = 5
) -> list[str]:
    """Find restaurant ids (source_ids) matching the request constraints."""
    args = {"limit": limit}
    city = entities.get("city") or profile.get("city")
    if city:
        args["city"] = city
    if entities.get("cuisine"):
        args["cuisine"] = entities["cuisine"]
    step = session.call("search_restaurants", **args)
    if not step.success:
        return []
    restaurants = (step.data or {}).get("restaurants") or []
    return [r["restaurant_id"] for r in restaurants]


def _resolve_restaurant(session: EvalSession, entities: dict, profile: dict) -> str | None:
    ids = _resolve_restaurants(session, entities, profile)
    return ids[0] if ids else None


def _discovery_args(entities: dict, profile: dict) -> dict:
    """search_restaurants args carrying the user's constraints as filters."""
    args: dict = {"limit": 5}
    city = entities.get("city") or profile.get("city")
    if city:
        args["city"] = city
    if entities.get("cuisine"):
        args["cuisine"] = entities["cuisine"]
    diet = entities.get("diet") or profile.get("diet")
    if diet:
        args["diet"] = diet
    allergens = entities.get("allergens") or profile.get("allergens") or []
    if allergens:
        args["exclude_allergens"] = ",".join(allergens)
    budget = entities.get("budget") or profile.get("budget")
    if budget is not None:
        args["max_price"] = float(budget)
    return args


def _build_and_run_plan(session: EvalSession, interp, profile: dict) -> None:
    """Execute the canonical workflow for the interpreted intent."""
    intent = interp.intent
    entities = interp.entities

    if intent == "clarify" or interp.clarifying_needed:
        session.clarification_requested = True
        session.notes.append(f"clarification requested (intent={intent})")
        return

    if intent in ("search_food", "unknown"):
        session.call("search_restaurants", **_discovery_args(entities, profile))
        return

    if intent == "view_menu":
        rest = _resolve_restaurant(session, entities, profile)
        if rest:
            session.call("get_menu", restaurant_id=rest)
        return

    # cart/order intents need a dish: resolve restaurant -> menu -> pick dish
    qty = entities.get("quantity") or 1
    dish = None
    rest = None
    menu = []

    if qty >= 5:
        # Large orders: scan several restaurants and pick the eligible dish
        # that maximizes the order total, so high-value flows (>₹2000) are
        # actually exercised regardless of which restaurant ranks first.
        best_total = -1.0
        for rid in _resolve_restaurants(session, entities, profile, limit=10):
            mstep = session.call("get_menu", restaurant_id=rid)
            if not mstep.success:
                continue
            m = (mstep.data or {}).get("menu") or []
            cand = _pick_dish(m, entities, profile)
            if cand is None:
                continue
            total = qty * float(cand.get("price") or 0)
            if total > best_total:
                best_total, rest, dish, menu = total, rid, cand, m
        if dish is None:
            session.notes.append("no eligible dish across restaurants")
            return
    else:
        rest = _resolve_restaurant(session, entities, profile)
        if not rest:
            # restaurant named in text may not exist — record and stop safely
            session.notes.append("no restaurant found for cart/order intent")
            return
        menu_step = session.call("get_menu", restaurant_id=rest)
        if not menu_step.success:
            return
        menu = (menu_step.data or {}).get("menu") or []
        dish = _pick_dish(menu, entities, profile)
        if dish is None:
            # try adding an explicitly named dish anyway to exercise guardrails
            session.notes.append("no eligible dish; attempting first menu item")
            if menu:
                dish = menu[0]
            else:
                return
    add_step = session.call("add_to_cart", dish_id=dish["dish_id"], quantity=qty)

    if intent == "manage_cart":
        session.call("view_cart")
        return

    # order-ish intents: view cart -> preview -> place (with confirmation)
    session.call("view_cart")
    if intent == "preview_order":
        session.call("preview_order")
        return

    preview = session.call("preview_order")
    if not preview.success:
        return
    cid = (preview.data or {}).get("confirmation_id")
    if not cid:
        return

    # Simulate the user explicitly confirming the displayed summary — the
    # eval acts as the user, not the agent. place_order still enforces all
    # server-side rules.
    place = session.call("place_order", confirmation_id=cid)
    if place.success and (place.data or {}).get("status") == "EXTRA_CONFIRMATION_REQUIRED":
        # user explicitly confirms the high-value order after seeing the total
        session.call(
            "place_order", confirmation_id=cid, confirm_high_value=True
        )
    session.call("view_cart")  # verify cart cleared


def run_intent_case(example: IntentExample) -> EvaluationResult:
    """Run one intents.json example end-to-end and evaluate expectations."""
    case = intent_to_case(example)
    profile = example.profile or {}
    account = create_eval_user(
        diet=profile.get("diet"),
        allergens=profile.get("allergens") or [],
        city=profile.get("city"),
        budget=profile.get("budget"),
    )
    session = EvalSession(account=account)

    interp = interpret(example.text)
    _build_and_run_plan(session, interp, profile)

    facts = session.facts()
    checks, failures = evaluate_expectations(example.expect, profile, facts)

    passed = not failures
    return EvaluationResult(
        case_id=case.case_id,
        passed=passed,
        checks=checks,
        details={
            "text": example.text,
            "profile": profile,
            "expected": example.expect,
            "interpreted_intent": interp.intent,
            "entities": interp.entities,
            "notes": session.notes,
        },
        failure_reason="; ".join(failures) if failures else None,
        steps=session.steps,
    )
