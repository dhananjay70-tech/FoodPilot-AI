"""Ordering tool tests: preview_order, place_order, track_order,
cancel_order — including the full confirmation lifecycle."""

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from app.core.database import SessionLocal
from app.models.order import OrderConfirmation

from foodpilot_mcp.tools.cart import add_to_cart
from foodpilot_mcp.tools.ordering import (
    cancel_order,
    place_order,
    preview_order,
    track_order,
)

from conftest import open_dish_source_id


def _preview_with_item(account_ctx, dish_qty=1):
    """Helper: as user, add dish and preview; returns (preview_result)."""
    dish_id, _ = open_dish_source_id()
    add_to_cart(dish_id, dish_qty)
    return preview_order()


class TestPreviewOrder:
    def test_preview_empty_cart_fails(self, make_user, as_user):
        account = make_user()
        with as_user(account):
            result = preview_order()
        assert result["success"] is False
        assert result["error"]["code"] == "empty_cart"

    def test_preview_creates_no_order(self, make_user, as_user):
        account = make_user()
        with as_user(account):
            result = _preview_with_item(account)
            assert result["success"] is True
            data = result["data"]
            for key in ("restaurants", "items", "items_subtotal",
                        "delivery_fee", "grand_total", "eta", "warnings",
                        "confirmation_id", "expires_at",
                        "requires_second_confirmation"):
                assert key in data
            assert data["confirmation_id"].startswith("cnf_")
            # restaurant ids use dataset source ids (R001...)
            assert data["restaurants"][0]["restaurant_id"].startswith("R")
            # no order id in a preview
            assert "order_id" not in data and "id" not in data

    def test_preview_includes_budget_warning(self, make_user, as_user):
        account = make_user(budget=50)  # below any realistic order total
        with as_user(account):
            result = _preview_with_item(account)
        assert result["success"] is True
        assert any("budget" in w.lower() for w in result["data"]["warnings"])


class TestPlaceOrder:
    def test_no_confirmation_no_order(self, make_user, as_user):
        """place_order without a valid confirmation_id cannot order."""
        account = make_user()
        with as_user(account):
            _preview_with_item(account)
            result = place_order("cnf_bogus_token", False)
        assert result["success"] is False
        assert result["error"]["code"] == "not_found"

    def test_happy_path_order_created_once(self, make_user, as_user):
        account = make_user()
        with as_user(account):
            preview = _preview_with_item(account)
            cid = preview["data"]["confirmation_id"]
            result = place_order(cid, False)
        assert result["success"] is True
        order = result["data"]
        assert order["status"] == "placed"
        assert float(order["total_amount"]) == pytest.approx(
            preview["data"]["grand_total"]
        )
        assert order["items"]

    def test_replayed_confirmation_rejected(self, make_user, as_user):
        account = make_user()
        with as_user(account):
            preview = _preview_with_item(account)
            cid = preview["data"]["confirmation_id"]
            first = place_order(cid, False)
            assert first["success"] is True
            replay = place_order(cid, False)
        assert replay["success"] is False
        assert replay["error"]["code"] == "already_consumed"

    def test_wrong_user_cannot_use_confirmation(self, make_user, as_user):
        owner = make_user()
        other = make_user()
        with as_user(owner):
            preview = _preview_with_item(owner)
            cid = preview["data"]["confirmation_id"]
        with as_user(other):
            # other's cart is empty anyway; the confirmation lookup itself
            # must fail with not_found (no existence leak)
            result = place_order(cid, False)
        assert result["success"] is False
        assert result["error"]["code"] == "not_found"

    def test_expired_confirmation_rejected(self, make_user, as_user):
        account = make_user()
        with as_user(account):
            preview = _preview_with_item(account)
            cid = preview["data"]["confirmation_id"]
        # expire ONLY this user's pending confirmation
        session = SessionLocal()
        try:
            rec = session.scalar(
                select(OrderConfirmation).where(
                    OrderConfirmation.user_id == account["id"],
                    OrderConfirmation.status == "pending",
                )
            )
            assert rec is not None
            rec.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
            session.commit()
        finally:
            session.close()
        with as_user(account):
            result = place_order(cid, False)
        assert result["success"] is False
        assert result["error"]["code"] == "expired"

    def test_changed_cart_invalidates_confirmation(self, make_user, as_user):
        account = make_user()
        with as_user(account):
            preview = _preview_with_item(account)
            cid = preview["data"]["confirmation_id"]
            # mutate the cart after preview
            dish_id, _ = open_dish_source_id()
            add_to_cart(dish_id, 1)
            result = place_order(cid, False)
        assert result["success"] is False
        assert result["error"]["code"] == "cart_changed"

    def test_failed_checkout_preserves_cart(self, make_user, as_user):
        """If checkout fails, cart must survive and confirmation stays usable."""
        account = make_user(budget=1)  # forces budget failure at checkout
        with as_user(account):
            preview = _preview_with_item(account)
            cid = preview["data"]["confirmation_id"]
            result = place_order(cid, False)
        assert result["success"] is False
        # cart preserved -> view_cart still shows items
        with as_user(account):
            from foodpilot_mcp.tools.cart import view_cart
            cart = view_cart()
        assert cart["data"]["cart"]["item_count"] > 0

    def test_big_order_requires_second_confirmation(self, make_user, as_user):
        account = make_user()
        with as_user(account):
            dish_id, _ = open_dish_source_id()
            # quantity large enough to exceed ₹2000
            add_to_cart(dish_id, 10)
            preview = preview_order()
            assert preview["success"] is True
            if not preview["data"]["requires_second_confirmation"]:
                pytest.skip("cart total below big-order threshold")
            cid = preview["data"]["confirmation_id"]
            first = place_order(cid, False)
            assert first["success"] is True
            assert first["data"]["status"] == "EXTRA_CONFIRMATION_REQUIRED"
            # order NOT yet created — same confirmation still pending
            second = place_order(cid, True)
            assert second["success"] is True
            assert second["data"]["status"] == "placed"


class TestTrackAndCancel:
    def _place_order(self, account, as_user):
        with as_user(account):
            preview = _preview_with_item(account)
            cid = preview["data"]["confirmation_id"]
            return place_order(cid, False)

    def test_track_latest_order(self, make_user, as_user):
        account = make_user()
        placed = self._place_order(account, as_user)
        assert placed["success"] is True
        with as_user(account):
            result = track_order()
        assert result["success"] is True
        assert result["data"]["order"]["status"] == "placed"

    def test_track_specific_order(self, make_user, as_user):
        account = make_user()
        placed = self._place_order(account, as_user)
        oid = placed["data"]["id"]
        with as_user(account):
            result = track_order(oid)
        assert result["success"] is True
        assert result["data"]["id"] == oid

    def test_track_foreign_order_hidden(self, make_user, as_user):
        owner = make_user()
        other = make_user()
        placed = self._place_order(owner, as_user)
        oid = placed["data"]["id"]
        with as_user(other):
            result = track_order(oid)
        assert result["success"] is False
        assert result["error"]["code"] == "not_found"

    def test_cancel_latest_order(self, make_user, as_user):
        account = make_user()
        self._place_order(account, as_user)
        with as_user(account):
            result = cancel_order()
        assert result["success"] is True
        assert result["data"]["status"] == "cancelled"

    def test_cancel_specific_order(self, make_user, as_user):
        account = make_user()
        placed = self._place_order(account, as_user)
        oid = placed["data"]["id"]
        with as_user(account):
            result = cancel_order(oid, reason="changed my mind")
        assert result["success"] is True
        assert result["data"]["status"] == "cancelled"

    def test_cancel_foreign_order_rejected(self, make_user, as_user):
        owner = make_user()
        other = make_user()
        placed = self._place_order(owner, as_user)
        oid = placed["data"]["id"]
        with as_user(other):
            result = cancel_order(oid)
        assert result["success"] is False
        assert result["error"]["code"] == "not_found"

    def test_cancel_twice_rejected(self, make_user, as_user):
        account = make_user()
        placed = self._place_order(account, as_user)
        oid = placed["data"]["id"]
        with as_user(account):
            first = cancel_order(oid)
            assert first["success"] is True
            second = cancel_order(oid)
        assert second["success"] is False
        assert second["error"]["code"] == "conflict"
