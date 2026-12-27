"""Coupons: server-side discounts, limits, expiry and confirmation safety.

Real routes, services and MCP tools against a private in-memory SQLite
database, so no coupon is ever created in the configured one.
"""

from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from auth_helpers import register_body
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.agent import tool_registry
from app.core.database import Base, get_db
from app.main import app
from app.models.offer import Coupon, CouponRedemption
from app.models.order import Order
from app.models.restaurant import Dish, Restaurant
from app.models.user import FOOTPILOT_SCHEMA, User
from app.seed import coupons as coupon_cli
from tests.test_order_confirmation import _jsonb_on_sqlite  # noqa: F401  (JSONB on SQLite)

PASSWORD = "TestPassw0rd!"


@pytest.fixture
def db(monkeypatch):
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False},
        execution_options={"schema_translate_map": {FOOTPILOT_SCHEMA: None}},
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False)

    def session():
        with factory() as s:
            yield s

    app.dependency_overrides[get_db] = session
    tool_registry.tool_schemas()  # imports the MCP tool modules
    from foodpilot_mcp.tools import ordering
    monkeypatch.setattr(ordering, "SessionLocal", factory)
    with factory() as s:
        restaurant = Restaurant(source_id="R001", name="Test Kitchen", city="Delhi", cuisine="x")
        for ref, price in (("D0001", 500), ("D0002", 2100)):
            s.add(Dish(source_id=ref, restaurant=restaurant, name=ref, veg_type="veg",
                       spice_level=0, allergens=[], price=Decimal(price), prep_minutes=10))
        s.commit()
    yield factory
    app.dependency_overrides.pop(get_db, None)
    engine.dispose()


@pytest.fixture
def api(db):
    return TestClient(app)


def _login(api, email="a@example.com") -> dict:
    api.post("/api/v1/auth/register", json=register_body("T", email, PASSWORD))
    token = api.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD}).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _coupon(db, code="SAVE10", **values) -> None:
    fields = {"description": "test", "discount_type": "percent", "value": Decimal("10"),
              "min_order_amount": Decimal("0"), **values}
    with db() as s:
        s.add(Coupon(code=code, **fields))
        s.commit()


def _add(api, headers, ref="D0001", quantity=1) -> None:
    r = api.post("/api/v1/cart/items", json={"dish_id": ref, "quantity": quantity}, headers=headers)
    assert r.status_code == 201, r.text


def _apply(api, headers, code="SAVE10"):
    return api.post("/api/v1/cart/coupon", json={"code": code}, headers=headers)


def _order(api, headers, **body):
    return api.post("/api/v1/orders", json={"payment_method": "cod", **body}, headers=headers)


@pytest.mark.parametrize("method,path", [
    ("get", "/api/v1/offers"), ("post", "/api/v1/cart/coupon"), ("delete", "/api/v1/cart/coupon"),
])
def test_requires_authentication(api, method, path):
    assert getattr(api, method)(path).status_code == 401


def test_no_offers_until_configured(api):
    assert api.get("/api/v1/offers", headers=_login(api)).json() == {"offers": [], "history": []}


@pytest.mark.parametrize("values,status,words", [
    ({"expires_at": datetime.now(timezone.utc) - timedelta(days=1)}, 409, "expired"),
    ({"starts_at": datetime.now(timezone.utc) + timedelta(days=1)}, 409, "not active yet"),
    ({"is_active": False}, 409, "no longer active"),
    ({"min_order_amount": Decimal("600")}, 409, "more to use this coupon"),
])
def test_coupons_that_do_not_qualify_are_refused(api, db, values, status, words):
    headers = _login(api)
    _add(api, headers)
    _coupon(db, **values)
    r = _apply(api, headers)
    assert r.status_code == status and words in r.json()["detail"]
    assert Decimal(api.get("/api/v1/cart", headers=headers).json()["discount_amount"]) == 0


def test_unknown_code_and_duplicate_apply(api, db):
    headers = _login(api)
    _add(api, headers)
    assert _apply(api, headers, "NOPE").status_code == 404
    _coupon(db)
    assert _apply(api, headers, " save10 ").status_code == 200  # case and spaces ignored
    again = _apply(api, headers)
    assert again.status_code == 409 and "already applied" in again.json()["detail"]


def test_discount_is_capped_and_recorded_once(api, db):
    headers = _login(api)
    _add(api, headers, quantity=2)  # 1000 + 40 delivery
    _coupon(db, value=Decimal("20"), max_discount=Decimal("150"))
    cart = _apply(api, headers).json()
    assert (Decimal(cart["discount_amount"]), Decimal(cart["grand_total"])) == (150, 890)

    order = _order(api, headers, expected_total=cart["grand_total"]).json()
    assert Decimal(order["total_amount"]) == 890 and order["coupon_code"] == "SAVE10"
    assert Decimal(order["delivery_fee"]) == 40 and Decimal(order["discount_amount"]) == 150
    offers = api.get("/api/v1/offers", headers=headers).json()
    assert offers["offers"] == [] and offers["history"][0]["order_id"] == order["id"]
    assert Decimal(api.get("/api/v1/orders/stats", headers=headers).json()["total_saved"]) == 150

    # one use each: the same user is refused, another user is not
    _add(api, headers)
    used = _apply(api, headers)
    assert used.status_code == 409 and "already used" in used.json()["detail"]
    other = _login(api, "b@example.com")
    assert api.get("/api/v1/offers", headers=other).json()["history"] == []
    _add(api, other)
    assert _apply(api, other).status_code == 200


def test_cancelled_order_returns_the_coupon(api, db):
    headers = _login(api)
    _add(api, headers)
    _coupon(db)
    _apply(api, headers)
    order_id = _order(api, headers).json()["id"]
    with db() as s:
        s.scalar(select(Order)).status = "cancelled"
        s.commit()
    assert order_id
    _add(api, headers)
    assert _apply(api, headers).status_code == 200


def test_flat_coupon_never_discounts_more_than_the_items(api, db):
    headers = _login(api)
    _add(api, headers)
    _coupon(db, "FLAT", discount_type="flat", value=Decimal("900"))
    assert Decimal(_apply(api, headers, "FLAT").json()["grand_total"]) == 40  # delivery only


def test_applied_coupon_that_stops_qualifying_gives_nothing(api, db):
    headers = _login(api)
    _add(api, headers, quantity=2)
    _coupon(db, min_order_amount=Decimal("800"))
    item = _apply(api, headers).json()["items"][0]["id"]
    cart = api.put(f"/api/v1/cart/items/{item}", json={"quantity": 1}, headers=headers).json()
    assert Decimal(cart["discount_amount"]) == 0 and "minimum" in cart["coupon_error"]
    assert Decimal(cart["grand_total"]) == 540
    removed = api.delete("/api/v1/cart/coupon", headers=headers).json()
    assert removed["coupon"] is None and removed["coupon_error"] is None


def _expire(db) -> None:
    with db() as s:
        s.scalar(select(Coupon)).expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
        s.commit()


def test_checkout_refuses_a_total_that_changed(api, db):
    headers = _login(api)
    _add(api, headers)
    _coupon(db)
    shown = _apply(api, headers).json()["grand_total"]
    _expire(db)
    r = _order(api, headers, expected_total=shown)
    assert r.status_code == 409 and "total changed" in r.json()["detail"]
    with db() as s:
        assert s.scalar(select(Order)) is None and s.scalar(select(CouponRedemption)) is None
    assert api.get("/api/v1/cart", headers=headers).json()["item_count"] == 1


def _as_user(db, fn, *args):
    from foodpilot_mcp.context import set_current_user
    with db() as s:
        user = s.scalar(select(User))
        s.expunge(user)
    set_current_user(user)
    try:
        return fn(*args)
    finally:
        set_current_user(None)


def test_agent_approval_is_void_when_the_coupon_runs_out(api, db):
    from foodpilot_mcp.tools import ordering
    headers = _login(api)
    _add(api, headers)
    _coupon(db)
    _apply(api, headers)
    preview = _as_user(db, ordering.preview_order)["data"]
    assert (preview["discount_amount"], preview["grand_total"], preview["coupon_code"]) == (50, 490, "SAVE10")
    _expire(db)
    result = _as_user(db, ordering.place_order, preview["confirmation_id"])
    assert not result["success"] and result["error"]["code"] == "cart_changed"
    with db() as s:
        assert s.scalar(select(Order)) is None


def test_discounted_total_still_needs_two_approvals_above_2000(api, db):
    from foodpilot_mcp.tools import ordering
    headers = _login(api)
    _add(api, headers, "D0002")
    _coupon(db, "FLAT", discount_type="flat", value=Decimal("50"))
    _apply(api, headers, "FLAT")
    preview = _as_user(db, ordering.preview_order)["data"]
    assert preview["grand_total"] == 2090 and preview["requires_second_confirmation"]
    first = _as_user(db, ordering.place_order, preview["confirmation_id"])
    assert first["data"]["status"] == "EXTRA_CONFIRMATION_REQUIRED"
    second = _as_user(db, ordering.place_order, preview["confirmation_id"], True)
    assert second["success"] and second["data"]["total_amount"] in (2090, "2090.00")


def test_operator_command_adds_and_disables(db, monkeypatch, capsys):
    monkeypatch.setattr(coupon_cli, "SessionLocal", db)
    coupon_cli.main(["add", "welcome", "--flat", "50", "--min", "200", "--description", "x"])
    coupon_cli.main(["disable", "WELCOME"])
    coupon_cli.main(["list"])
    assert "WELCOME  ₹50" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        coupon_cli.main(["add", "bad", "--percent", "150", "--description", "x"])
