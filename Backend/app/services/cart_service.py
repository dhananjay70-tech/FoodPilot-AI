"""Cart business logic (reusable by routes and future MCP tools).

Business rules:
- One cart per user; all operations are scoped to the authenticated user.
- Prices are ALWAYS taken from the database, never from the client.
- Multi-restaurant carts are allowed (assessment does not forbid them);
  responses group subtotals per restaurant.
- Dishes from closed restaurants (is_open=false) cannot be added or ordered.
- Adding an existing dish increments its quantity.
- Quantity must be a positive integer (1-99).
"""

import uuid
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.core.config import settings
from app.guardrails import allergens as allergen_rules
from app.guardrails import budget as budget_rules
from app.guardrails import diet as diet_rules
from app.models.cart import Cart, CartItem
from app.models.offer import CartCoupon
from app.models.restaurant import Dish, Restaurant
from app.models.user import User
from app.services import coupon_service, location_service
from app.services.dish_service import resolve_dish


class CartError(Exception):
    """Business-rule violation; carries an HTTP-friendly message."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def get_or_create_cart(session: Session, user: User) -> Cart:
    user_id = user.id
    query = select(Cart).where(Cart.user_id == user_id).with_for_update()
    cart = session.scalar(query)
    if cart is None:
        cart = Cart(user_id=user_id)
        session.add(cart)
        try:
            session.commit()
        except IntegrityError:
            # a parallel request created this user's cart first; use that one
            session.rollback()
            return session.scalars(query).one()
        session.refresh(cart)
    return cart


def _load_cart(session: Session, cart: Cart) -> Cart:
    """Re-query the cart with items -> dish -> restaurant eagerly loaded."""
    return session.scalar(
        select(Cart)
        .where(Cart.id == cart.id)
        .options(
            selectinload(Cart.items)
            .selectinload(CartItem.dish)
            .selectinload(Dish.restaurant)
        )
    )


def cart_totals(items: list[CartItem]) -> tuple[Decimal, Decimal, Decimal, int]:
    """Return (items_subtotal, delivery_fee, grand_total, item_count)."""
    subtotal = sum(
        (item.dish.price * item.quantity for item in items if item.dish),
        Decimal("0"),
    )
    delivery_fee = Decimal(str(settings.delivery_fee)) if items else Decimal("0")
    return subtotal, delivery_fee, subtotal + delivery_fee, sum(
        i.quantity for i in items
    )


def build_cart_response(session: Session, cart: Cart) -> dict:
    """Structured cart payload shared by routes and future tools."""
    cart = _load_cart(session, cart)
    items_out = []
    restaurant_subtotals: dict[uuid.UUID, dict] = {}

    for item in cart.items:
        dish: Dish = item.dish
        rest: Restaurant = dish.restaurant
        unit_price = dish.price
        line_total = unit_price * item.quantity
        items_out.append(
            {
                "id": item.id,
                "dish_id": dish.id,
                "dish_source_id": dish.source_id,
                "dish_name": dish.name,
                "veg_type": dish.veg_type,
                "jain_friendly": dish.jain_friendly,
                "spice_level": dish.spice_level,
                "allergens": dish.allergens or [],
                "unit_price": unit_price,
                "quantity": item.quantity,
                "line_total": line_total,
                "restaurant_id": rest.id,
                "restaurant_name": rest.name,
                "restaurant_is_open": rest.is_open,
            }
        )
        agg = restaurant_subtotals.setdefault(
            rest.id,
            {"restaurant_id": rest.id, "restaurant_name": rest.name,
             "subtotal": Decimal("0"), "item_count": 0},
        )
        agg["subtotal"] += line_total
        agg["item_count"] += item.quantity

    items_subtotal, delivery_fee, grand_total, item_count = cart_totals(cart.items)

    # an applied coupon that no longer qualifies gives no discount, and says why
    discount = Decimal("0")
    coupon_out = None
    coupon_error = None
    applied = session.scalar(select(CartCoupon).where(CartCoupon.cart_id == cart.id))
    if applied is not None:
        coupon = applied.coupon
        coupon_out = {"code": coupon.code, "description": coupon.description}
        coupon_error = coupon_service.rejection(session, coupon, cart.user, items_subtotal)
        if coupon_error is None:
            discount = coupon_service.discount_for(coupon, items_subtotal)
    grand_total -= discount

    # Budget guardrail: profile budget = max intended spend per order
    profile = cart.user.profile if cart.user else None
    budget = profile.budget if profile else None
    budget_exceeded = budget_rules.exceeds_budget(grand_total, budget)

    # the delivery city may have changed since these dishes were added
    delivery_error = next(
        filter(None, (location_service.delivery_problem(i.dish.restaurant, profile)
                      for i in cart.items)), None)

    return {
        "delivery_error": delivery_error,
        "id": cart.id,
        "items": items_out,
        "restaurant_subtotals": list(restaurant_subtotals.values()),
        "items_subtotal": items_subtotal,
        "delivery_fee": delivery_fee,
        "discount_amount": discount,
        "coupon": coupon_out,
        "coupon_error": coupon_error,
        "grand_total": grand_total,
        "item_count": item_count,
        "budget": budget,
        "budget_exceeded": budget_exceeded,
    }


def get_cart(session: Session, user: User) -> dict:
    """Return the user's cart (created empty if none exists)."""
    cart = get_or_create_cart(session, user)
    return build_cart_response(session, cart)


def apply_coupon(session: Session, user: User, code: str) -> dict:
    """Attach a coupon to the cart. Replaces any coupon already there."""
    cart = get_or_create_cart(session, user)
    coupon = coupon_service.find(session, code)
    if coupon is None:
        raise CartError("That coupon code is not valid.", status_code=404)
    applied = session.scalar(select(CartCoupon).where(CartCoupon.cart_id == cart.id))
    if applied is not None and applied.coupon_id == coupon.id:
        raise CartError("That coupon is already applied.", status_code=409)
    subtotal = build_cart_response(session, cart)["items_subtotal"]
    reason = coupon_service.rejection(session, coupon, user, subtotal)
    if reason:
        raise CartError(reason, status_code=409)
    if applied is None:
        session.add(CartCoupon(cart_id=cart.id, coupon_id=coupon.id))
    else:
        applied.coupon = coupon
    session.commit()
    return build_cart_response(session, cart)


def remove_coupon(session: Session, user: User) -> dict:
    cart = get_or_create_cart(session, user)
    applied = session.scalar(select(CartCoupon).where(CartCoupon.cart_id == cart.id))
    if applied is not None:
        session.delete(applied)
        session.commit()
    return build_cart_response(session, cart)


def add_item(session: Session, user: User, dish_ref: str, quantity: int) -> dict:
    """Add a dish to the user's cart, or increment quantity if present."""
    if quantity < 1:
        raise CartError("quantity must be a positive integer")
    if quantity > 99:
        raise CartError("quantity per dish cannot exceed 99", status_code=422)
    dish = resolve_dish(session, dish_ref)
    if dish is None:
        raise CartError("Dish not found", status_code=404)
    restaurant = dish.restaurant
    if restaurant is not None and not restaurant.is_open:
        raise CartError(
            f"{restaurant.name} is currently closed and cannot take orders",
            status_code=409,
        )

    # Allergen guardrail: never add a dish declaring a profile allergen
    profile = user.profile
    conflicts = allergen_rules.conflicting_allergens(
        dish.allergens, profile.allergens if profile else None
    )
    if conflicts:
        raise CartError(
            "Dish contains allergen(s) declared in your profile: "
            + ", ".join(conflicts),
            status_code=409,
        )

    # Diet guardrail: dish must satisfy the user's profile diet
    if profile is not None and profile.diet:
        if not diet_rules.dish_satisfies_diet(
            dish.veg_type, dish.jain_friendly, profile.diet
        ):
            raise CartError(
                f"'{dish.name}' does not match your diet preference "
                f"'{profile.diet}'",
                status_code=409,
            )

    # Delivery area: only the delivery city's restaurants
    if restaurant is not None:
        problem = location_service.delivery_problem(restaurant, profile)
        if problem:
            raise CartError(problem, status_code=409)

    cart = get_or_create_cart(session, user)
    existing = session.scalar(
        select(CartItem).where(
            CartItem.cart_id == cart.id, CartItem.dish_id == dish.id
        )
    )
    if existing is not None:
        existing.quantity += quantity
        if existing.quantity > 99:
            raise CartError("quantity per dish cannot exceed 99", status_code=422)
    else:
        session.add(CartItem(cart_id=cart.id, dish_id=dish.id, quantity=quantity))
    session.commit()
    session.refresh(cart)
    return build_cart_response(session, cart)


def update_item(
    session: Session, user: User, item_id: uuid.UUID, quantity: int
) -> dict:
    """Update an item's quantity. Item must belong to the user's cart."""
    if quantity < 1:
        raise CartError("quantity must be a positive integer; use DELETE to remove")
    if quantity > 99:
        raise CartError("quantity per dish cannot exceed 99", status_code=422)
    cart = get_or_create_cart(session, user)
    item = session.scalar(
        select(CartItem).where(
            CartItem.id == item_id, CartItem.cart_id == cart.id
        )
    )
    if item is None:
        raise CartError("Cart item not found", status_code=404)
    item.quantity = quantity
    session.commit()
    session.refresh(cart)
    return build_cart_response(session, cart)


def remove_item(session: Session, user: User, item_id: uuid.UUID) -> dict:
    """Remove an item from the user's cart."""
    cart = get_or_create_cart(session, user)
    item = session.scalar(
        select(CartItem).where(
            CartItem.id == item_id, CartItem.cart_id == cart.id
        )
    )
    if item is None:
        raise CartError("Cart item not found", status_code=404)
    session.delete(item)
    session.commit()
    session.refresh(cart)
    return build_cart_response(session, cart)


def clear_cart(session: Session, user: User) -> dict:
    """Remove all items from the user's cart."""
    cart = get_or_create_cart(session, user)
    for item in list(cart.items):
        session.delete(item)
    session.commit()
    session.refresh(cart)
    return build_cart_response(session, cart)
