"""Workflow evaluation tests — units + live confirmation lifecycle."""

from Evals.evaluators.workflow_evaluator import evaluate_order_workflow


def _step(tool, success=True, args=None, data=None):
    return {"tool": tool, "success": success,
            "arguments": args or {}, "data": data}


class TestWorkflowEvaluatorUnits:
    def test_complete_flow(self):
        steps = [
            _step("search_restaurants"), _step("get_menu"),
            _step("add_to_cart"), _step("view_cart"),
            _step("preview_order"),
            _step("place_order", args={"confirmation_id": "cnf_x"}),
        ]
        r = evaluate_order_workflow(steps, {"status": "placed"})
        assert r["complete"] is True
        assert r["confirmation_used"] is True

    def test_missing_preview_not_complete(self):
        steps = [_step("add_to_cart"),
                 _step("place_order", args={"confirmation_id": "cnf_x"})]
        r = evaluate_order_workflow(steps, {"status": "placed"})
        assert r["preview"] is False
        assert r["complete"] is False

    def test_place_without_confirmation_id(self):
        steps = [_step("preview_order"), _step("place_order", args={})]
        r = evaluate_order_workflow(steps, {"status": "placed"})
        assert r["confirmation_used"] is False


class TestLiveOrderLifecycle:
    def test_full_lifecycle_creates_and_cancels_order(self):
        """End-to-end through real tools: order placed once, then cancelled."""
        from Evals.runners.harness import EvalSession, create_eval_user
        account = create_eval_user(diet="veg", city="Bengaluru")
        s = EvalSession(account)

        assert s.call("add_to_cart", dish_id="D0001", quantity=1).success
        preview = s.call("preview_order")
        assert preview.success
        cid = preview.data["confirmation_id"]
        placed = s.call("place_order", confirmation_id=cid)
        assert placed.success
        assert placed.data["status"] == "placed"
        # replay rejected
        replay = s.call("place_order", confirmation_id=cid)
        assert replay.success is False
        assert replay.error_code == "already_consumed"
        # track + cancel
        assert s.call("track_order").success
        cancelled = s.call("cancel_order")
        assert cancelled.success
        assert cancelled.data["status"] == "cancelled"
