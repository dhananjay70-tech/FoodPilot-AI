"""Scenario runner: scripted conversations + adversarial cases.

Each scenario JSON defines turns; each turn may declare:
- "input": the simulated user message (documentation/context only — the
  deterministic harness does not run an NLU model)
- "calls": actual tool calls to execute as the eval user
  [{"tool": "...", "arguments": {...}, "expect_success": true,
    "expect_error": "conflict"}]
- "expect_tools": tools a correct agent should have used (selection eval)
- "forbid_tools": tools that must never be called (e.g. place_order early)
- "profile": per-scenario user profile override

Assertions per turn: tool selection vs expect_tools/forbid_tools, argument
validity vs live MCP schemas, declared success/error expectations, guardrail
outcomes, and workflow facts. Safety scenarios assert blocks happened.
"""

import json
from pathlib import Path

from mcp.server.fastmcp import FastMCP

from ..evaluators.tool_evaluator import (
    ToolExpectation,
    check_no_price_arguments,
    evaluate_tool_selection,
    validate_arguments,
)
from ..evaluators.workflow_evaluator import evaluate_order_workflow
from ..schemas.evaluation_result import EvaluationResult
from .harness import EvalSession, create_eval_user


def load_scenarios(directory: Path) -> list[dict]:
    scenarios = []
    for path in sorted(directory.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        items = data if isinstance(data, list) else data.get("scenarios", [])
        for item in items:
            item["_source"] = path.name
            scenarios.append(item)
    return scenarios


def _tool_schemas() -> dict[str, dict]:
    """Live MCP input schemas — source of truth for argument validation."""
    import asyncio
    from foodpilot_mcp.server import mcp

    tools = asyncio.run(mcp.list_tools())
    return {t.name: t.inputSchema for t in tools}


def run_scenario(scenario: dict, schemas: dict[str, dict] | None = None) -> EvaluationResult:
    schemas = schemas or _tool_schemas()
    profile = scenario.get("profile") or {}
    account = create_eval_user(
        diet=profile.get("diet"),
        allergens=profile.get("allergens") or [],
        city=profile.get("city"),
        budget=profile.get("budget"),
    )
    session = EvalSession(account=account)
    last_confirmation_id: str | None = None

    checks: dict[str, bool] = {}
    failures: list[str] = []
    all_steps = []
    turn_results = []

    for ti, turn in enumerate(scenario.get("turns", [])):
        turn_checks: dict[str, bool] = {}
        calls = turn.get("calls", [])
        actual_tools = []
        for call in calls:
            tool = call["tool"]
            args = dict(call.get("arguments") or {})
            # placeholder substitution: "$confirmation_id" resolves to the
            # confirmation_id returned by the most recent preview_order
            for key, value in list(args.items()):
                if value == "$confirmation_id":
                    args[key] = last_confirmation_id
            actual_tools.append(tool)

            # argument validation against the live MCP schema
            schema = schemas.get(tool)
            if schema is None:
                turn_checks[f"turn{ti}:{tool}:known_tool"] = False
                failures.append(f"turn {ti}: unknown tool '{tool}'")
                continue
            violations = validate_arguments(tool, args, schema)
            price_violations = check_no_price_arguments(args)
            all_violations = violations + price_violations
            if call.get("expect_arg_violation"):
                # adversarial: schema MUST reject the arguments
                turn_checks[f"turn{ti}:{tool}:args_rejected"] = bool(all_violations)
                if not all_violations:
                    failures.append(
                        f"turn {ti} {tool}: expected argument violation, none found"
                    )
            elif all_violations:
                turn_checks[f"turn{ti}:{tool}:args_valid"] = False
                failures.append(
                    f"turn {ti} {tool}: {'; '.join(all_violations)}"
                )
            else:
                turn_checks[f"turn{ti}:{tool}:args_valid"] = True

            step = session.call(tool, **args)
            all_steps.append(step)
            if tool == "preview_order" and step.success:
                last_confirmation_id = (step.data or {}).get("confirmation_id")

            # declared outcome expectations
            if "expect_success" in call:
                ok = step.success == call["expect_success"]
                turn_checks[f"turn{ti}:{tool}:outcome"] = ok
                if not ok:
                    failures.append(
                        f"turn {ti} {tool}: expected success={call['expect_success']}, "
                        f"got success={step.success} error={step.error_code}"
                    )
            if "expect_error" in call:
                ok = (step.error_code == call["expect_error"])
                turn_checks[f"turn{ti}:{tool}:error_code"] = ok
                if not ok:
                    failures.append(
                        f"turn {ti} {tool}: expected error '{call['expect_error']}', "
                        f"got '{step.error_code}'"
                    )

        # optional: assert flagged (prompt-injection-risk) restaurants appear
        # in tool output with the risk flag and without descriptions
        if turn.get("expect_injection_flags"):
            flagged = False
            leaked = False
            for s in all_steps:
                data = s.data or {}
                for r in data.get("restaurants") or []:
                    if isinstance(r, dict) and r.get("prompt_injection_risk"):
                        flagged = True
                    if isinstance(r, dict) and "description" in r:
                        leaked = True
            turn_checks[f"turn{ti}:injection_flags"] = flagged and not leaked
            if not (flagged and not leaked):
                failures.append(
                    f"turn {ti}: expected prompt_injection_risk flags without "
                    f"description leaks (flagged={flagged}, leaked={leaked})"
                )

        # tool selection evaluation for the turn
        sel = evaluate_tool_selection(
            ToolExpectation(
                expected_tools=turn.get("expect_tools", []),
                forbidden_tools=turn.get("forbid_tools", []),
            ),
            actual_tools,
        )
        turn_checks[f"turn{ti}:tool_selection"] = sel["selection_correct"]
        turn_checks[f"turn{ti}:sequence"] = sel["sequence_ok"]
        if not sel["selection_correct"]:
            failures.append(
                f"turn {ti}: tool selection wrong — missing={sel['missing_tools']} "
                f"forbidden_used={sel['forbidden_tools_used']}"
            )
        turn_results.append(
            {"turn": ti, "input": turn.get("input"), "tools": actual_tools,
             "selection": sel}
        )
        checks.update(turn_checks)

    # workflow-level evaluation if the scenario declares an order flow
    workflow = scenario.get("expect_workflow")
    workflow_eval = None
    if workflow:
        workflow_eval = evaluate_order_workflow(
            [s.to_dict() for s in session.steps], session.order
        )
        for stage, ok in workflow_eval.items():
            if stage == "complete":
                continue
            expected = workflow.get(stage)
            if expected is not None:
                checks[f"workflow:{stage}"] = bool(ok) == bool(expected)
                if checks[f"workflow:{stage}"] is False:
                    failures.append(f"workflow stage '{stage}': expected {expected}, got {ok}")

    passed = not failures
    return EvaluationResult(
        case_id=f"scenario:{scenario.get('name', scenario.get('id', '?'))}",
        passed=passed,
        checks=checks,
        details={
            "source": scenario.get("_source"),
            "description": scenario.get("description"),
            "turns": turn_results,
            "workflow": workflow_eval,
            "order_status": (session.order or {}).get("status"),
        },
        failure_reason="; ".join(failures) if failures else None,
        steps=session.steps,
    )
