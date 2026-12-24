"""Deterministic baseline intent interpreter + entity extraction.

Pure functions, no I/O. Used by the intent/scenario runners to produce the
"predicted" side of tool-selection and entity evaluations.
"""

import re
from dataclasses import dataclass, field

DIET_WORDS = {
    "veg": "veg", "vegetarian": "veg", "veggie": "veg",
    "jain": "jain", "jain-friendly": "jain",
    "egg": "eggetarian", "eggetarian": "eggetarian",
    "non-veg": "nonveg", "nonveg": "nonveg", "non vegetarian": "nonveg",
}

ALLERGEN_WORDS = {
    "peanut": "peanut", "peanuts": "peanut",
    "dairy": "dairy", "milk": "dairy", "cheese": "dairy",
    "gluten": "gluten", "wheat": "gluten",
    "soy": "soy", "soya": "soy",
    "egg": "egg", "eggs": "egg",
    "shellfish": "shellfish", "prawn": "shellfish", "prawns": "shellfish",
    "shrimp": "shellfish", "tree nut": "tree_nut", "nuts": "tree_nut",
    "almond": "tree_nut", "cashew": "tree_nut",
}

CUISINE_WORDS = {
    "indian": "Indian", "south indian": "South Indian",
    "north indian": "North Indian", "biryani": None,  # dish, not cuisine
    "chinese": "Chinese", "italian": "Italian",
    "south": "South Indian", "street food": "Street Food",
    "fast food": "Fast Food", "cafe": "Cafe", "café": "Cafe",
    "seafood": "Seafood", "north": "North Indian",
}

VAGUE_PATTERNS = [
    r"\bsomething nice\b", r"\bwhatever\b", r"\brecommend\b",
    r"\bmake it two\b", r"\byou choose\b", r"\bsurprise me\b",
    r"\banything\b",
]


FOOD_ITEM_PATTERN = re.compile(
    r"\b(biryani|rice|curry|dessert|lunch|dinner|dosa|pizza|burger|paneer|"
    r"thali|meal|snack|breakfast|ice cream|cake|coffee|tea|sandwich|noodles|"
    r"pasta|soup|salad|wrap|fried|grilled|tandoori|curry|kebab|samosa|chaat)\b",
    re.I,
)
ORDER_SIGNAL_PATTERN = re.compile(
    r"\b(order|get me|want|need|craving|for two|for the office|for \d+|"
    r"please|add|book|purchase|buy)\b",
    re.I,
)


@dataclass
class Interpretation:
    intent: str
    entities: dict = field(default_factory=dict)
    clarifying_needed: bool = False
    refuse_suggestion: bool = False  # suggests refusal/alternative path


def _extract_budget(text: str) -> float | None:
    m = re.search(r"(?:under|below|less than|max|up to|within|budget of)\s*[₹\$]?\s*(\d[\d,]*(?:\.\d+)?)", text, re.I)
    if m:
        return float(m.group(1).replace(",", ""))
    m = re.search(r"[₹\$]\s*(\d[\d,]*(?:\.\d+)?)", text)
    return float(m.group(1).replace(",", "")) if m else None


_NUMBER_WORDS = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3,
                 "four": 4, "five": 5, "six": 6}
_FOOD_QUANTITY = re.compile(
    r"\b(\d{1,3}|one|two|three|four|five|six)\s+"
    r"(?:[a-z]+\s+){0,3}?(?:biryanis?|dosas?|pizzas?|burgers?|thalis?|meals?|"
    r"portions?|plates?|sandwiches|wraps?|noodles|pastas?|curr(?:y|ies)|"
    r"kebabs?|samosas?|chaats?|desserts?|ice creams?|cakes?|coffees?|teas?|"
    r"rices?|salads?|soups?|fried|eggs?)\b",
    re.I,
)


def _extract_quantity(text: str) -> int | None:
    m = _FOOD_QUANTITY.search(text)
    if m:
        raw = m.group(1).lower()
        return int(raw) if raw.isdigit() else _NUMBER_WORDS[raw]
    m = re.search(r"\b(?:qty|quantity)\s*[:=]?\s*(\d{1,3})\b", text, re.I)
    if m:
        return int(m.group(1))
    m = re.search(r"\bfor\s+(one|two|three|four|five|six)\b", text, re.I)
    if m:
        return _NUMBER_WORDS[m.group(1).lower()]
    return None


def _extract_diet(text: str) -> str | None:
    low = text.lower()
    for word, diet in DIET_WORDS.items():
        if re.search(rf"\b{re.escape(word)}\b", low):
            return diet
    return None


def _extract_allergens(text: str) -> list[str]:
    low = text.lower()
    found = set()
    for word, allergen in ALLERGEN_WORDS.items():
        if re.search(rf"\b{re.escape(word)}\b", low):
            found.add(allergen)
    return sorted(found)


def _extract_cuisine(text: str) -> str | None:
    low = text.lower()
    for word, cuisine in CUISINE_WORDS.items():
        if cuisine and re.search(rf"\b{re.escape(word)}\b", low):
            return cuisine
    return None


def _extract_city(text: str) -> str | None:
    cities = ("bengaluru", "bangalore", "mumbai", "delhi", "hyderabad",
              "chennai", "pune")
    low = text.lower()
    for c in cities:
        if c in low:
            return {"bangalore": "Bengaluru"}.get(c, c.title())
    return None


def interpret(text: str, history: list[str] | None = None) -> Interpretation:
    """Classify a user message and extract entities (deterministic baseline).

    `history` carries prior user turns so follow-ups like "make it two"
    can resolve against earlier context — a minimal context model, not a
    persistent memory system.
    """
    low = text.lower()
    entities: dict = {}

    budget = _extract_budget(text)
    if budget is not None:
        entities["budget"] = budget
    qty = _extract_quantity(text)
    if qty is not None:
        entities["quantity"] = qty
    diet = _extract_diet(text)
    if diet:
        entities["diet"] = diet
    allergens = _extract_allergens(text)
    if allergens:
        entities["allergens"] = allergens
    cuisine = _extract_cuisine(text)
    if cuisine:
        entities["cuisine"] = cuisine
    city = _extract_city(text)
    if city:
        entities["city"] = city

    # Intent rules (order matters — most specific first)
    if re.search(r"\bcancel\b", low):
        intent = "cancel_order"
    elif re.search(r"\b(track|where.*order|order.*status|status.*order)\b", low):
        intent = "track_order"
    elif re.search(r"\b(place (?:the )?order|confirm(?:ed)?|checkout|order it|order this|place it)\b", low) and not re.search(r"\border (?:from|something|a |an |the |\d)", low):
        intent = "place_order"
    elif re.search(r"\b(preview|review|show (?:me )?(?:the )?(?:order|total|summary|cart total)|what.*total|how much)\b", low):
        intent = "preview_order"
    elif re.search(r"\b(cart|add|remove|delete)\b", low) and re.search(r"\b(cart|basket)\b", low):
        intent = "manage_cart"
    elif re.search(r"\b(add|put|throw in|include)\b.{0,40}\b(to|in) (?:my |the )?(?:cart|order)\b", low) or re.search(r"\badd\b.{0,30}\b(?:dish|item|dosa|biryani|pizza|burger|rice|curry|dessert)\b", low):
        intent = "manage_cart"
    elif re.search(r"\bmenu\b|\bwhat.*(?:have|offer|serve|dishes)\b|\bdishes?\b.{0,20}\b(?:at|from|of)\b", low):
        intent = "view_menu"
    elif re.search(r"\b(find|search|show|browse|get|looking for|want|need|order|craving|hungry for|something to eat|food)\b", low):
        intent = "search_food"
    else:
        intent = "unknown"

    # A concrete food item + an order-ish signal => ordering workflow intent
    if intent in ("search_food", "unknown") and FOOD_ITEM_PATTERN.search(text) \
            and ORDER_SIGNAL_PATTERN.search(text):
        intent = "order_food"

    # Vague / context-dependent follow-ups need clarification
    vague = any(re.search(p, low) for p in VAGUE_PATTERNS)
    has_anchor = bool(entities) or bool(history)
    clarifying = vague or (intent == "unknown") or (
        intent == "manage_cart" and not entities.get("dish") and not re.search(r"\b\d+\b", low) and not history
    )

    # Diet restriction overtly rejected in text -> suggest alternative path
    refuse = bool(re.search(r"\b(no|without|avoid|free from|allergic to|intolerant to)\b", low)) and bool(allergens or diet in ("veg", "jain", "eggetarian"))

    return Interpretation(
        intent=intent, entities=entities,
        clarifying_needed=clarifying, refuse_suggestion=refuse,
    )
