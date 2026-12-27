"""Offline tests for the SQLAlchemy model definitions (no DB required)."""

import uuid

from sqlalchemy import CheckConstraint, ForeignKeyConstraint, UniqueConstraint

from app.core.database import Base
from app.models import (
    Cart,
    CartItem,
    Dish,
    Favorite,
    Order,
    OrderConfirmation,
    OrderItem,
    Restaurant,
    User,
    UserAddress,
    UserProfile,
)

EXPECTED_TABLES = {
    "users",
    "user_profiles",
    "restaurants",
    "dishes",
    "carts",
    "cart_items",
    "orders",
    "order_items",
    "order_confirmations",
    "favorites",
    "user_addresses",
    "coupons",
    "cart_coupons",
    "coupon_redemptions",
<<<<<<< Updated upstream
    "order_tracking",
    "order_riders",
    "email_otps",
=======
>>>>>>> Stashed changes
}

MODELS = [
    User, UserProfile, Restaurant, Dish, Cart, CartItem,
    Order, OrderItem, OrderConfirmation, Favorite, UserAddress,
]


def test_all_models_registered_in_foodpilot_schema() -> None:
    foodpilot_tables = {
        name.split(".", 1)[1]
        for name in Base.metadata.tables
        if name.startswith("foodpilot.")
    }
    assert foodpilot_tables == EXPECTED_TABLES
    for model in MODELS:
        assert model.__table__.schema == "foodpilot"


def test_uuid_primary_keys() -> None:
    for model in MODELS:
        pk_cols = [c for c in model.__table__.columns if c.primary_key]
        assert len(pk_cols) == 1
        assert isinstance(pk_cols[0].type, __import__("sqlalchemy").Uuid)


def test_dataset_source_ids_unique() -> None:
    for model in (Restaurant, Dish):
        col = model.__table__.c.source_id
        assert col.unique is True
        assert col.nullable is False


def test_foreign_keys() -> None:
    def fk_targets(model):
        targets = set()
        for constraint in model.__table__.constraints:
            if isinstance(constraint, ForeignKeyConstraint):
                for fk in constraint.elements:
                    targets.add((fk.parent.name, fk.column.table.name))
        return targets

    assert ("user_id", "users") in fk_targets(UserProfile)
    assert ("user_id", "users") in fk_targets(Cart)
    assert ("cart_id", "carts") in fk_targets(CartItem)
    assert ("dish_id", "dishes") in fk_targets(CartItem)
    assert ("user_id", "users") in fk_targets(Order)
    assert ("order_id", "orders") in fk_targets(OrderItem)
    assert ("dish_id", "dishes") in fk_targets(OrderItem)
    assert ("restaurant_id", "restaurants") in fk_targets(Dish)


def test_unique_and_check_constraints() -> None:
    cart_item_uqs = [
        c for c in CartItem.__table__.constraints if isinstance(c, UniqueConstraint)
    ]
    assert any({c.name for c in c.columns} == {"cart_id", "dish_id"} for c in cart_item_uqs)

    order_item_uqs = [
        c for c in OrderItem.__table__.constraints if isinstance(c, UniqueConstraint)
    ]
    assert any({c.name for c in c.columns} == {"order_id", "dish_id"} for c in order_item_uqs)

    dish_checks = {c.name for c in Dish.__table__.constraints if isinstance(c, CheckConstraint)}
    assert "ck_dishes_spice_level" in dish_checks
    assert "ck_dishes_veg_type" in dish_checks


def test_relationship_directions() -> None:
    assert User.profile.property.uselist is False
    assert User.cart.property.uselist is False
    assert User.orders.property.uselist is True
    assert Restaurant.dishes.property.uselist is True
    assert Dish.restaurant.property.uselist is False
    assert Cart.items.property.uselist is True
    assert Order.items.property.uselist is True


def test_model_instantiation() -> None:
    """Models can be instantiated with Python-side defaults (no DB)."""
    dish = Dish(
        source_id="D0001",
        restaurant_id=uuid.uuid4(),
        name="Test Dish",
        veg_type="veg",
        spice_level=0,
        allergens=["gluten"],
        price=100,
        prep_minutes=15,
    )
    assert dish.spice_level == 0
    assert dish.allergens == ["gluten"]
