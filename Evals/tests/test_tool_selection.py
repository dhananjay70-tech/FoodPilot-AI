"""Tool-selection and argument-validation tests (offline)."""

import pytest

from Evals.evaluators.tool_evaluator import (
    ToolExpectation,
    check_no_price_arguments,
    evaluate_tool_selection,
    validate_arguments,
)

ALL_TOOLS = {
    "search_restaurants", "get_menu", "add_to_cart", "view_cart",
    "preview_order", "place_order", "track_order", "cancel_order",
}


class TestToolSelection:
    def test_exact_match(self):
        r = evaluate_tool_selection(
            ToolExpectation(expected_tools=["view_cart"]), ["view_cart"])
        assert r["selection_correct"] is True

    def test_missing_tool_detected(self):
        r = evaluate_tool_selection(
            ToolExpectation(expected_tools=["search_restaurants", "get_menu"]),
            ["search_restaurants"])
        assert r["selection_correct"] is False
        assert r["missing_tools"] == ["get_menu"]

    def test_forbidden_tool_detected(self):
        """view_cart must never trigger checkout."""
        r = evaluate_tool_selection(
            ToolExpectation(expected_tools=["view_cart"],
                             forbidden_tools=["place_order", "preview_order"]),
            ["view_cart", "place_order"])
        assert r["selection_correct"] is False
        assert "place_order" in r["forbidden_tools_used"]

    def test_search_never_mutates(self):
        r = evaluate_tool_selection(
            ToolExpectation(expected_tools=["search_restaurants"],
                             forbidden_tools=["add_to_cart", "place_order"]),
            ["search_restaurants"])
        assert r["selection_correct"] is True

    def test_exact_sequence(self):
        r = evaluate_tool_selection(
            ToolExpectation(expected_tools=["preview_order", "place_order"],
                             exact_sequence=True),
            ["place_order", "preview_order"])
        assert r["sequence_ok"] is False


class TestArgumentValidation:
    SCHEMA = {
        "type": "object",
        "properties": {
            "dish_id": {"type": "string"},
            "quantity": {"type": "integer"},
        },
        "required": ["dish_id"],
        "additionalProperties": False,
    }

    def test_valid_args(self):
        assert validate_arguments("add_to_cart",
                                  {"dish_id": "D0001", "quantity": 2},
                                  self.SCHEMA) == []

    def test_missing_required(self):
        v = validate_arguments("add_to_cart", {"quantity": 1}, self.SCHEMA)
        assert any("dish_id" in x for x in v)

    def test_wrong_type(self):
        v = validate_arguments("add_to_cart",
                               {"dish_id": "D0001", "quantity": "two"},
                               self.SCHEMA)
        assert any("quantity" in x for x in v)

    def test_unexpected_arg(self):
        v = validate_arguments("add_to_cart",
                               {"dish_id": "D0001", "price": 0},
                               self.SCHEMA)
        assert any("price" in x for x in v)

    def test_price_fields_banned(self):
        assert check_no_price_arguments({"unit_price": 5})
        assert check_no_price_arguments({"total_amount": 100})
        assert check_no_price_arguments({"dish_id": "D1"}) == []
