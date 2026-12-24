"""Tool-usage and workflow metrics."""


def _field(step, name, default=None):
    if isinstance(step, dict):
        return step.get(name, default)
    return getattr(step, name, default)


def tool_metrics(step_dicts: list, expectations: list[dict] | None = None) -> dict:
    """Tool execution success rate + latency from recorded steps."""
    if not step_dicts:
        return {"measured": False, "reason": "no tool calls recorded"}
    total = len(step_dicts)
    ok = sum(1 for s in step_dicts if _field(s, "success"))
    latencies = [_field(s, "latency_ms", 0) or 0 for s in step_dicts]
    return {
        "measured": True,
        "tool_calls": total,
        "successful": ok,
        "success_rate": ok / total,
        "mean_latency_ms": sum(latencies) / total,
        "max_latency_ms": max(latencies),
    }


def workflow_metrics(results: list[dict]) -> dict:
    """Completion rates from scenario results."""
    if not results:
        return {"measured": False, "reason": "no results"}
    n = len(results)
    def rate(key):
        vals = [
            ((r.get("details") or {}).get("workflow") or {}).get(key)
            for r in results
            if isinstance((r.get("details") or {}).get("workflow"), dict)
        ]
        if not vals:
            return None
        return sum(1 for v in vals if v) / len(vals)
    return {
        "measured": True,
        "cases": n,
        "task_completion_rate": rate("complete"),
        "cart_operation_rate": rate("cart_add"),
        "preview_rate": rate("preview"),
        "order_completion_rate": rate("order_placed"),
    }
