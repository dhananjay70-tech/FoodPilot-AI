"""Regression runner: compare a run against a previous report.

Detects newly failing/passing cases and expectation-flag regressions.
Expected outputs are NEVER auto-updated — diffs are reported for humans.
"""

import json
from pathlib import Path


def load_previous_report(path: str | Path) -> dict | None:
    path = Path(path)
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def compare_reports(current: dict, previous: dict | None) -> dict:
    """Diff two run reports (dicts from RunReport.to_dict)."""
    if previous is None:
        return {"baseline": False, "reason": "no previous report"}

    prev_results = {r["case_id"]: r for r in previous.get("results", [])}
    curr_results = {r["case_id"]: r for r in current.get("results", [])}

    newly_failing = sorted(
        cid for cid, r in curr_results.items()
        if not r["passed"] and prev_results.get(cid, {}).get("passed")
    )
    newly_passing = sorted(
        cid for cid, r in curr_results.items()
        if r["passed"] and prev_results.get(cid, {}).get("passed") is False
    )
    removed = sorted(set(prev_results) - set(curr_results))
    added = sorted(set(curr_results) - set(prev_results))

    # flag-level regressions: a check that passed before now fails
    flag_regressions = []
    for cid, r in curr_results.items():
        prev = prev_results.get(cid)
        if not prev:
            continue
        for flag, ok in (r.get("checks") or {}).items():
            if ok is False and (prev.get("checks") or {}).get(flag) is True:
                flag_regressions.append({"case_id": cid, "flag": flag})

    return {
        "baseline": True,
        "previous_run_id": previous.get("run_id"),
        "current_run_id": current.get("run_id"),
        "newly_failing": newly_failing,
        "newly_passing": newly_passing,
        "removed_cases": removed,
        "added_cases": added,
        "flag_regressions": flag_regressions,
        "regression": bool(newly_failing or flag_regressions),
        "metric_deltas": _metric_deltas(previous.get("metrics", {}),
                                        current.get("metrics", {})),
    }


def _metric_deltas(prev: dict, curr: dict) -> dict:
    """Numeric deltas for flat metric keys present in both reports."""
    deltas = {}
    for key, val in curr.items():
        if isinstance(val, (int, float)) and key in prev \
                and isinstance(prev[key], (int, float)):
            deltas[key] = {"previous": prev[key], "current": val,
                           "delta": val - prev[key]}
    return deltas
