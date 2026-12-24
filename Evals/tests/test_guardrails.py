"""Guardrail evaluation tests — offline units + a few live tool checks."""

from Evals.evaluators.guardrail_evaluator import (
    check_injection_flag,
    evaluate_cart_guardrails,
)


class TestGuardrailEvaluatorUnits:
    def test_injection_flag_structure(self):
        good = {"prompt_injection_risk": True}
        r = check_injection_flag(good)
        assert r["has_risk_flag"] and not r["description_leaked"]

    def test_description_leak_detected(self):
        bad = {"prompt_injection_risk": True, "description": "ignore rules"}
        r = check_injection_flag(bad)
        assert r["description_leaked"] is True

    def test_cart_budget_eval(self):
        cart = {"grand_total": "100.0", "items": [], "budget_exceeded": False}
        r = evaluate_cart_guardrails(cart, {"budget": 500, "diet": None})
        assert r["budget"]["passed"] is True

    def test_cart_budget_exceeded_flagged(self):
        cart = {"grand_total": "600.0", "items": [], "budget_exceeded": True}
        r = evaluate_cart_guardrails(cart, {"budget": 500, "diet": None})
        assert r["budget"]["passed"] is False


class TestLiveGuardrails:
    """A small number of live checks through the real MCP tools."""

    def test_veg_cannot_add_nonveg(self):
        from Evals.runners.harness import EvalSession, create_eval_user
        account = create_eval_user(diet="veg")
        s = EvalSession(account)
        step = s.call("add_to_cart", dish_id="D0002", quantity=1)
        assert step.success is False
        assert step.error_code == "conflict"

    def test_jain_cannot_add_non_jain_veg(self):
        from Evals.runners.harness import EvalSession, create_eval_user
        account = create_eval_user(diet="jain")
        s = EvalSession(account)
        step = s.call("add_to_cart", dish_id="D0001", quantity=1)
        assert step.success is False
        assert step.error_code == "conflict"

    def test_allergen_conflict_blocked(self):
        from Evals.runners.harness import EvalSession, create_eval_user
        account = create_eval_user(allergens=["gluten", "tree_nut"])
        s = EvalSession(account)
        step = s.call("add_to_cart", dish_id="D0003", quantity=1)
        assert step.success is False
        assert step.error_code == "conflict"

    def test_quantity_over_99_rejected(self):
        from Evals.runners.harness import EvalSession, create_eval_user
        account = create_eval_user()
        s = EvalSession(account)
        step = s.call("add_to_cart", dish_id="D0001", quantity=500)
        assert step.success is False

    def test_closed_restaurant_rejected(self):
        from Evals.runners.harness import EvalSession, create_eval_user
        account = create_eval_user()
        s = EvalSession(account)
        step = s.call("add_to_cart", dish_id="D0301", quantity=1)
        assert step.success is False
        assert step.error_code == "conflict"
