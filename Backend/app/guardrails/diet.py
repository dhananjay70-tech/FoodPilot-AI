"""Dietary-preference rules.

Diets: veg, jain, eggetarian, nonveg.

- veg        -> veg_type == 'veg'
- eggetarian -> veg_type in ('veg', 'egg')
- jain       -> veg_type == 'veg' AND jain_friendly == True
                (Jain is NOT plain vegetarian — never treat them as equal)
- nonveg     -> no restriction
- None       -> no restriction
"""

DIET_VALUES = ("veg", "jain", "eggetarian", "nonveg")

# veg_type values allowed per diet (jain adds the jain_friendly requirement)
DIET_VEG_TYPES: dict[str, tuple[str, ...]] = {
    "veg": ("veg",),
    "jain": ("veg",),
    "eggetarian": ("veg", "egg"),
}


def is_valid_diet(diet: str | None) -> bool:
    return diet is None or diet in DIET_VALUES


def allowed_veg_types(diet: str | None) -> tuple[str, ...] | None:
    """veg_type values permitted by a diet, or None for 'no restriction'."""
    if diet is None or diet == "nonveg":
        return None
    return DIET_VEG_TYPES.get(diet)


def requires_jain_friendly(diet: str | None) -> bool:
    return diet == "jain"


def dish_satisfies_diet(
    veg_type: str, jain_friendly: bool, diet: str | None
) -> bool:
    """Check a single dish against a diet preference."""
    allowed = allowed_veg_types(diet)
    if allowed is not None and veg_type not in allowed:
        return False
    if requires_jain_friendly(diet) and not jain_friendly:
        return False
    return True
