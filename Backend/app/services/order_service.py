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
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.config import settings
from app.guardrails import allergens as allergen_rules
from app.guardrails import budget as budget_rules
from app.guardrails import diet as diet_rules
from app.models.cart import Cart, CartItem
from app.models.offer import CartCoupon, Coupon, CouponRedemption
from app.models.order import Order, OrderItem
from app.models.restaurant import Dish, Restaurant
from app.models.tracking import OrderTracking
from app.models.user import User
from app.services import cart_service, coupon_service, location_service
from app.services.eta_service import profile_coordinates


class OrderError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def place_order(session: Session, user: User,
                expected_total: Decimal | None = None) -> Order:
    """Convert the user's cart into an order. Returns the created Order.

    With `expected_total` (the total the user was shown), the order is refused
    if the amount to charge has changed since, e.g. a coupon ran out.
    """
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
    delivery_problems: set[str] = set()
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
        if rest is not None:
            problem = location_service.delivery_problem(rest, profile)
            if problem:
                delivery_problems.add(problem)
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
    if delivery_problems:
        raise OrderError(" ".join(sorted(delivery_problems)), status_code=409)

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

    applied = session.scalar(select(CartCoupon).where(CartCoupon.cart_id == cart.id))
    if applied is not None:
        # lock the coupon so parallel checkouts cannot exceed its limits
        coupon = session.scalar(
            select(Coupon).where(Coupon.id == applied.coupon_id).with_for_update())
        if coupon_service.rejection(session, coupon, user, order_items_subtotal) is None:
            discount = coupon_service.discount_for(coupon, order_items_subtotal)
            order.total_amount -= discount
            order.coupon_redemption = CouponRedemption(
                coupon_id=coupon.id, user_id=user.id, code=coupon.code,
                discount_amount=discount)

    if expected_total is not None and order.total_amount != expected_total:
        total = order.total_amount
        session.rollback()
        raise OrderError(
            f"The total changed to ₹{total:.2f}. Please review the order again.",
            status_code=409,
        )

    # Budget guardrail: profile budget caps the order grand total
    budget = profile.budget if profile else None
    if budget_rules.exceeds_budget(order.total_amount, budget):
        session.rollback()
        raise OrderError(
            f"Order total {order.total_amount} exceeds your budget of {budget}",
            status_code=422,
        )

    lat, lng = profile_coordinates(user)
    address = None
    if profile and profile.address:
        parts = [profile.address, profile.locality, profile.city]
        address = ", ".join(p for p in parts if p)
    session.add(OrderTracking(order_id=order.id, dest_lat=lat, dest_lng=lng,
                              delivery_address=address))

    # Clear the cart inside the same transaction
    for item in items:
        session.delete(item)
    if applied is not None:
        session.delete(applied)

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
    redemption = order.coupon_redemption
    discount = redemption.discount_amount if redemption else Decimal("0")
    delivery_fee = order.total_amount - items_subtotal + discount
    return {
        "id": order.id,
        "status": order.status,
        "items": items_out,
        "restaurant_subtotals": list(restaurant_subtotals.values()),
        "items_subtotal": items_subtotal,
        "delivery_fee": delivery_fee,
        "discount_amount": discount,
        "coupon_code": redemption.code if redemption else None,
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


def reorder(session: Session, user: User, order_id: uuid.UUID) -> dict:
    """Put a past order's dishes back into the cart. Places no order.

    Every line goes through `cart_service.add_item`, so today's price and the
    closed-restaurant, diet and allergen rules apply; refused lines are listed.
    """
    order = session.scalar(
        select(Order).where(Order.id == order_id, Order.user_id == user.id)
    )
    if order is None:
        raise OrderError("Order not found", status_code=404)
    lines = session.execute(
        select(OrderItem.dish_id, OrderItem.dish_name, OrderItem.quantity)
        .where(OrderItem.order_id == order.id)
        .order_by(OrderItem.created_at)
    ).all()
    added: list[str] = []
    skipped: list[dict] = []
    for dish_id, name, quantity in lines:
        try:
            cart_service.add_item(session, user, str(dish_id), quantity)
            added.append(name)
        except cart_service.CartError as exc:
            session.rollback()
            skipped.append({"name": name, "reason": exc.message})
    return {"added": added, "skipped": skipped,
            "cart": cart_service.get_cart(session, user)}


CANCELLABLE_STATUSES = ("placed", "confirmed")


def cancel_order(
    session: Session, user: User, order_id: uuid.UUID
) -> dict:
    """Cancel the user's order. Only allowed before preparation starts.

    Returns the updated order payload; raises OrderError otherwise.
    """
    order = session.scalar(
        select(Order).where(Order.id == order_id, Order.user_id == user.id)
        .with_for_update(of=Order)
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


def order_stats(session: Session, user: User, tz_offset_minutes: int = 0,
                months: int = 6) -> dict:
    """Counts and spend over all of the user's orders.

    Cancelled orders are counted separately and never as spending. Months are
    the caller's local ones (`tz_offset_minutes` east of UTC).
    """
    shift = timedelta(minutes=tz_offset_minutes)
    local_now = datetime.now(timezone.utc) + shift
    keys = []
    year, month = local_now.year, local_now.month
    for _ in range(months):
        keys.append(f"{year:04d}-{month:02d}")
        year, month = (year, month - 1) if month > 1 else (year - 1, 12)
    buckets = {k: {"month": k, "orders": 0, "spent": Decimal("0")} for k in reversed(keys)}

    orders = cancelled = 0
    spent = Decimal("0")
    rows = session.execute(
        select(Order.created_at, Order.total_amount, Order.status)
        .where(Order.user_id == user.id)
    ).all()
    for created_at, total, status in rows:
        if status == "cancelled":
            cancelled += 1
            continue
        orders += 1
        spent += total
        if created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=timezone.utc)
        bucket = buckets.get((created_at.astimezone(timezone.utc) + shift).strftime("%Y-%m"))
        if bucket:
            bucket["orders"] += 1
            bucket["spent"] += total
    saved = session.scalar(
        select(func.sum(CouponRedemption.discount_amount))
        .join(Order, Order.id == CouponRedemption.order_id)
        .where(Order.user_id == user.id, Order.status != "cancelled")
    ) or Decimal("0")
    return {
        "order_count": orders, "cancelled_count": cancelled, "total_spent": spent,
        "total_saved": saved,
        "monthly": list(buckets.values()),
    }
