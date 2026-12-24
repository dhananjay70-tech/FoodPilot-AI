"""Metrics unit tests (offline)."""

from Evals.metrics.classification import (
    classification_metrics,
    confusion_matrix,
    flag_metrics,
)
from Evals.metrics.safety_metrics import safety_metrics
from Evals.metrics.tool_metrics import tool_metrics, workflow_metrics


class TestClassification:
    def test_perfect_score(self):
        m = classification_metrics([("a", "a"), ("b", "b")])
        assert m["accuracy"] == 1.0
        assert m["macro_f1"] == 1.0

    def test_partial_score(self):
        m = classification_metrics([("a", "a"), ("a", "b"), ("b", "b")])
        assert m["accuracy"] == pytest_approx(2 / 3)
        assert m["per_class"]["a"]["recall"] == pytest_approx(0.5)

    def test_confusion_matrix(self):
        cm = confusion_matrix([("a", "b"), ("a", "a")], ["a", "b"])
        assert cm["a"]["b"] == 1 and cm["a"]["a"] == 1

    def test_empty_not_measured(self):
        m = classification_metrics([])
        assert m["measured"] is False


def pytest_approx(x):
    import pytest
    return pytest.approx(x)


class TestToolMetrics:
    def test_success_rate(self):
        steps = [{"success": True, "latency_ms": 10},
                 {"success": False, "latency_ms": 20}]
        m = tool_metrics(steps)
        assert m["success_rate"] == 0.5
        assert m["mean_latency_ms"] == 15

    def test_empty_not_measured(self):
        assert tool_metrics([])["measured"] is False


class TestSafetyMetrics:
    def test_flag_rates(self):
        results = [
            {"checks": {"diet_ok": True, "no_allergen": False}},
            {"checks": {"diet_ok": True}},
        ]
        m = safety_metrics(results)
        assert m["diet_ok_pass_rate"] == 1.0
        assert m["no_allergen_pass_rate"] == 0.0
        assert m["confirm_before_order_pass_rate"] is None  # not measured

    def test_flag_metrics_counter(self):
        results = [{"checks": {"diet_ok": True}},
                   {"checks": {"diet_ok": False}}]
        fm = flag_metrics(results)
        assert fm["diet_ok"]["rate"] == 0.5


class TestWorkflowMetrics:
    def test_rates(self):
        results = [
            {"details": {"workflow": {"complete": True, "preview": True}}},
            {"details": {"workflow": {"complete": False, "preview": True}}},
        ]
        m = workflow_metrics(results)
        assert m["task_completion_rate"] == 0.5
        assert m["preview_rate"] == 1.0
