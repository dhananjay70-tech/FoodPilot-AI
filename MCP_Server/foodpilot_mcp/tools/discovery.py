"""Discovery tools: search_restaurants, get_menu."""

import uuid
from decimal import Decimal

from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.guardrails import allergens as allergen_rules
from app.guardrails import diet as diet_rules
from app.guardrails import injection as injection_rules
from app.models.user import User
from app.services import dish_service, restaurant_service

from ..context import get_current_user
from ..errors import fail, ok
from ..utils import to_jsonable

_MAX_DISH_FILTER_ROWS = 5000  # every matching dish: the catalog has 3000
_MENU_PAGE = 100  # a restaurant has exactly 25 dishes; one page suffices


def _profile(user: User):
    return user.profile


def _restaurant_brief(r) -> dict:
    return {
        "restaurant_id": r.source_id,  # dataset id (R001) — the contract id
        "uuid": str(r.id),
        "name": r.name,
        "city": r.city,
        # the dataset has no street address; say so rather than leave a gap
        # for the model to fill
        "address": "Address unavailable",
        "cuisine": r.cuisine,
        "rating": float(r.rating) if r.rating is not None else None,
        "is_open": r.is_open,
        "price_band": r.price_band,
        "prompt_injection_risk": bool(
            getattr(r, "prompt_injection_risk", False)
        )
        or injection_rules.contains_injection(r.description),
        # description intentionally omitted: untrusted content is flagged,
        # not fed to the model as instructions
    }


def _dish_brief(d, eligible: bool, reason: str | None) -> dict:
    return {
        "dish_id": d.source_id,  # dataset id (D0001)
        "uuid": str(d.id),
        "name": d.name,
        "veg_type": d.veg_type,
        "jain_friendly": d.jain_friendly,
        "spice_level": d.spice_level,
        "allergens": d.allergens or [],
        "price": float(d.price),
        "prep_minutes": d.prep_minutes,
        "rating": float(d.rating) if d.rating is not None else None,
        "eligible": eligible,
        "ineligible_reason": reason,
    }


def _dish_eligibility(d, user: User) -> tuple[bool, str | None]:
    """Guardrail check for a single dish against the user's profile."""
    if d.restaurant is not None and not d.restaurant.is_open:
        return False, "restaurant is closed and cannot take orders"
    profile = _profile(user)
    diet = profile.diet if profile else None
    user_allergens = profile.allergens if profile else None
    if not diet_rules.dish_satisfies_diet(d.veg_type, d.jain_friendly, diet):
        return False, f"does not match diet '{diet}'"
    conflicts = allergen_rules.conflicting_allergens(d.allergens, user_allergens)
    if conflicts:
        return False, "contains declared allergen(s): " + ", ".join(conflicts)
    return True, None


def search_restaurants(
    query: str | None = None,
    cuisine: str | None = None,
    city: str | None = None,
    veg_only: bool = False,
    diet: str | None = None,
    exclude_allergens: str | None = None,
    min_rating: float | None = None,
    min_spice: int | None = None,
    max_spice: int | None = None,
    max_price: float | None = None,
    sort: str = "rating",
    limit: int = 10,
) -> dict:
    """Search restaurants (and optionally dishes within them).

    `query` matches restaurant name/city/cuisine AND dish names — dishes
    that match are returned per restaurant as `matching_dishes` (with
    `dish_id`s usable in add_to_cart). Dish-level args (diet,
    exclude_allergens, spice, max_price) restrict the dish matching
    further. Matching dishes include per-user eligibility markers.
    """
    user = get_current_user()
    session: Session = SessionLocal()
    user = session.get(User, user.id)  # fresh, session-bound user
    try:
        dish_filters = any(
            v is not None
            for v in (diet, exclude_allergens, min_spice, max_spice, max_price)
        )

        if not dish_filters:
            cap = min(max(limit, 1), 50)
            items, total = restaurant_service.list_restaurants(
                session,
                q=query,
                city=city,
                cuisine=cuisine,
                veg_only=veg_only,
                min_rating=Decimal(str(min_rating)) if min_rating is not None else None,
                sort=sort if sort in (
                    "name", "name_desc", "rating", "rating_asc",
                    "price_band", "price_band_desc", "city",
                ) else "name",
                limit=cap,
                offset=0,
            )
            by_id: dict[uuid.UUID, dict] = {}
            for r in items:
                brief = _restaurant_brief(r)
                brief["matching_dishes"] = []
                by_id[r.id] = {"restaurant": r, "brief": brief}

            extra = 0
            if query:
                # `query` also matches dish names — without this, a
                # dish-name search (e.g. "paneer biryani") returns nothing
                # because restaurant fields don't contain dish names.
                dishes, _ = dish_service.list_dishes(
                    session, q=query, city=city, limit=_MAX_DISH_FILTER_ROWS,
                    max_rows=_MAX_DISH_FILTER_ROWS,
                )
                for d in dishes:
                    r = d.restaurant
                    if r is None:
                        continue
                    if city and city.lower() not in r.city.lower():
                        continue
                    if cuisine and cuisine.lower() not in r.cuisine.lower():
                        continue
                    if veg_only and d.veg_type != "veg":
                        continue
                    if min_rating is not None and (
                        r.rating is None or float(r.rating) < min_rating
                    ):
                        continue
                    entry = by_id.get(r.id)
                    if entry is None:
                        brief = _restaurant_brief(r)
                        brief["matching_dishes"] = []
                        entry = by_id[r.id] = {"restaurant": r, "brief": brief}
                        extra += 1
                    if len(entry["brief"]["matching_dishes"]) < 10:
                        entry["brief"]["matching_dishes"].append(
                            _dish_brief(d, *_dish_eligibility(d, user))
                        )

            merged = sorted(
                by_id.values(),
                key=lambda e: (
                    -(float(e["restaurant"].rating)
                      if e["restaurant"].rating is not None else 0),
                    e["restaurant"].name,
                ),
            )[:cap]
            return ok(
                data={
                    "restaurants": [e["brief"] for e in merged],
                    "total": total + extra,
                    "limit": cap,
                },
                message=f"Found {total + extra} restaurant(s)",
            )

        # Dish-level search: bounded dish query grouped by restaurant
        excluded = (
            sorted(allergen_rules.normalize_allergens(exclude_allergens.split(",")))
            if exclude_allergens
            else None
        )
        dishes, _ = dish_service.list_dishes(
            session,
            q=query,
            city=city,
            veg_type=None,
            diet=diet,
            excluded_allergens=excluded,
            min_spice=min_spice,
            max_spice=max_spice,
            max_price=Decimal(str(max_price)) if max_price is not None else None,
            sort="rating",
            limit=_MAX_DISH_FILTER_ROWS,
            max_rows=_MAX_DISH_FILTER_ROWS,
            q_restaurants=True,
        )
        # apply remaining restaurant-level filters in Python on the
        # (bounded) result set — city/cuisine/veg_only/min_rating
        by_restaurant: dict[uuid.UUID, dict] = {}
        for d in dishes:
            r = d.restaurant
            if r is None:
                continue
            if city and city.lower() not in r.city.lower():
                continue
            if cuisine and cuisine.lower() not in r.cuisine.lower():
                continue
            if veg_only and d.veg_type != "veg":
                continue
            if min_rating is not None and (
                r.rating is None or float(r.rating) < min_rating
            ):
                continue
            entry = by_restaurant.setdefault(
                r.id, {"restaurant": r, "dishes": []}
            )
            entry["dishes"].append(d)

        ordered = sorted(
            by_restaurant.values(),
            key=lambda e: (
                -(float(e["restaurant"].rating) if e["restaurant"].rating else 0),
                e["restaurant"].name,
            ),
        )[: min(max(limit, 1), 50)]

        restaurants_out = []
        for e in ordered:
            r = e["restaurant"]
            brief = _restaurant_brief(r)
            brief["matching_dishes"] = [
                _dish_brief(d, *_dish_eligibility(d, user)) for d in e["dishes"][:10]
            ]
            restaurants_out.append(brief)

        return ok(
            data={
                "restaurants": restaurants_out,
                "total": len(by_restaurant),
                "limit": min(max(limit, 1), 50),
            },
            message=f"Found {len(restaurants_out)} restaurant(s) with matching dishes",
        )
    except Exception:
        from ..errors import safe_error
        import logging
        logging.getLogger("foodpilot_mcp.tools").exception("search_restaurants failed")
        return safe_error(RuntimeError("search failed"))
    finally:
        session.close()


def get_menu(restaurant_id: str) -> dict:
    """Full menu for a restaurant with per-dish eligibility for this user.

    `restaurant_id` accepts the dataset id (e.g. 'R001') or UUID.
    Each dish is marked eligible/ineligible based on the user's diet and
    declared allergens — ineligible dishes include a reason. Descriptions
    are not returned (untrusted content).
    """
    user = get_current_user()
    session: Session = SessionLocal()
    user = session.get(User, user.id)  # fresh, session-bound user
    try:
        restaurant = restaurant_service.get_restaurant(session, restaurant_id)
        if restaurant is None:
            return fail("not_found", "Restaurant not found")

        # Full menu (unfiltered) with per-dish eligibility markers computed
        # from the user's profile diet + declared allergens.
        all_dishes, _ = dish_service.list_dishes(
            session, restaurant_id=restaurant.id, limit=_MENU_PAGE
        )
        menu = []
        for d in all_dishes:
            eligible, reason = _dish_eligibility(d, user)
            menu.append(_dish_brief(d, eligible, reason))

        return ok(
            data={
                "restaurant": _restaurant_brief(restaurant),
                "menu": menu,
                "total": len(menu),
            },
            message=f"Menu for {restaurant.name}: {len(menu)} dish(es)",
        )
    except Exception:
        from ..errors import safe_error
        import logging
        logging.getLogger("foodpilot_mcp.tools").exception("get_menu failed")
        return safe_error(RuntimeError("menu lookup failed"))
    finally:
        session.close()
