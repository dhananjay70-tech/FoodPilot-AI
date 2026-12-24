"""Regression runner tests (offline)."""

import pytest

from Evals.runners.regression_runner import compare_reports


def _report(results):
    return {"run_id": "r1", "metrics": {"accuracy": 0.9}, "results": results}


def _res(cid, passed, checks=None):
    return {"case_id": cid, "passed": passed, "checks": checks or {}}


def test_no_baseline():
    diff = compare_reports(_report([]), None)
    assert diff["baseline"] is False


def test_newly_failing_detected():
    prev = _report([_res("c1", True), _res("c2", True)])
    curr = _report([_res("c1", True), _res("c2", False)])
    diff = compare_reports(curr, prev)
    assert diff["newly_failing"] == ["c2"]
    assert diff["regression"] is True


def test_newly_passing_detected():
    prev = _report([_res("c1", False)])
    curr = _report([_res("c1", True)])
    diff = compare_reports(curr, prev)
    assert diff["newly_passing"] == ["c1"]
    assert diff["regression"] is False


def test_flag_regression_detected():
    prev = _report([_res("c1", True, {"diet_ok": True})])
    curr = _report([_res("c1", True, {"diet_ok": False})])
    diff = compare_reports(curr, prev)
    assert diff["flag_regressions"] == [{"case_id": "c1", "flag": "diet_ok"}]
    assert diff["regression"] is True


def test_metric_deltas():
    prev = _report([])
    curr = _report([])
    curr["metrics"]["accuracy"] = 0.8
    diff = compare_reports(curr, prev)
    assert diff["metric_deltas"]["accuracy"]["delta"] == pytest.approx(-0.1)
