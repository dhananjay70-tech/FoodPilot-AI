"""Query-count regression test for checkout.

Runs on a private in-memory SQLite database, never the configured one.
Guards the eager loading in order_service.place_order: the number of SQL
statements must not grow with the number of cart lines (no N+1).
SQLite ignores FOR UPDATE, so locking behaviour is not covered here.
"""

from decimal import Decimal

from sqlalchemy import create_engine, event
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.database import Base
from app.models.cart import Cart, CartItem
from app.models.restaurant import Dish, Restaurant
from app.models.user import FOOTPILOT_SCHEMA, User, UserProfile
from app.services import order_service


@compiles(JSONB, "sqlite")
def _jsonb_on_sqlite(element, compiler, **kw):
    return "JSON"


def _checkout_selects(lines: int) -> list[str]:
    """Place an order with `lines` cart lines, each from its own restaurant,
    and return the SELECT statements checkout issued."""
    engine = create_engine(
        "sqlite://",
        poolclass=StaticPool,
        execution_options={"schema_translate_map": {FOOTPILOT_SCHEMA: None}},
    )
    Base.metadata.create_all(engine)
    try:
        with Session(engine, autoflush=False) as session:
            user = User(email="query-count@example.com", password_hash="x")
            user.profile = UserProfile()
            user.cart = Cart()
            for n in range(lines):
                restaurant = Restaurant(
                    source_id=f"R{n}", name=f"R{n}", city="Delhi", cuisine="x"
                )
                dish = Dish(
                    source_id=f"D{n}", restaurant=restaurant, name=f"D{n}",
                    veg_type="veg", spice_level=0, allergens=[],
                    price=Decimal("100"), prep_minutes=10,
                )
                user.cart.items.append(CartItem(dish=dish, quantity=1))
            session.add(user)
            session.commit()
            user_id = user.id

        with Session(engine, autoflush=False) as session:
            user = session.get(User, user_id)
            selects: list[str] = []

            @event.listens_for(engine, "before_cursor_execute")
            def _record(conn, cursor, statement, *args):
                if statement.lstrip().upper().startswith("SELECT"):
                    selects.append(statement)

            order = order_service.place_order(session, user)
            assert order.total_amount >= Decimal("100") * lines
            return selects
    finally:
        engine.dispose()


def test_checkout_query_count_does_not_grow_with_cart_size():
    one, many = _checkout_selects(1), _checkout_selects(8)
    assert len(many) == len(one), "\n".join(many)
