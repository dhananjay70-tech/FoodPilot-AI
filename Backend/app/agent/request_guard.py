"""Checks a dish against what the user actually asked for, before it is added.

Left to itself the model swaps in something else when the thing asked for is
missing or blocked: rice for biryani, another restaurant for a named one, a
dish that breaks the stated limit. The prompt tells it not to; this makes sure.
"""

import re
from decimal import Decimal
from functools import lru_cache

from sqlalchemy import select

from app.core.config import settings
from app.core.database import SessionLocal
from app.models.restaurant import Dish, Restaurant
from app.services import cart_service, dish_service

# too general to identify a dish, or an allergen rather than a request
_NOT_DISH_WORDS = {"food", "meal", "veg", "peanut", "egg", "dairy", "soy",
                   "gluten", "nut", "special", "regular", "large", "combo"}
_NEGATED = re.compile(r"\b(?:no|without|not|avoid|allergic to)\s+\w+(?:\s+allergy)?")
_LIMIT = re.compile(
    r"\b(?:under|below|within|less than|max(?:imum)?|up ?to)\s*"
    r"(?:rs\.?|inr|₹|rupees)?\s*(\d{2,6})\b(?!\s*(?:min|km|cal))")
_BARE = re.compile(
    r"^\s*(?:(?:make (?:it|that)|i(?:'ll| will) take)\s+(?:\d+|one|two|three|four|five)"
    r"|(?:one|two) more|same (?:again|thing)"
    r"|(?:add|order|get) (?:it|that|this|them|one more))(?:\s+please)?[\s.!]*$")


def refers_to_nothing(message: str, has_history: bool) -> bool:
    """"Make it two" as an opening message: there is no "it" yet."""
    return not has_history and bool(_BARE.match(message.lower()))


@lru_cache(maxsize=1)
def _dish_nouns() -> frozenset[str]:
    """Last word of every dish name: biryani, curry, rice, tikka..."""
    with SessionLocal() as session:
        names = session.scalars(select(Dish.name).distinct())
        nouns = {re.sub(r"\(.*?\)", "", n).split()[-1].lower() for n in names}
    return frozenset(nouns - _NOT_DISH_WORDS)


@lru_cache(maxsize=1)
def _restaurant_name() -> re.Pattern:
    """Any restaurant-style name, "<Chaat Hub> <number>", real or not."""
    with SessionLocal() as session:
        names = session.scalars(select(Restaurant.name))
        stems = {n.rsplit(" ", 1)[0].lower() for n in names}
    return re.compile(
        r"\b(?:" + "|".join(map(re.escape, sorted(stems))) + r") \d{1,3}\b")


def _words(text: str) -> set[str]:
    found = re.findall(r"[a-z]+", text.lower())
    return set(found) | {w[:-1] for w in found if w.endswith("s")}


def check_add(message: str, args: dict, user) -> str | None:
    """Why this add_to_cart does not match the request, or None if it does."""
    text = message.lower()
    with SessionLocal() as session:
        dish = dish_service.resolve_dish(session, str(args.get("dish_id", "")))
        if dish is None:
            return None  # the tool reports it
        named = _restaurant_name().findall(text)
        # "Chaat Hub 1" names a restaurant, not a wish for chaat
        food = _restaurant_name().sub(" ", _NEGATED.sub(" ", text))
        asked = _words(food) & _dish_nouns()
        if asked and not asked & _words(dish.name):
            return (f"The user asked for {', '.join(sorted(asked))}; "
                    f"'{dish.name}' is something else.")
        if named and dish.restaurant.name.lower() not in named:
            return (f"The user asked for {named[0].title()}, "
                    f"not {dish.restaurant.name}.")
        limit = _LIMIT.search(text)
        if limit:
            try:
                quantity = max(int(args.get("quantity") or 1), 1)
            except (TypeError, ValueError):
                return None  # the tool rejects it
            cart = cart_service.build_cart_response(
                session, cart_service.get_or_create_cart(session, user))
            total = (Decimal(str(cart["items_subtotal"])) + dish.price * quantity
                     + Decimal(str(settings.delivery_fee)))
            if total > Decimal(limit.group(1)):
                return (f"With the delivery fee this makes ₹{total:g}, over the "
                        f"₹{limit.group(1)} the user set.")
    return None
