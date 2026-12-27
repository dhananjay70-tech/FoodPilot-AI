"""Order confirmation and payment-method regression tests.

Real orchestrator, MCP tools and services against a private in-memory SQLite
database (never the configured one). The model is scripted: it only ever
previews, so any order placed here was placed by the approval path.
"""

from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.agent import conversation as conv_store
from app.agent import tool_registry
from app.agent.approval import classify
from app.agent.orchestrator import AgentOrchestrator
from app.agent.provider import FunctionCall, ModelTurn
from app.core.database import Base
from app.models.cart import Cart, CartItem
from app.models.order import Order, OrderConfirmation
from app.models.restaurant import Dish, Restaurant
from app.models.user import FOOTPILOT_SCHEMA, User, UserProfile


@compiles(JSONB, "sqlite")
def _jsonb_on_sqlite(element, compiler, **kw):
    return "JSON"


@pytest.fixture
def db(monkeypatch):
    engine = create_engine(
        "sqlite://", poolclass=StaticPool,
        connect_args={"check_same_thread": False},
        execution_options={"schema_translate_map": {FOOTPILOT_SCHEMA: None}},
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False)
    tool_registry.tool_schemas()  # imports the MCP tool modules
    from foodpilot_mcp.tools import ordering
    monkeypatch.setattr(ordering, "SessionLocal", factory)
    conv_store.clear_for_tests()
    yield factory
    conv_store.clear_for_tests()
    engine.dispose()


def _user(db, total: int, email="a@example.com") -> User:
    """A user whose cart totals `total` rupees including the ₹40 delivery."""
    with db() as s:
        restaurant = s.scalar(select(Restaurant)) or Restaurant(
            source_id="R001", name="Test Kitchen", city="Delhi", cuisine="x")
        dish = Dish(
            source_id=f"D{total}{email[0]}", restaurant=restaurant,
            name="Thali", veg_type="veg", spice_level=0, allergens=[],
            price=Decimal(total - 40), prep_minutes=10)
        user = User(email=email, password_hash="x")
        user.profile = UserProfile()
        user.cart = Cart(items=[CartItem(dish=dish, quantity=1)])
        s.add(user)
        s.commit()
        s.refresh(user)
        _ = user.profile
        s.expunge(user)
    return user


class Previewer:
    """Previews when asked to review; otherwise just talks."""

    model = "fake"

    def __init__(self):
        self.calls = 0

    def generate(self, contents, **kw):
        self.calls += 1
        last = contents[-1].parts[0]
        if last.text == "review my order":
            return ModelTurn(function_calls=[
                FunctionCall(name="preview_order", args={})])
        return ModelTurn(text="Please confirm.")


def _previewed(db, total):
    user = _user(db, total)
    agent = AgentOrchestrator(provider=Previewer())
    first = agent.chat(user, "review my order")
    assert first.requires_confirmation and first.confirmation_step == 1
    return user, agent, first


def _orders(db) -> list[Order]:
    with db() as s:
        return list(s.scalars(select(Order)))


def _say(agent, user, first, message, **kw):
    return agent.chat(user, message, first.conversation_id, **kw)


@pytest.mark.parametrize("phrase", [
    "Yes, place the order", "Confirm order",
    "हाँ, ऑर्डर कर दो", "ऑर्डर कर दीजिए", "हाँ order कर दो भाई।",
    "Haan order kar do bhai", "Order place kar do",
])
@pytest.mark.parametrize("mode", ["text", "voice"])
def test_one_explicit_approval_places_exactly_once(db, phrase, mode):
    user, agent, first = _previewed(db, 633)
    model_calls = agent.provider.calls
    reply = _say(agent, user, first, phrase, input_mode=mode)
    assert reply.order_status == "placed"
    assert not reply.requires_confirmation
    assert [t.name for t in reply.tool_calls] == ["place_order"]
    assert agent.provider.calls == model_calls  # the model had no say
    assert [o.total_amount for o in _orders(db)] == [Decimal("633")]


@pytest.mark.parametrize("phrase", [
    "okay", "ok", "hmm", "हम्म", "ठीक है", "sure", "haan", "हाँ",
    "order mat karo", "ऑर्डर मत करो", "don't place the order",
    "order kar do?", "should I place the order?", "order cancel kar do",
    "haan order kar do but add a coke",
])
def test_ambiguous_or_negative_messages_never_order(db, phrase):
    user, agent, first = _previewed(db, 633)
    reply = _say(agent, user, first, phrase)
    assert reply.order_status is None and not _orders(db)


def test_bare_yes_only_answers_the_question_just_asked(db):
    user, agent, first = _previewed(db, 633)
    _say(agent, user, first, "what else is on the menu")
    # that reply asked something else (awaiting_reply is False now)
    conv = conv_store.get_or_create(user.id, first.conversation_id)
    assert not conv.pending_confirmation.awaiting_reply
    assert _say(agent, user, first, "yes").order_status is None
    assert not _orders(db)
    assert classify("yes", "voice") is None


def test_confirm_button_then_duplicate_click(db):
    user, agent, first = _previewed(db, 633)
    click = dict(confirm_order=True, confirmation_id=first.confirmation_id,
                 confirmation_step=1)
    reply = _say(agent, user, first, "Yes, place the order.", **click)
    again = _say(agent, user, first, "Yes, place the order.", **click)
    assert reply.order_status == "placed"
    assert again.order_status is None and not again.tool_calls
    assert len(_orders(db)) == 1


def test_button_with_a_wrong_confirmation_id_places_nothing(db):
    user, agent, first = _previewed(db, 633)
    reply = _say(agent, user, first, "Yes, place the order.",
                 confirm_order=True, confirmation_id="cnf_other")
    assert reply.order_status is None and not _orders(db)
    assert reply.confirmation_id == first.confirmation_id


def test_concurrent_approval_is_refused_while_one_is_running(db):
    user, agent, first = _previewed(db, 633)
    conv = conv_store.get_or_create(user.id, first.conversation_id)
    with conv.lock:
        reply = _say(agent, user, first, "confirm order")
    assert not reply.tool_calls and not _orders(db)


def test_2000_needs_one_approval(db):
    user, agent, first = _previewed(db, 2000)
    assert _say(agent, user, first, "confirm order").order_status == "placed"
    assert len(_orders(db)) == 1


@pytest.mark.parametrize("total", [2001, 2633])
def test_above_2000_needs_two_separate_approvals(db, total):
    user, agent, first = _previewed(db, total)
    click = dict(confirm_order=True, confirmation_id=first.confirmation_id,
                 confirmation_step=1)
    one = _say(agent, user, first, "Yes, place the order.", **click)
    assert one.order_status is None and one.requires_confirmation
    assert one.confirmation_step == 2 and not _orders(db)
    # replaying the first approval is not the second one
    replay = _say(agent, user, first, "Yes, place the order.", **click)
    assert replay.order_status is None and not _orders(db)
    two = _say(agent, user, first, "हाँ, ऑर्डर कर दो", confirmation_step=2,
               confirmation_id=first.confirmation_id)
    assert two.order_status == "placed" and len(_orders(db)) == 1


def test_typed_approval_sent_before_seeing_the_preview_is_ignored(db):
    user, agent, first = _previewed(db, 633)
    reply = _say(agent, user, first, "order kar do", confirmation_step=0)
    assert reply.order_status is None and not _orders(db)


def test_approval_in_the_first_message_cannot_order_an_unseen_total(db):
    user = _user(db, 633)

    class Eager(Previewer):
        def generate(self, contents, **kw):
            self.calls += 1
            steps = [("preview_order", {}),
                     ("place_order", {"confirmation_id": "cnf_x"})]
            if self.calls <= len(steps):
                name, args = steps[self.calls - 1]
                return ModelTurn(function_calls=[FunctionCall(name, args)])
            return ModelTurn(text="Please confirm.")

    reply = AgentOrchestrator(Eager()).chat(user, "confirm order",
                                            confirm_order=True)
    assert reply.requires_confirmation and not _orders(db)


def test_expired_confirmation(db):
    user, agent, first = _previewed(db, 633)
    with db() as s:
        s.scalar(select(OrderConfirmation)).expires_at = (
            datetime.now(timezone.utc) - timedelta(seconds=1))
        s.commit()
    reply = _say(agent, user, first, "confirm order")
    assert reply.tool_calls[0].error_code == "expired"
    assert not reply.requires_confirmation and not _orders(db)


def test_cart_modified_after_preview(db):
    user, agent, first = _previewed(db, 633)
    with db() as s:
        s.scalar(select(CartItem)).quantity = 2
        s.commit()
    reply = _say(agent, user, first, "confirm order")
    assert reply.tool_calls[0].error_code == "cart_changed"
    assert not reply.requires_confirmation and not _orders(db)


def test_another_user_cannot_use_the_confirmation(db):
    _owner, agent, first = _previewed(db, 633)
    intruder = _user(db, 500, email="b@example.com")
    with pytest.raises(KeyError):
        _say(agent, intruder, first, "confirm order", confirm_order=True)
    own = agent.chat(intruder, "Yes, place the order.", confirm_order=True,
                     confirmation_id=first.confirmation_id)
    assert own.order_status is None
    direct = tool_registry.execute_tool(
        "place_order", {"confirmation_id": first.confirmation_id}, intruder)
    assert direct["error"]["code"] == "not_found"
    with db() as s:
        assert s.scalar(select(func.count(Order.id))) == 0


class TestPaymentMethods:
    def test_only_cash_on_delivery_is_available(self):
        from app.main import app
        body = TestClient(app).get("/api/v1/payments/methods").json()
        assert body["online_payments_available"] is False
        assert [m["id"] for m in body["methods"] if m["available"]] == ["cod"]
        assert {m["id"] for m in body["methods"]} == {
            "upi", "card", "netbanking", "cod"}

    @pytest.mark.parametrize("method", ["upi", "card", "netbanking", "x"])
    def test_checkout_refuses_online_methods(self, method, monkeypatch):
        from app.api.deps import get_current_user
        from app.core.database import get_db
        from app.main import app
        from app.services import order_service

        def _never(*args):
            raise AssertionError("checkout must not run")

        monkeypatch.setattr(order_service, "place_order", _never)
        monkeypatch.setitem(app.dependency_overrides, get_current_user,
                            lambda: object())
        monkeypatch.setitem(app.dependency_overrides, get_db, lambda: None)
        resp = TestClient(app).post("/api/v1/orders",
                                    json={"payment_method": method})
        assert resp.status_code == 400
        assert "not currently available" in resp.json()["detail"]


def test_response_carries_the_exact_preview_and_order_amounts(db):
    user, agent, first = _previewed(db, 2633)
    preview = first.order_preview
    assert (preview.items_subtotal, preview.delivery_fee,
            preview.grand_total) == (2593, 40, 2633)
    assert preview.requires_second_confirmation and preview.items
    one = _say(agent, user, first, "confirm order")
    assert one.order_preview.grand_total == 2633 and one.order is None
    two = _say(agent, user, first, "confirm order")
    assert two.order_preview is None
    assert two.order.total_amount == 2633 and two.order.status == "placed"


class Liar(Previewer):
    """What the live model did: claims success after a refused place_order."""

    def generate(self, contents, **kw):
        last = contents[-1].parts[0]
        if last.text == "review my order":
            return super().generate(contents, **kw)
        self.calls += 1
        if last.text is not None:
            return ModelTurn(function_calls=[
                FunctionCall("place_order", {"confirmation_id": "cnf_x"})])
        return ModelTurn(text="Aapka order confirm ho gaya hai!")


@pytest.mark.parametrize("message", ["okay", "hmm", "ठीक है", "what did I pick"])
def test_an_unplaced_order_is_never_reported_as_placed(db, message):
    user = _user(db, 633)
    agent = AgentOrchestrator(Liar())
    first = agent.chat(user, "review my order")
    reply = _say(agent, user, first, message)
    assert "633" in reply.message and "ho gaya" not in reply.message
    assert reply.order_status is None and not _orders(db)


@pytest.mark.parametrize("again", ["हाँ order कर दो भाई।", "okay", "confirm order"])
def test_repeating_approval_after_an_order_does_nothing(db, again):
    user, agent, first = _previewed(db, 633)
    _say(agent, user, first, "confirm order")
    calls = agent.provider.calls
    for _ in range(2):
        reply = _say(agent, user, first, again)
        assert not reply.tool_calls and not reply.requires_confirmation
    assert agent.provider.calls == calls and len(_orders(db)) == 1


def test_track_order_accepts_the_short_number_only_for_its_owner(db):
    user, agent, first = _previewed(db, 633)
    placed = _say(agent, user, first, "confirm order")
    short = placed.order.id[:8]
    found = tool_registry.execute_tool("track_order", {"order_id": short}, user)
    assert found["data"]["id"] == placed.order.id
    other = _user(db, 500, email="b@example.com")
    assert not tool_registry.execute_tool(
        "track_order", {"order_id": short}, other)["success"]


class Adder(Previewer):
    """What the live model did: adds to the cart when asked for ideas."""

    def generate(self, contents, **kw):
        if contents[-1].parts[0].text is not None:
            return ModelTurn(function_calls=[
                FunctionCall("add_to_cart", {"dish_id": "D-none"})])
        return ModelTurn(text="ok")


@pytest.mark.parametrize("message,blocked", [
    ("मुझे कुछ मीठा सुझाओ, 200 रुपये के अंदर", True),
    ("Recommend a veg dish under 250", True),
    ("Mujhe kuch veg dikhao", True),
    ("add the recommended dish", False),
    ("ek vada pav de do", False),
    ("वड़ा पाव कार्ट में डाल दो", False),
])
def test_asking_for_suggestions_never_changes_the_cart(db, message, blocked):
    user = _user(db, 633)
    reply = AgentOrchestrator(Adder()).chat(user, message)
    assert (reply.tool_calls[0].error_code == "add_not_requested") is blocked


class Tracker(Previewer):
    """What the live model did: tracks the old order when asked to review."""

    def generate(self, contents, **kw):
        if contents[-1].parts[0].text is not None:
            return ModelTurn(function_calls=[FunctionCall("track_order", {})])
        return ModelTurn(text="ok")


@pytest.mark.parametrize("message,blocked", [
    ("Review my order", True),
    ("Please preview my order so I can confirm checkout.", True),
    ("Mera order review karo", True),
    ("Track my order", False),
    ("Mera order kahan hai?", False),
    ("Review my last order", False),
])
def test_reviewing_the_cart_does_not_show_an_old_order(db, message, blocked):
    user = _user(db, 633)
    reply = AgentOrchestrator(Tracker()).chat(user, message)
    assert (reply.tool_calls[0].error_code == "review_means_cart") is blocked
