"""Order tracking rules (reusable by routes; no FastAPI here).

Nothing is invented: a rider position exists only if the assigned partner or an
admin sent it, a step time only if the step was recorded, and an arrival time
only when it can be worked out from those.

A "journey" is one rider's part of one order: that order's restaurants assigned
to them, in pickup order, then the customer. Restaurants of other orders are
never part of it, and a restaurant outside the delivery area is never routed.
"""

import itertools
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import settings
from app.models.order import ORDER_STATUSES, Order, OrderItem
from app.models.restaurant import Dish
from app.models.tracking import OrderRider, OrderTracking
from app.models.user import User
from app.services import routing_service
from app.services.eta_service import haversine_km
from app.services.location_service import SERVICE_RADIUS_KM

FINISHED = ("delivered", "cancelled")
RIDER_VISIBLE = ("confirmed", "preparing", "out_for_delivery")
DESTINATION_EDITABLE = ("placed", "confirmed", "preparing")
# forward-only; cancelling stays with the customer's cancel action
PROGRESS = [s for s in ORDER_STATUSES if s != "cancelled"]
PARTNER_MAY_SET = ("out_for_delivery", "delivered")
STALE_AFTER = timedelta(minutes=2)
STEPS = (("placed", "Order placed"), ("confirmed", "Kitchen confirmed"), ("preparing", "Preparing"),
         ("picked_up", "Rider picked up"), ("on_the_way", "On the way"), ("delivered", "Delivered"))
# a rider this far from every pickup, after collecting, has set off
LEFT_PICKUP_KM = 0.1


class TrackingError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def is_admin(user: User) -> bool:
    allowed = {i.strip().lower() for i in settings.delivery_admin_user_ids.split(",") if i.strip()}
    return str(user.id) in allowed


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def _time(value: str | None) -> datetime | None:
    return _aware(datetime.fromisoformat(value)) if value else None


def _point(lat, lng) -> tuple[float, float] | None:
    return None if lat is None or lng is None else (float(lat), float(lng))


# ---------- reading ----------

def _load(session: Session, order_id: uuid.UUID, lock: bool = False):
    stmt = select(Order).where(Order.id == order_id)
    if lock:
        stmt = stmt.with_for_update(of=Order)
    order = session.scalar(stmt)
    if order is None:
        raise TrackingError("Order not found", 404)
    row = session.scalar(select(OrderTracking).where(OrderTracking.order_id == order.id))
    riders = session.scalars(
        select(OrderRider).where(OrderRider.order_id == order.id).order_by(OrderRider.created_at)
    ).all()
    return order, row, list(riders)


def _pickups(session: Session, order: Order) -> dict[str, dict]:
    """This order's restaurants, with the dishes ordered from each."""
    items = session.scalars(
        select(OrderItem).where(OrderItem.order_id == order.id)
        .options(selectinload(OrderItem.dish).selectinload(Dish.restaurant))
        .order_by(OrderItem.created_at)
    ).all()
    found: dict[str, dict] = {}
    for item in items:
        dish = item.dish
        if dish is None or dish.restaurant is None:
            continue
        rest = dish.restaurant
        point = _point(rest.lat, rest.lng)
        stop = found.setdefault(str(rest.id), {
            "id": str(rest.id), "name": rest.name, "city": rest.city,
            "lat": point[0] if point else None, "lng": point[1] if point else None,
            "prep": 0, "items": [],
        })
        stop["prep"] = max(stop["prep"], dish.prep_minutes or 0)
        stop["items"].append({"name": item.dish_name, "quantity": item.quantity,
                              "line_total": item.unit_price * item.quantity})
    return found


def snapshot(session: Session, user: User, order_id: uuid.UUID) -> dict:
    """Everything read from the database for one tracking view."""
    order, row, riders = _load(session, order_id)
    owner = order.user_id == user.id
    mine = [r for r in riders if r.partner_user_id == user.id]
    if not owner and not mine and not is_admin(user):
        raise TrackingError("Order not found", 404)
    pickups = _pickups(session, order)
    if not owner and not is_admin(user):  # a partner sees their own part only
        riders = mine
        covered = {i for r in mine for i in r.restaurant_ids}
        pickups = {k: v for k, v in pickups.items() if k in covered}

    destination = _point(row.dest_lat, row.dest_lng) if row is not None else None
    contact = (owner or is_admin(user)) and order.status in RIDER_VISIBLE
    return {
        "order_id": order.id,
        "status": order.status,
        "placed_at": _aware(order.created_at),
        "status_changed_at": _aware(order.updated_at),
        "total_amount": order.total_amount,
        "delivery_address": row.delivery_address if row is not None else None,
        "destination": {"lat": destination[0], "lng": destination[1]} if destination else None,
        "step_times": dict(row.step_times or {}) if row is not None else {},
        "pickups": pickups,
        "riders": [{
            "key": str(r.id), "name": r.name, "vehicle_type": r.vehicle_type,
            "phone": r.phone if contact else None,
            "position": _point(r.lat, r.lng),
            "updated_at": _aware(r.location_updated_at) if r.location_updated_at else None,
            "restaurant_ids": list(r.restaurant_ids), "picked_up": dict(r.picked_up),
            "delivered_at": _aware(r.delivered_at) if r.delivered_at else None,
        } for r in riders],
        "can_set_destination": owner and order.status in DESTINATION_EDITABLE,
    }


# ---------- describing (no database) ----------

def pickup_order(stops: list[dict], destination: tuple[float, float] | None) -> list[dict]:
    """The shortest way to visit every pickup and end at the customer."""
    if destination is None or len(stops) < 2:
        return list(stops)

    def length(path):
        points = [(s["lat"], s["lng"]) for s in path] + [destination]
        return sum(haversine_km(*a, *b) for a, b in zip(points, points[1:]))

    if len(stops) > 6:  # too many to try them all: farthest first
        return sorted(stops, key=lambda s: -haversine_km(s["lat"], s["lng"], *destination))
    return list(min(itertools.permutations(stops), key=length))


def _split_reachable(data: dict) -> tuple[list[dict], list[dict]]:
    end = data["destination"]
    near, far = [], []
    for stop in data["pickups"].values():
        if stop["lat"] is None:
            far.append({**stop, "reason": f"{stop['name']}'s location is not recorded."})
            continue
        away = haversine_km(stop["lat"], stop["lng"], end["lat"], end["lng"]) if end else 0
        if away > SERVICE_RADIUS_KM:
            far.append({**stop, "reason": (
                f"{stop['name']} is in {stop['city']}, {away:,.0f} km from this delivery point, "
                "so no rider route can include it.")})
        else:
            near.append(stop)
    return near, far


def _route(data: dict, stops: list[dict], rider: dict | None) -> dict:
    none = {"available": False, "from_rider": False, "distance_km": None, "duration_minutes": None,
            "geometry": [], "direct_km": None, "reason": None}
    if data["status"] in FINISHED or (rider and rider["delivered_at"]):
        return none
    end = data["destination"]
    if not end:
        return {**none, "reason": "Set the delivery point to see the route."}
    if not stops:
        return {**none, "reason": "No restaurant in this order is within the delivery area of this point."}
    from_rider = bool(rider and rider["location"])
    if from_rider:
        ahead = [s for s in stops if not s["picked_up"]]
        points = [(rider["location"]["lat"], rider["location"]["lng"])]
    else:
        ahead, points = stops, []
    points += [(s["lat"], s["lng"]) for s in ahead] + [(end["lat"], end["lng"])]
    found = routing_service.road_route(points)
    if found:
        return {**none, **found, "available": True, "from_rider": from_rider}
    direct = sum(haversine_km(*a, *b) for a, b in zip(points, points[1:]))
    return {**none, "from_rider": from_rider, "direct_km": round(direct, 2),
            "reason": "Road routing is unavailable right now."}


def _eta(data: dict, stops: list[dict], rider: dict | None, route: dict) -> dict:
    status = data["status"]

    def none(message):
        return {"at": None, "message": message}

    if status == "delivered" or (rider and rider["delivered_at"]):
        return none("Delivered.")
    if status == "cancelled":
        return none("This order was cancelled.")
    if status == "placed":
        return none("An arrival time appears once the restaurant confirms the order.")
    location = rider["location"] if rider else None
    collected = bool(stops) and all(s["picked_up"] for s in stops)
    if status == "out_for_delivery" or collected:
        if location is None:
            return none("Waiting for delivery partner location.")
        if location["stale"]:
            return none("The delivery partner's location is out of date.")
        if not route["available"]:
            return none("An arrival time needs a road route.")
        return {"at": location["updated_at"] + timedelta(minutes=route["duration_minutes"]),
                "message": "From the delivery partner's last location. Traffic is not included."}
    if not route["available"]:
        return none("An arrival time needs a road route.")
    since = _time(data["step_times"].get("confirmed")) or data["status_changed_at"]
    at = since + timedelta(minutes=max((s["prep"] for s in stops), default=0) + route["duration_minutes"]
                           + settings.eta_buffer_minutes)
    if location and not location["stale"]:
        at = max(at, location["updated_at"] + timedelta(minutes=route["duration_minutes"]))
    if at < _now():
        return none("This order is running later than first estimated.")
    return {"at": at, "message": "From preparation time and road travel. Traffic is not included."}


def _journey(data: dict, rider: dict | None, stops: list[dict]) -> dict:
    status = data["status"]
    all_collected = status in ("out_for_delivery", "delivered")
    ordered = pickup_order(stops, (data["destination"]["lat"], data["destination"]["lng"])
                           if data["destination"] else None)
    ordered = [{**s, "sequence": n, "of": len(ordered), "picked_up": all_collected
                or bool(rider and s["id"] in rider["picked_up"])} for n, s in enumerate(ordered, 1)]

    view = None
    if rider is not None:
        location = None
        if status in RIDER_VISIBLE and not rider["delivered_at"] and rider["position"] and rider["updated_at"]:
            location = {"lat": rider["position"][0], "lng": rider["position"][1],
                        "updated_at": rider["updated_at"],
                        "stale": _now() - rider["updated_at"] > STALE_AFTER}
        view = {"name": rider["name"], "vehicle_type": rider["vehicle_type"], "phone": rider["phone"],
                "location": location, "delivered_at": rider["delivered_at"]}

    if status in FINISHED:
        message = None
    elif view is None:
        message = "Finding your delivery partner"
    elif view["delivered_at"]:
        message = "Delivered this part of your order."
    elif view["location"] is None:
        message = "Waiting for delivery partner location"
    elif view["location"]["stale"]:
        message = "Showing the delivery partner's last known location."
    else:
        message = "Delivery partner location is live."

    route = _route(data, ordered, view)
    return {"key": rider["key"] if rider else "unassigned", "rider": view, "rider_message": message,
            "stops": ordered, "route": route, "eta": _eta(data, ordered, view, route)}


def _steps(data: dict) -> list[dict]:
    status, times = data["status"], data["step_times"]
    current = {"placed": 0, "confirmed": 1, "preparing": 2, "delivered": 5}.get(status)
    if status == "out_for_delivery":
        current = 4 if times.get("on_the_way") else 3
    steps = []
    for n, (key, label) in enumerate(STEPS):
        if current is None:  # cancelled: only what was recorded happened
            state = "done" if key == "placed" or times.get(key) else "todo"
        elif n < current or status == "delivered":
            state = "done"
        else:
            state = "current" if n == current else "todo"
        at = data["placed_at"] if key == "placed" else _time(times.get(key))
        steps.append({"key": key, "label": label, "state": state, "at": at if state != "todo" else None})
    return steps


def describe(data: dict) -> dict:
    """Stops, routes and estimates. Call with the DB session released."""
    near, far = _split_reachable(data)
    journeys, covered = [], set()
    for rider in data["riders"]:
        covered.update(rider["restaurant_ids"])
        journeys.append(_journey(data, rider, [s for s in near if s["id"] in rider["restaurant_ids"]]))
    waiting = [s for s in near if s["id"] not in covered]
    if waiting or not journeys:
        journeys.append(_journey(data, None, waiting))

    times = [j["eta"]["at"] for j in journeys]
    eta = ({"at": max(times), "message": journeys[0]["eta"]["message"]} if all(times)
           else {"at": None, "message": next(j["eta"]["message"] for j in journeys if not j["eta"]["at"])})
    unreachable = [{**s, "sequence": 0, "of": 0, "picked_up": False} for s in far]
    return {**data, "steps": _steps(data), "journeys": journeys, "unreachable": unreachable, "eta": eta}


# ---------- changes ----------

def _ensure_row(session: Session, order: Order, row: OrderTracking | None) -> OrderTracking:
    if row is None:
        row = OrderTracking(order_id=order.id)
        session.add(row)
    return row


def _record(session: Session, order: Order, row: OrderTracking | None, step: str) -> OrderTracking:
    row = _ensure_row(session, order, row)
    times = dict(row.step_times or {})
    times.setdefault(step, _now().isoformat())
    row.step_times = times  # a new dict, so the change is saved
    return row


def _refuse(user: User, order: Order, riders: list[OrderRider]) -> None:
    """Not this order's partner or an admin. Strangers learn nothing."""
    if order.user_id == user.id:
        raise TrackingError("Only the delivery partner or an admin can do this", 403)
    if any(r.partner_user_id == user.id for r in riders):
        raise TrackingError("That is another delivery partner's pickup", 403)
    raise TrackingError("Order not found", 404)


def set_destination(session: Session, user: User, order_id: uuid.UUID,
                    lat: float, lng: float) -> None:
    order, row, _ = _load(session, order_id, lock=True)
    if order.user_id != user.id:
        raise TrackingError("Order not found", 404)
    if order.status not in DESTINATION_EDITABLE:
        raise TrackingError("The delivery point can no longer be changed", 409)
    row = _ensure_row(session, order, row)
    row.dest_lat, row.dest_lng = round(lat, 6), round(lng, 6)
    session.commit()


def assign_partner(session: Session, user: User, order_id: uuid.UUID, partner_user_id: uuid.UUID,
                   name: str | None = None, phone: str | None = None,
                   vehicle_type: str | None = None, restaurant_ids: list[uuid.UUID] | None = None) -> None:
    """Give a partner some of the order's pickups (all of them by default)."""
    if not is_admin(user):
        raise TrackingError("Admin access required", 403)
    order, row, riders = _load(session, order_id, lock=True)
    if order.status in FINISHED:
        raise TrackingError(f"Order is already {order.status}", 409)
    partner = session.get(User, partner_user_id)
    if partner is None or not partner.is_active:
        raise TrackingError("No active user with that partner id", 404)
    known = _pickups(session, order)
    wanted = [str(i) for i in restaurant_ids] if restaurant_ids else list(known)
    if not set(wanted) <= set(known):
        raise TrackingError("That restaurant is not part of this order", 404)
    _ensure_row(session, order, row)

    rider = next((r for r in riders if r.partner_user_id == partner.id), None)
    for other in riders:
        if other is rider:
            continue
        left = [i for i in other.restaurant_ids if i not in wanted]
        if left:
            other.restaurant_ids = left
        else:
            session.delete(other)
    if rider is None:
        rider = OrderRider(order_id=order.id, partner_user_id=partner.id, restaurant_ids=[], picked_up={})
        session.add(rider)
    rider.restaurant_ids = wanted
    rider.name, rider.phone, rider.vehicle_type = name, phone, vehicle_type
    session.commit()


def update_location(session: Session, user: User, order_id: uuid.UUID, lat: float, lng: float,
                    partner_user_id: uuid.UUID | None = None) -> datetime:
    order, row, riders = _load(session, order_id, lock=True)
    who = partner_user_id if partner_user_id and is_admin(user) else user.id
    rider = next((r for r in riders if r.partner_user_id == who), None)
    if rider is None:
        if not is_admin(user):
            _refuse(user, order, riders)
        if order.status in FINISHED or not riders:
            raise TrackingError("Assign a delivery partner to an active order first", 409)
        if len(riders) > 1:
            raise TrackingError("This order has several riders: name one with partner_user_id", 422)
        rider = riders[0]
    if order.status not in RIDER_VISIBLE or rider.delivered_at:
        raise TrackingError(f"Location updates are not accepted while the order is '{order.status}'", 409)
    rider.lat, rider.lng = round(lat, 6), round(lng, 6)
    rider.location_updated_at = _now()

    if order.status == "out_for_delivery" and not (row and (row.step_times or {}).get("on_the_way")):
        stops = [s for k, s in _pickups(session, order).items()
                 if k in rider.restaurant_ids and s["lat"] is not None]
        if all(haversine_km(lat, lng, s["lat"], s["lng"]) > LEFT_PICKUP_KM for s in stops):
            _record(session, order, row, "on_the_way")
    session.commit()
    return rider.location_updated_at


def _collect(session: Session, order: Order, row: OrderTracking | None, riders: list[OrderRider],
             rider: OrderRider, restaurant_ids: list[str]) -> None:
    now = _now().isoformat()
    rider.picked_up = {**rider.picked_up, **{i: rider.picked_up.get(i, now) for i in restaurant_ids}}
    # out for delivery once nothing is left at any restaurant
    if set(_pickups(session, order)) <= {i for r in riders for i in r.picked_up}:
        order.status = "out_for_delivery"
        _record(session, order, row, "picked_up")


def pick_up(session: Session, user: User, order_id: uuid.UUID, restaurant_id: uuid.UUID) -> None:
    order, row, riders = _load(session, order_id, lock=True)
    rider = next((r for r in riders if str(restaurant_id) in r.restaurant_ids), None)
    if not is_admin(user) and (rider is None or rider.partner_user_id != user.id):
        _refuse(user, order, riders)
    if rider is None:
        raise TrackingError("No delivery partner is assigned to that pickup", 409)
    if order.status not in ("confirmed", "preparing"):
        raise TrackingError(f"Nothing can be picked up while the order is '{order.status}'", 409)
    _collect(session, order, row, riders, rider, [str(restaurant_id)])
    session.commit()


def update_status(session: Session, user: User, order_id: uuid.UUID, status: str) -> None:
    order, row, riders = _load(session, order_id, lock=True)
    admin = is_admin(user)
    rider = next((r for r in riders if r.partner_user_id == user.id), None)
    if not admin and rider is None:
        _refuse(user, order, riders)
    if not admin and status not in PARTNER_MAY_SET:
        raise TrackingError("A delivery partner can only mark pickup and delivery", 403)
    refused = TrackingError(f"Order cannot move from '{order.status}' to '{status}'", 409)
    if order.status in FINISHED:
        raise refused

    if not admin and status == "out_for_delivery":
        if order.status not in ("placed", "confirmed", "preparing"):
            raise refused
        _collect(session, order, row, riders, rider, rider.restaurant_ids)
    elif not admin:  # this rider has handed over their part
        if order.status != "out_for_delivery" and set(rider.restaurant_ids) - set(rider.picked_up):
            raise refused
        rider.delivered_at = rider.delivered_at or _now()
        everyone = all(r.delivered_at for r in riders)
        if everyone and set(_pickups(session, order)) <= {i for r in riders for i in r.restaurant_ids}:
            order.status = "delivered"
            _record(session, order, row, "delivered")
    else:
        if PROGRESS.index(status) <= PROGRESS.index(order.status):
            raise refused
        order.status = status
        _record(session, order, row, "picked_up" if status == "out_for_delivery" else status)
    session.commit()
