"""Budget rules.

A user's profile `budget` is treated as the maximum they intend to spend on
ONE order (grand total including delivery fee). `None` budget = no limit.
"""

from decimal import Decimal


def exceeds_budget(total: Decimal | float | int, budget: Decimal | float | int | None) -> bool:
    """True when total exceeds the budget. No budget -> never exceeds."""
    if budget is None:
        return False
    return Decimal(str(total)) > Decimal(str(budget))
