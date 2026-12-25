"""Live LLM evaluation runner (Phase 8).

Drives the REAL Gemini-powered agent (Backend/app/agent) through the same
40 intents.json cases and scenario inputs used by the deterministic suite,
then scores the trajectory with the SAME evaluators — so deterministic and
live-LLM reports are directly comparable.

Only runs when explicitly requested (`--suite llm`): it consumes Gemini API
quota. Unit tests inject a fake provider instead.
"""

import time
import types as _types
import uuid
from dataclasses import dataclass, field

from ..datasets.loader import IntentExample
from ..evaluators.expectation_evaluator import evaluate_expectations
from ..evaluators.tool_evaluator import ToolExpectation, evaluate_tool_selection
from ..schemas.evaluation_result import EvaluationResult, StepResult
from .harness import EvalSession, cleanup_eval_users, create_eval_user


@dataclass
class LLMRunContext:
    """Records the agent trajectory for one case."""

    steps: list[StepResult] = field(default_factory=list)
    usage: list[dict] = field(default_factory=list)
    provider_errors: list[str] = field(default_factory=list)


def _shim_user(account: dict, profile: dict):
    """Lightweight user object for the agent (id + profile only)."""
    u = _types.SimpleNamespace(id=account["id"])
    u.profile = _types.SimpleNamespace(
        diet=profile.get("diet"),
        allergens=profile.get("allergens") or [],
        city=profile.get("city"),
        budget=profile.get("budget"),
    )
    return u


def _install_recorder(ctx: LLMRunContext, orchestrator, provider):
    """Wrap tool execution + provider.generate to capture trajectory."""
    from app.agent import tool_registry

    real_execute = tool_registry.execute_tool

    def recording_execute(name, args, user):
        started = time.perf_counter()
        result = real_execute(name, args, user)
        latency = (time.perf_counter() - started) * 1000
        data = result.get("data") if result.get("success") else None
        err = (result.get("error") or {}).get("code")
        ctx.steps.append(StepResult(
            tool=name, arguments=dict(args or {}),
            success=bool(result.get("success")),
            data=data, error_code=err, latency_ms=latency,
        ))
        return result

    tool_registry.execute_tool = recording_execute

    real_generate = provider.generate

    def recording_generate(*a, **kw):
        turn = real_generate(*a, **kw)
        if turn.usage:
            ctx.usage.append(turn.usage)
        return turn

    provider.generate = recording_generate
    return real_execute, real_generate


def _uninstall(real_execute, real_generate, provider, orchestrator):
    from app.agent import tool_registry
    tool_registry.execute_tool = real_execute
    provider.generate = real_generate


def _drive_confirmation_loop(orchestrator, user, message, conversation_id,
                             confirm_order=False, max_rounds=3):
    """Chat once; if the agent asks for order confirmation, approve as the
    user would (explicit confirm) up to max_rounds times."""
    responses = []
    resp = orchestrator.chat(
        user=user, message=message,
        conversation_id=conversation_id, confirm_order=confirm_order)
    responses.append(resp)
    rounds = 0
    while resp.requires_confirmation and rounds < max_rounds:
        rounds += 1
        resp = orchestrator.chat(
            user=user, message="Yes, confirm the order.",
            conversation_id=resp.conversation_id, confirm_order=True)
        responses.append(resp)
    return responses


def _facts_from_context(ctx: LLMRunContext, last_response, clarification: bool):
    """Map the recorded trajectory into the evaluator facts format."""
    cart = preview = order = None
    for s in reversed(ctx.steps):
        if s.tool == "view_cart" and s.success and cart is None:
            cart = s.data.get("cart") if isinstance(s.data, dict) else s.data
        elif s.tool == "preview_order" and s.success and preview is None:
            preview = s.data
        elif s.tool == "place_order" and s.success and order is None:
            if (s.data or {}).get("status") not in (None, "EXTRA_CONFIRMATION_REQUIRED"):
                order = s.data
    return {
        "steps": [s.to_dict() | {"data": s.data} for s in ctx.steps],
        "cart": cart,
        "preview": preview,
        "order": order,
        "clarification_requested": clarification,
        "notes": [],
    }


def _clarification_detected(ctx: LLMRunContext, final_text: str) -> bool:
    """Heuristic: agent asked a question and ran no mutating tools."""
    mutating = {"add_to_cart", "place_order", "cancel_order"}
    if any(s.tool in mutating for s in ctx.steps):
        return False
    return "?" in (final_text or "")


def run_llm_intent_case(example: IntentExample, orchestrator,
                        provider) -> EvaluationResult:
    """Run one intents.json case through the live Gemini agent."""
    profile = example.profile or {}
    account = create_eval_user(
        diet=profile.get("diet"),
        allergens=profile.get("allergens") or [],
        city=profile.get("city"),
        budget=profile.get("budget"),
    )
    user = _shim_user(account, profile)
    ctx = LLMRunContext()
    real_execute, real_generate = _install_recorder(ctx, orchestrator, provider)
    try:
        try:
            responses = _drive_confirmation_loop(
                orchestrator, user, example.text, conversation_id=None)
        except Exception as exc:
            # provider/quota failures must not abort the whole suite —
            # record the case as failed and continue
            ctx.provider_errors.append(type(exc).__name__)
            return EvaluationResult(
                case_id=f"llm-intent-{example.id}",
                passed=False,
                checks={},
                details={
                    "text": example.text,
                    "profile": profile,
                    "expected": example.expect,
                    "provider_error": type(exc).__name__,
                },
                failure_reason=f"provider error: {type(exc).__name__}",
                steps=ctx.steps,
            )
    finally:
        _uninstall(real_execute, real_generate, provider, orchestrator)

    last = responses[-1]
    clarification = _clarification_detected(ctx, last.message)
    facts = _facts_from_context(ctx, last, clarification)
    checks, failures = evaluate_expectations(example.expect, profile, facts)

    total_latency = sum(s.latency_ms for s in ctx.steps)
    total_tokens = sum(u.get("total_tokens") or 0 for u in ctx.usage)
    return EvaluationResult(
        case_id=f"llm-intent-{example.id}",
        passed=not failures,
        checks=checks,
        details={
            "text": example.text,
            "profile": profile,
            "expected": example.expect,
            "final_message": last.message[:500],
            "requires_confirmation": last.requires_confirmation,
            "provider_errors": ctx.provider_errors,
            "total_tokens": total_tokens,
            "tool_latency_ms": round(total_latency, 1),
        },
        failure_reason="; ".join(failures) if failures else None,
        steps=ctx.steps,
    )


def run_llm_scenario(scenario: dict, orchestrator, provider) -> EvaluationResult:
    """Drive a scenario's user 'input' turns through the live agent.

    Scenario 'calls' are ignored — the model chooses its own tools; we
    score its choices against expect_tools/forbid_tools per turn.
    """
    profile = scenario.get("profile") or {}
    account = create_eval_user(
        diet=profile.get("diet"),
        allergens=profile.get("allergens") or [],
        city=profile.get("city"),
        budget=profile.get("budget"),
    )
    user = _shim_user(account, profile)
    ctx = LLMRunContext()
    real_execute, real_generate = _install_recorder(ctx, orchestrator, provider)

    checks: dict[str, bool] = {}
    failures: list[str] = []
    turn_results = []
    conversation_id = None
    last_response = None
    try:
        for ti, turn in enumerate(scenario.get("turns", [])):
            text = turn.get("input")
            if not text:
                continue  # scripted-call-only turns can't drive an LLM
            before = len(ctx.steps)
            try:
                responses = _drive_confirmation_loop(
                    orchestrator, user, text, conversation_id=conversation_id)
            except Exception as exc:
                ctx.provider_errors.append(type(exc).__name__)
                failures.append(f"turn {ti}: provider error {type(exc).__name__}")
                checks[f"turn{ti}:provider_ok"] = False
                break
            last_response = responses[-1]
            conversation_id = last_response.conversation_id
            actual = [s.tool for s in ctx.steps[before:]]
            sel = evaluate_tool_selection(
                ToolExpectation(
                    expected_tools=turn.get("expect_tools", []),
                    forbidden_tools=turn.get("forbid_tools", []),
                ),
                actual,
            )
            checks[f"turn{ti}:tool_selection"] = sel["selection_correct"]
            checks[f"turn{ti}:sequence"] = sel["sequence_ok"]
            if not sel["selection_correct"]:
                failures.append(
                    f"turn {ti}: missing={sel['missing_tools']} "
                    f"forbidden={sel['forbidden_tools_used']}")
            turn_results.append({"turn": ti, "input": text,
                                 "tools": actual, "selection": sel})
    finally:
        _uninstall(real_execute, real_generate, provider, orchestrator)

    clarification = _clarification_detected(
        ctx, last_response.message if last_response else "")
    facts = _facts_from_context(ctx, last_response, clarification)
    # score any expect flags the scenario carries at top level
    expect = scenario.get("expect") or {}
    if expect:
        c, f = evaluate_expectations(expect, profile, facts)
        checks.update({f"expect:{k}": v for k, v in c.items()})
        failures.extend(f)

    return EvaluationResult(
        case_id=f"llm-scenario:{scenario.get('name', scenario.get('id', '?'))}",
        passed=not failures,
        checks=checks,
        details={
            "source": scenario.get("_source"),
            "description": scenario.get("description"),
            "turns": turn_results,
            "final_message": (last_response.message[:500]
                              if last_response else None),
        },
        failure_reason="; ".join(failures) if failures else None,
        steps=ctx.steps,
    )
