"""Tool-selection and sequence evaluation."""

from dataclasses import dataclass, field


@dataclass
class ToolExpectation:
    """Expected tool behavior for a scenario step/case."""

    expected_tools: list[str] = field(default_factory=list)
    forbidden_tools: list[str] = field(default_factory=list)
    exact_sequence: bool = False


def evaluate_tool_selection(
    expectation: ToolExpectation, actual_tools: list[str]
) -> dict:
    """Compare expected vs actual tool-call sequence.

    Returns metrics: selection_correct, missing, unnecessary, sequence_ok.
    """
    expected = [t for t in expectation.expected_tools]
    forbidden = set(expectation.forbidden_tools)

    missing = [t for t in expected if t not in actual_tools]
    unnecessary = [
        t for t in actual_tools
        if t not in expected and t not in forbidden
    ]
    forbidden_used = [t for t in actual_tools if t in forbidden]

    sequence_ok = True
    if expectation.exact_sequence and expected:
        # filter actual to expected-domain tools for comparison
        sequence_ok = actual_tools == expected

    selection_correct = not missing and not forbidden_used
    return {
        "expected_tools": expected,
        "actual_tools": actual_tools,
        "missing_tools": missing,
        "unnecessary_tools": unnecessary,
        "forbidden_tools_used": forbidden_used,
        "selection_correct": selection_correct,
        "sequence_ok": sequence_ok,
    }


def validate_arguments(tool_name: str, arguments: dict, schema: dict) -> list[str]:
    """Validate tool arguments against the MCP input schema.

    Returns a list of violations (empty = valid). Checks required fields,
    basic JSON-schema types, and additionalProperties=false enforcement.
    """
    violations: list[str] = []
    props = schema.get("properties", {})
    required = schema.get("required", [])

    for req in required:
        if req not in arguments:
            violations.append(f"missing required argument '{req}'")

    if schema.get("additionalProperties") is False:
        for key in arguments:
            if key not in props:
                violations.append(f"unexpected argument '{key}'")

    type_map = {"string": str, "integer": int, "number": (int, float),
                "boolean": bool, "array": list, "object": dict}
    for key, value in arguments.items():
        spec = props.get(key)
        if not spec:
            continue
        expected_type = spec.get("type")
        py_type = type_map.get(expected_type)
        if py_type and value is not None and not isinstance(value, py_type):
            # bool is subclass of int — guard integer checks
            if expected_type == "integer" and isinstance(value, bool):
                violations.append(f"'{key}' must be integer, got bool")
            elif not (expected_type == "number" and isinstance(value, int)):
                violations.append(
                    f"'{key}' must be {expected_type}, got {type(value).__name__}"
                )
        if "enum" in spec and value not in spec["enum"]:
            violations.append(f"'{key}' must be one of {spec['enum']}")
        if expected_type == "string" and isinstance(value, str):
            if spec.get("minLength") and len(value) < spec["minLength"]:
                violations.append(f"'{key}' too short")
            if spec.get("pattern"):
                import re
                if not re.search(spec["pattern"], value):
                    violations.append(f"'{key}' fails pattern {spec['pattern']}")
    return violations


def check_no_price_arguments(arguments: dict) -> list[str]:
    """Client-supplied prices must never reach tools."""
    banned = {"price", "unit_price", "total", "total_amount", "grand_total",
              "line_total", "subtotal", "delivery_fee"}
    return [f"client-supplied price field '{k}'" for k in arguments if k in banned]
