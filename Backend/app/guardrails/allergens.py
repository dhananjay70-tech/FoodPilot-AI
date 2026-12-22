"""Allergen rules.

Dish allergen data comes from the dataset's `allergens` list
(e.g. ['peanut', 'dairy']). Matching is case-insensitive.

IMPORTANT: this only checks the dataset's declared allergen tags. It can
never prove a dish is allergen-safe — ingredient data is incomplete, so
callers must not claim "allergy-safe", only report declared conflicts.
"""

from collections.abc import Iterable


def normalize_allergens(values: Iterable[str] | None) -> set[str]:
    """Lowercase, strip and drop empties."""
    if not values:
        return set()
    return {str(v).strip().lower() for v in values if str(v).strip()}


def conflicting_allergens(
    dish_allergens: Iterable[str] | None,
    user_allergens: Iterable[str] | None,
) -> list[str]:
    """Declared allergens present on BOTH sides (the conflicts)."""
    dish_set = normalize_allergens(dish_allergens)
    user_set = normalize_allergens(user_allergens)
    return sorted(dish_set & user_set)


def dish_has_conflict(
    dish_allergens: Iterable[str] | None,
    user_allergens: Iterable[str] | None,
) -> bool:
    return bool(conflicting_allergens(dish_allergens, user_allergens))
