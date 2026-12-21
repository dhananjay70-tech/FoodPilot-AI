"""Import the read-only Twiggy Genie dataset into the foodpilot schema.

Reads dataset/restaurants.json and dataset/dishes.json and inserts them into
foodpilot.restaurants / foodpilot.dishes. The import is idempotent: rows are
keyed by their original source ids (R001..R120, D0001..D3000) and conflicting
rows are skipped.

Run from the Backend directory:

    python -m app.seed.dataset_import
"""

import json
import logging
import sys
from decimal import Decimal
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.core.database import SessionLocal
from app.models.restaurant import Dish, Restaurant

logger = logging.getLogger(__name__)

DATASET_DIR = Path(__file__).resolve().parents[3] / "dataset"
BATCH_SIZE = 500

RESTAURANT_REQUIRED = ("id", "name", "city", "cuisine")
DISH_REQUIRED = ("id", "restaurant_id", "name", "veg_type", "price", "spice_level", "prep_minutes")


def load_json(filename: str) -> list[dict[str, Any]]:
    path = DATASET_DIR / filename
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, list):
        raise ValueError(f"{filename} must contain a JSON array")
    return data


def restaurant_row(rec: dict[str, Any]) -> dict[str, Any] | None:
    if any(rec.get(k) in (None, "") for k in RESTAURANT_REQUIRED):
        return None
    return {
        "source_id": str(rec["id"]),
        "name": str(rec["name"]),
        "city": str(rec["city"]),
        "cuisine": str(rec["cuisine"]),
        "description": rec.get("description"),
        "lat": Decimal(str(rec["lat"])) if rec.get("lat") is not None else None,
        "lng": Decimal(str(rec["lng"])) if rec.get("lng") is not None else None,
        "rating": Decimal(str(rec["rating"])) if rec.get("rating") is not None else None,
        "open_hours": rec.get("open_hours"),
        "is_open": bool(rec.get("is_open", True)),
        "price_band": rec.get("price_band"),
    }


def dish_row(rec: dict[str, Any], restaurant_ids: dict[str, Any]) -> dict[str, Any] | None:
    if any(rec.get(k) in (None, "") for k in DISH_REQUIRED):
        return None
    restaurant_id = restaurant_ids.get(str(rec["restaurant_id"]))
    if restaurant_id is None:
        return None
    allergens = rec.get("allergens") or []
    if not isinstance(allergens, list):
        allergens = [str(allergens)]
    return {
        "source_id": str(rec["id"]),
        "restaurant_id": restaurant_id,
        "name": str(rec["name"]),
        "veg_type": str(rec["veg_type"]),
        "jain_friendly": bool(rec.get("jain_friendly", False)),
        "spice_level": int(rec["spice_level"]),
        "allergens": [str(a) for a in allergens],
        "price": Decimal(str(rec["price"])),
        "prep_minutes": int(rec["prep_minutes"]),
        "rating": Decimal(str(rec["rating"])) if rec.get("rating") is not None else None,
    }


def _insert_chunked(session, model, rows: list[dict[str, Any]]) -> int:
    """Insert rows in batches, skipping rows whose source_id already exists.

    Returns the number of rows actually inserted (RETURNING is used because
    psycopg3 reports rowcount=-1 for multi-row INSERT ... ON CONFLICT).
    """
    inserted = 0
    for start in range(0, len(rows), BATCH_SIZE):
        chunk = rows[start : start + BATCH_SIZE]
        stmt = (
            pg_insert(model)
            .values(chunk)
            .on_conflict_do_nothing(index_elements=["source_id"])
            .returning(model.source_id)
        )
        inserted += len(session.execute(stmt).all())
        logger.info("  inserted %d/%d %s so far", inserted, len(rows), model.__tablename__)
    return inserted


def import_dataset(session) -> dict[str, int]:
    """Import restaurants then dishes. Returns a summary dict."""
    restaurants_raw = load_json("restaurants.json")
    dishes_raw = load_json("dishes.json")
    logger.info("Dataset: %d restaurants, %d dishes", len(restaurants_raw), len(dishes_raw))

    restaurant_rows, skipped_r = [], 0
    for rec in restaurants_raw:
        row = restaurant_row(rec)
        if row is None:
            skipped_r += 1
            logger.warning("Skipping invalid restaurant record: %s", rec.get("id"))
        else:
            restaurant_rows.append(row)

    with session.begin():
        r_inserted = _insert_chunked(session, Restaurant, restaurant_rows)

        # Map source_id -> restaurant UUID for dish FK resolution.
        restaurant_ids = {
            source_id: rid
            for rid, source_id in session.execute(
                select(Restaurant.id, Restaurant.source_id)
            ).all()
        }
        logger.info("Resolved %d restaurant ids", len(restaurant_ids))

        dish_rows, skipped_d, skipped_orphan = [], 0, 0
        for rec in dishes_raw:
            row = dish_row(rec, restaurant_ids)
            if row is None:
                if any(rec.get(k) in (None, "") for k in DISH_REQUIRED):
                    skipped_d += 1
                    logger.warning("Skipping invalid dish record: %s", rec.get("id"))
                else:
                    skipped_orphan += 1
                    logger.warning(
                        "Skipping dish %s: unknown restaurant_id %s",
                        rec.get("id"), rec.get("restaurant_id"),
                    )
            else:
                dish_rows.append(row)

        d_inserted = _insert_chunked(session, Dish, dish_rows)

    return {
        "restaurants_seen": len(restaurants_raw),
        "restaurants_inserted": r_inserted,
        "restaurants_skipped": skipped_r,
        "dishes_seen": len(dishes_raw),
        "dishes_inserted": d_inserted,
        "dishes_skipped_invalid": skipped_d,
        "dishes_skipped_orphan": skipped_orphan,
    }


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    if SessionLocal is None:
        logger.error("Database is not configured (DATABASE_URL missing)")
        return 1
    session = SessionLocal()
    try:
        summary = import_dataset(session)
    finally:
        session.close()
    logger.info("Import summary: %s", summary)
    return 0


if __name__ == "__main__":
    sys.exit(main())
