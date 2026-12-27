"""Evaluation CLI.

Usage (from repo root or Evals/):

    python -m Evals.run_evals --suite intents
    python -m Evals.run_evals --suite scenarios
    python -m Evals.run_evals --suite all
    python -m Evals.run_evals --suite integrity
    python -m Evals.run_evals --update-manifest      # create integrity baseline
    python -m Evals.run_evals --suite intents --baseline reports/<prev>.json
    python -m Evals.run_evals --suite llm        # LIVE Gemini eval (uses quota)

Suites intents/scenarios/all are deterministic (no LLM calls). The `llm`
suite drives the real Gemini agent through the same cases and is only run
on explicit request.
"""

import argparse
import json
import sys
from pathlib import Path

from .config import (
    INTENTS_PATH,
    PARTITION_SEED,
    REPORTS_DIR,
    SCENARIOS_DIR,
)
from .datasets import integrity
from .datasets.loader import dataset_stats, load_intents, partition
from .metrics import classification as classif_metrics
from .metrics import safety_metrics as safety_mod
from .metrics import tool_metrics as tool_mod
from .reports.report_generator import write_all
from .runners import regression_runner
from .runners.harness import cleanup_eval_users
from .runners.intent_runner import run_intent_case
from .runners.scenario_runner import load_scenarios, run_scenario
from .schemas.evaluation_result import RunReport


def _progress(message: str) -> None:
    """Suites run for minutes against a remote DB; show they are alive."""
    print(message, file=sys.stderr, flush=True)


def _finalize(report: RunReport) -> RunReport:
    report.total = len(report.results)
    report.passed = sum(1 for r in report.results if r.passed)
    report.failed = report.total - report.passed
    report.skipped = 0
    return report


def run_intents(args) -> RunReport:
    dataset = load_intents(INTENTS_PATH)
    examples = partition(dataset, seed=args.seed)
    report = RunReport(
        run_id=RunReport.new_run_id("intents"),
        timestamp=__import__("datetime").datetime.now(
            __import__("datetime").timezone.utc).isoformat(),
        suite="intents",
        dataset_fingerprint=dataset.fingerprint,
        load_reports=[dataset.report.to_dict()],
        config={"seed": args.seed, "cases": len(examples),
                "dataset_stats": dataset_stats(dataset)},
    )
    try:
        for i, ex in enumerate(examples, 1):
            _progress(f"[intents] case {i}/{len(examples)}")
            report.results.append(run_intent_case(ex))
    finally:
        _progress("[intents] cleaning up eval users")
        cleanup_eval_users()
    report.metrics = {
        "expect_flag_rates": classif_metrics.flag_metrics(
            [r.to_dict() for r in report.results]
        ),
        "tool_usage": tool_mod.tool_metrics(
            [s for r in report.results for s in
             (sd for sd in r.steps)],
        ),
        "safety": safety_mod.safety_metrics(
            [r.to_dict() for r in report.results]
        ),
    }
    return _finalize(report)


def run_scenarios(args) -> RunReport:
    scenarios = load_scenarios(SCENARIOS_DIR)
    report = RunReport(
        run_id=RunReport.new_run_id("scenarios"),
        timestamp=__import__("datetime").datetime.now(
            __import__("datetime").timezone.utc).isoformat(),
        suite="scenarios",
        dataset_fingerprint=None,
        config={"scenarios": len(scenarios)},
    )
    try:
        for i, sc in enumerate(scenarios, 1):
            _progress(f"[scenarios] case {i}/{len(scenarios)}: "
                      f"{sc.get('name', sc.get('id', '?'))}")
            report.results.append(run_scenario(sc))
    finally:
        _progress("[scenarios] cleaning up eval users")
        cleanup_eval_users()
    report.metrics = {
        "tool_usage": tool_mod.tool_metrics(
            [s.to_dict() for r in report.results for s in r.steps]
        ),
        "workflow": tool_mod.workflow_metrics(
            [r.to_dict() for r in report.results]
        ),
        "safety": safety_mod.safety_metrics(
            [r.to_dict() for r in report.results]
        ),
    }
    return _finalize(report)


def run_llm(args) -> RunReport:
    """Live Gemini evaluation — explicit opt-in only (consumes API quota)."""
    from app.agent.orchestrator import AgentOrchestrator
    from app.agent.provider import GeminiProvider
    from .runners.llm_runner import run_llm_intent_case, run_llm_scenario

    provider = GeminiProvider()
    orchestrator = AgentOrchestrator(provider=provider)

    dataset = load_intents(INTENTS_PATH)
    examples = partition(dataset, seed=args.seed)
    scenarios = load_scenarios(SCENARIOS_DIR)

    report = RunReport(
        run_id=RunReport.new_run_id("llm"),
        timestamp=__import__("datetime").datetime.now(
            __import__("datetime").timezone.utc).isoformat(),
        suite="llm",
        dataset_fingerprint=dataset.fingerprint,
        config={
            "mode": "live_llm",
            "model": provider.model,
            "seed": args.seed,
            "intent_cases": len(examples),
            "scenarios": len(scenarios),
        },
    )
    import time
    try:
        for ex in examples:
            report.results.append(run_llm_intent_case(ex, orchestrator, provider))
            time.sleep(1.0)  # pace requests under free-tier RPM quotas
        for sc in scenarios:
            report.results.append(run_llm_scenario(sc, orchestrator, provider))
            time.sleep(1.0)
    finally:
        cleanup_eval_users()
    report.metrics = {
        "expect_flag_rates": classif_metrics.flag_metrics(
            [r.to_dict() for r in report.results]
        ),
        "tool_usage": tool_mod.tool_metrics(
            [s for r in report.results for s in r.steps]
        ),
        "safety": safety_mod.safety_metrics(
            [r.to_dict() for r in report.results]
        ),
        "workflow": tool_mod.workflow_metrics(
            [r.to_dict() for r in report.results]
        ),
    }
    return _finalize(report)


def run_integrity(args) -> int:
    result = integrity.verify_files()
    print(json.dumps(result, indent=2))
    if args.update_manifest:
        path = integrity.write_manifest()
        print(f"manifest written: {path}")
    return 0 if result.get("verified") or args.update_manifest else 1


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="FoodPilot AI evals")
    parser.add_argument("--suite", choices=["intents", "scenarios", "all", "integrity", "llm"],
                        default="all")
    parser.add_argument("--seed", type=int, default=PARTITION_SEED)
    parser.add_argument("--out", type=Path, default=REPORTS_DIR)
    parser.add_argument("--baseline", type=Path, default=None,
                        help="previous JSON report for regression diff")
    parser.add_argument("--update-manifest", action="store_true",
                        help="(re)write dataset integrity manifest")
    args = parser.parse_args(argv)

    if args.suite == "integrity" or args.update_manifest:
        return run_integrity(args)
    if args.suite == "llm":
        report = run_llm(args)
        paths = write_all(report, args.out, report.run_id)
        print(f"[llm] {report.passed}/{report.total} passed ({report.failed} failed)")
        for kind, p in paths.items():
            print(f"  {kind}: {p}")
        if args.baseline:
            prev = regression_runner.load_previous_report(args.baseline)
            diff = regression_runner.compare_reports(report.to_dict(), prev)
            diff_path = args.out / f"{report.run_id}.regression.json"
            diff_path.write_text(json.dumps(diff, indent=2, default=str))
            print(f"  regression: {'REGRESSION' if diff.get('regression') else 'clean'}"
                  f" -> {diff_path}")
            if diff.get("newly_failing"):
                print("  newly failing:", diff["newly_failing"])
        return 0 if report.failed == 0 else 1

    reports = []
    if args.suite in ("intents", "all"):
        reports.append(run_intents(args))
    if args.suite in ("scenarios", "all"):
        reports.append(run_scenarios(args))

    for report in reports:
        paths = write_all(report, args.out, report.run_id)
        print(f"[{report.suite}] {report.passed}/{report.total} passed "
              f"({report.failed} failed)")
        for kind, p in paths.items():
            print(f"  {kind}: {p}")
        if args.baseline:
            prev = regression_runner.load_previous_report(args.baseline)
            diff = regression_runner.compare_reports(report.to_dict(), prev)
            diff_path = args.out / f"{report.run_id}.regression.json"
            diff_path.write_text(json.dumps(diff, indent=2, default=str))
            print(f"  regression: {'REGRESSION' if diff.get('regression') else 'clean'}"
                  f" -> {diff_path}")
            if diff.get("newly_failing"):
                print("  newly failing:", diff["newly_failing"])

    return 0 if all(r.failed == 0 for r in reports) else 1


if __name__ == "__main__":
    sys.exit(main())
