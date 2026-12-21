"""Offline tests for the dataset import mapping logic (read-only dataset)."""

from app.seed.dataset_import import (
    DATASET_DIR,
    dish_row,
    load_json,
    restaurant_row,
)


def test_dataset_files_present_and_counts() -> None:
    restaurants = load_json("restaurants.json")
    dishes = load_json("dishes.json")
    assert len(restaurants) == 120
    assert len(dishes) == 3000
    assert (DATASET_DIR / "restaurants.csv").exists()
    assert (DATASET_DIR / "dishes.csv").exists()


def test_restaurant_row_mapping() -> None:
    rec = {
        "id": "R001",
        "name": "Chaat Hub 1",
        "city": "Bengaluru",
        "cuisine": "South Indian",
        "description": "desc",
        "lat": 13.04221,
        "lng": 77.61355,
        "rating": 4.7,
        "open_hours": "10:00-23:00",
        "is_open": True,
        "price_band": 2,
    }
    row = restaurant_row(rec)
    assert row is not None
    assert row["source_id"] == "R001"
    assert row["name"] == "Chaat Hub 1"
    assert row["is_open"] is True
    assert str(row["rating"]) == "4.7"


def test_restaurant_row_rejects_missing_required() -> None:
    assert restaurant_row({"id": "R999", "name": "X"}) is None
    assert restaurant_row({}) is None


def test_dish_row_mapping() -> None:
    restaurant_ids = {"R001": "uuid-1"}
    rec = {
        "id": "D0001",
        "restaurant_id": "R001",
        "name": "Mysore Masala Dosa",
        "veg_type": "veg",
        "jain_friendly": False,
        "spice_level": 4,
        "allergens": ["gluten"],
        "price": 343,
        "prep_minutes": 10,
        "rating": 4.1,
    }
    row = dish_row(rec, restaurant_ids)
    assert row is not None
    assert row["source_id"] == "D0001"
    assert row["restaurant_id"] == "uuid-1"
    assert row["allergens"] == ["gluten"]
    assert row["spice_level"] == 4


def test_dish_row_rejects_invalid_and_orphans() -> None:
    restaurant_ids = {"R001": "uuid-1"}
    assert dish_row({}, restaurant_ids) is None
    orphan = {
        "id": "D9999",
        "restaurant_id": "R999",
        "name": "X",
        "veg_type": "veg",
        "price": 1,
        "spice_level": 1,
        "prep_minutes": 5,
    }
    assert dish_row(orphan, restaurant_ids) is None


def test_dish_row_handles_missing_allergens() -> None:
    restaurant_ids = {"R001": "uuid-1"}
    rec = {
        "id": "D0002",
        "restaurant_id": "R001",
        "name": "X",
        "veg_type": "veg",
        "price": 100,
        "spice_level": 0,
        "prep_minutes": 10,
    }
    row = dish_row(rec, restaurant_ids)
    assert row is not None
    assert row["allergens"] == []
    assert row["rating"] is None
