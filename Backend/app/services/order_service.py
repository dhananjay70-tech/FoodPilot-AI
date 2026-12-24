"""Order/checkout business logic (reusable by routes and future MCP tools).

Checkout runs in a single transaction:
1. Lock the user's cart row (serializes concurrent checkouts).
2. Require at least one item.
3. Reload dishes + restaurants fresh from the DB.
4. Reject dishes whose restaurant is closed.
5. Re-price everything server-side; snapshot dish_name + unit_price.
6. Create Order (status='placed') + OrderItems.
7. Clear the cart — only after the order is fully built, same transaction.

Any failure rolls back everything, so a failed checkout never loses the cart
and never creates partial orders. Because the cart is emptied inside the same
transaction, a duplicate POST /orders sees an empty cart and is rejected.
"""

import uuid
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.config import settings
from app.guardrails import allergens as allergen_rules
from app.guardrails import budget as budget_rules
from app.guardrails import diet as diet_rules
from app.models.cart import Cart, CartItem
from app.models.order import Order, OrderItem
from app.models.restaurant import Dish, Restaurant
from app.models.user import User


class OrderError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def place_order(session: Session, user: User) -> Order:
    """Convert the user's cart into an order. Returns the created Order."""
    cart = session.scalar(
        select(Cart)
        .where(Cart.user_id == user.id)
        .with_for_update()
    )
    if cart is None or not cart.items:
        raise OrderError("Cart is empty", status_code=409)

    # Reload items -> dish -> restaurant fresh (prices may have changed)
    items = session.scalars(
        select(CartItem)
        .where(CartItem.cart_id == cart.id)
        .options(
            selectinload(CartItem.dish).selectinload(Dish.restaurant)
        )
        .with_for_update(of=CartItem)
    ).all()
    if not items:
        raise OrderError("Cart is empty", status_code=409)

    # Validate every line against current DB state
    closed_restaurants = set()
    allergen_conflicts: set[str] = set()
    diet_violations: set[str] = set()
    profile = user.profile
    user_allergens = profile.allergens if profile else None
    user_diet = profile.diet if profile else None
    for item in items:
        dish = item.dish
        if dish is None:
            raise OrderError("A dish in the cart no longer exists", status_code=409)
        rest = dish.restaurant
        if rest is not None and not rest.is_open:
            closed_restaurants.add(rest.name)
        allergen_conflicts.update(
            allergen_rules.conflicting_allergens(dish.allergens, user_allergens)
        )
        if not diet_rules.dish_satisfies_diet(
            dish.veg_type, dish.jain_friendly, user_diet
        ):
            diet_violations.add(dish.name)
    if closed_restaurants:
        raise OrderError(
            "Cannot order from closed restaurants: "
            + ", ".join(sorted(closed_restaurants)),
            status_code=409,
        )
    if allergen_conflicts:
        raise OrderError(
            "Cart contains dish(es) with allergen(s) declared in your profile: "
            + ", ".join(sorted(allergen_conflicts)),
            status_code=409,
        )
    if diet_violations:
        raise OrderError(
            "Cart contains dish(es) that do not match your diet preference "
            f"'{user_diet}': " + ", ".join(sorted(diet_violations)),
            status_code=409,
        )

    # Re-price server-side and build order items
    order_items_subtotal = Decimal("0")
    order = Order(user_id=user.id, status="placed", total_amount=Decimal("0"))
    session.add(order)
    session.flush()  # assign order.id

    for item in items:
        dish: Dish = item.dish
        unit_price = dish.price
        line_total = unit_price * item.quantity
        order_items_subtotal += line_total
        session.add(
            OrderItem(
                order_id=order.id,
                dish_id=dish.id,
                dish_name=dish.name,
                quantity=item.quantity,
                unit_price=unit_price,
            )
        )

    delivery_fee = Decimal(str(settings.delivery_fee)) if items else Decimal("0")
    order.total_amount = order_items_subtotal + delivery_fee

    # Budget guardrail: profile budget caps the order grand total
    budget = profile.budget if profile else None
    if budget_rules.exceeds_budget(order.total_amount, budget):
        session.rollback()
        raise OrderError(
            f"Order total {order.total_amount} exceeds your budget of {budget}",
            status_code=422,
        )

    # Clear the cart inside the same transaction
    for item in items:
        session.delete(item)

    session.commit()
    session.refresh(order)
    return order


def build_order_payload(session: Session, order: Order) -> dict:
    """Structured order payload shared by routes and future tools."""
    items = session.scalars(
        select(OrderItem)
        .where(OrderItem.order_id == order.id)
        .options(selectinload(OrderItem.dish).selectinload(Dish.restaurant))
        .order_by(OrderItem.created_at)
    ).all()

    items_out = []
    restaurant_subtotals: dict[uuid.UUID, dict] = {}
    for it in items:
        dish = it.dish
        rest = dish.restaurant if dish else None
        restaurant_id = rest.id if rest else uuid.UUID(int=0)
        restaurant_name = rest.name if rest else "Unknown"
        line_total = it.unit_price * it.quantity
        items_out.append(
            {
                "id": it.id,
                "dish_id": it.dish_id,
                "dish_name": it.dish_name,
                "veg_type": dish.veg_type if dish else None,
                "jain_friendly": dish.jain_friendly if dish else None,
                "allergens": (dish.allergens or []) if dish else [],
                "unit_price": it.unit_price,
                "quantity": it.quantity,
                "line_total": line_total,
                "restaurant_id": restaurant_id,
                "restaurant_name": restaurant_name,
            }
        )
        agg = restaurant_subtotals.setdefault(
            restaurant_id,
            {"restaurant_id": restaurant_id, "restaurant_name": restaurant_name,
             "subtotal": Decimal("0"), "item_count": 0},
        )
        agg["subtotal"] += line_total
        agg["item_count"] += it.quantity

    item_count = sum(i.quantity for i in items)
    items_subtotal = sum(
        (i.unit_price * i.quantity for i in items), Decimal("0")
    )
    delivery_fee = order.total_amount - items_subtotal
    return {
        "id": order.id,
        "status": order.status,
        "items": items_out,
        "restaurant_subtotals": list(restaurant_subtotals.values()),
        "items_subtotal": items_subtotal,
        "delivery_fee": delivery_fee,
        "total_amount": order.total_amount,
        "item_count": item_count,
        "created_at": order.created_at,
        "updated_at": order.updated_at,
    }


def get_order(session: Session, user: User, order_id: uuid.UUID) -> dict | None:
    """Fetch an order belonging to the user; None if missing or foreign."""
    order = session.scalar(
        select(Order).where(Order.id == order_id, Order.user_id == user.id)
    )
    if order is None:
        return None
    return build_order_payload(session, order)


CANCELLABLE_STATUSES = ("placed", "confirmed")


def cancel_order(
    session: Session, user: User, order_id: uuid.UUID
) -> dict:
    """Cancel the user's order. Only allowed before preparation starts.

    Returns the updated order payload; raises OrderError otherwise.
    """
    order = session.scalar(
        select(Order).where(Order.id == order_id, Order.user_id == user.id)
    )
    if order is None:
        raise OrderError("Order not found", status_code=404)
    if order.status not in CANCELLABLE_STATUSES:
        raise OrderError(
            f"Order cannot be cancelled in status '{order.status}'",
            status_code=409,
        )
    order.status = "cancelled"
    session.commit()
    session.refresh(order)
    return build_order_payload(session, order)


def list_orders(
    session: Session, user: User, limit: int = 20, offset: int = 0
) -> tuple[list[dict], int]:
    limit = min(max(limit, 1), 100)
    offset = max(offset, 0)
    total = session.scalar(
        select(func.count(Order.id)).where(Order.user_id == user.id)
    ) or 0
    orders = session.scalars(
        select(Order)
        .where(Order.user_id == user.id)
        .order_by(Order.created_at.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return [build_order_payload(session, o) for o in orders], total
