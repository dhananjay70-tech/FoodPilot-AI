"""Read-only check that the database matches the dataset, record for record.

    python -m app.seed.dataset_verify

The importer skips rows that already exist, so it never notices one that has
drifted from the dataset. This reports missing, extra and differing rows and
changes nothing. Exit code 0 means no differences.
"""

import sys
from typing import Any

from sqlalchemy import select

from app.core.database import SessionLocal
from app.models.restaurant import Dish, Restaurant
from app.seed.dataset_import import dish_row, load_json, restaurant_row


def _compare(label: str, expected: list[dict[str, Any]], rows: list) -> list[str]:
    problems = []
    stored = {r.source_id: r for r in rows}
    source = {e["source_id"]: e for e in expected}
    problems += [f"{label} {i}: missing from the database" for i in sorted(source.keys() - stored.keys())]
    problems += [f"{label} {i}: not in the dataset" for i in sorted(stored.keys() - source.keys())]
    for source_id in sorted(source.keys() & stored.keys()):
        for field, value in source[source_id].items():
            actual = getattr(stored[source_id], field)
            if actual != value:
                problems.append(f"{label} {source_id}: {field} is {actual!r}, dataset has {value!r}")
    return problems


def verify(session) -> list[str]:
    """Return one line per difference (empty list = exact match)."""
    restaurants = list(session.scalars(select(Restaurant)))
    ids = {r.source_id: r.id for r in restaurants}
    expected_restaurants = [restaurant_row(r) for r in load_json("restaurants.json")]
    expected_dishes = []
    for record in load_json("dishes.json"):
        # a dish whose restaurant is missing is still reported, not dropped
        row = dish_row(record, {record["restaurant_id"]: ids.get(record["restaurant_id"])})
        if row is not None:
            expected_dishes.append(row)
    return (
        _compare("restaurant", [r for r in expected_restaurants if r], restaurants)
        + _compare("dish", expected_dishes, list(session.scalars(select(Dish))))
    )


def main() -> int:
    if SessionLocal is None:
        print("Database is not configured (DATABASE_URL missing)")
        return 1
    with SessionLocal() as session:
        problems = verify(session)
    for line in problems[:50]:
        print(line)
    print(f"{len(problems)} difference(s) between the dataset and the database")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
