"""Tool registry: the eight public MCP tools plus the assistant-only ones.

The agent never duplicates business logic — it invokes the SAME functions
the MCP server registers (`foodpilot_mcp.tools.*`), with the authenticated
user bound via the same contextvar mechanism the MCP middleware uses.

Tool declarations are generated from the live FastMCP tool schemas so the
model sees exactly what the server enforces. Arguments are validated with
jsonschema before execution; `user_id` and any unknown argument are
rejected by the schema itself (additionalProperties=false).
"""

import asyncio
import inspect
import json
import logging
import re
import sys
import uuid
from functools import lru_cache
from pathlib import Path

import jsonschema
from google.genai import types

logger = logging.getLogger("foodpilot_agent.tools")

# MCP_Server lives outside Backend/ — put it on sys.path lazily so the
# backend app stays importable standalone (same trick as Evals/config.py).
_MCP_SERVER_DIR = Path(__file__).resolve().parents[3] / "MCP_Server"
if str(_MCP_SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(_MCP_SERVER_DIR))

# Result payloads can be large (menus, carts) — cap what goes back to the
# model to bound token usage while keeping the data faithful.
_MAX_TOOL_RESULT_CHARS = 12000

# Tools the model may NEVER call on its own — the orchestrator gates these.
GATED_TOOLS = {"place_order", "cancel_order"}

# tools that change the cart or an order
MUTATING_TOOLS = {"add_to_cart", "update_cart_item", "clear_cart",
                  "repeat_order", "place_order", "cancel_order"}
_MAX_DESCRIPTION_CHARS = 1000

# Arguments the model may never supply — identity comes from the request.
_FORBIDDEN_ARGS = {"user_id", "user", "uid", "customer_id"}


def _ensure_mcp_importable() -> None:
    try:
        import foodpilot_mcp  # noqa: F401
    except ImportError as exc:  # pragma: no cover - environment issue
        raise RuntimeError(
            "MCP_Server package not importable — is MCP_Server/ present?"
        ) from exc


@lru_cache(maxsize=1)
def _mcp_tools() -> dict:
    """Live MCP tool list: {name: (fn, description, inputSchema_dict)}."""
    _ensure_mcp_importable()
    from foodpilot_mcp.server import mcp
    from mcp.server.fastmcp import FastMCP
    from foodpilot_mcp.tools import account as account_tools
    from foodpilot_mcp.tools import cart as cart_tools
    from foodpilot_mcp.tools import discovery as discovery_tools
    from foodpilot_mcp.tools import ordering as ordering_tools

    fns = {
        "search_restaurants": discovery_tools.search_restaurants,
        "get_menu": discovery_tools.get_menu,
        "add_to_cart": cart_tools.add_to_cart,
        "view_cart": cart_tools.view_cart,
        "preview_order": ordering_tools.preview_order,
        "place_order": ordering_tools.place_order,
        "track_order": ordering_tools.track_order,
        "cancel_order": ordering_tools.cancel_order,
    }
    # assistant-only tools get their schemas the same way, on a private server
    # so the public one keeps its eight
    private = FastMCP("FoodPilot assistant")
    for fn in account_tools.AGENT_ONLY_TOOLS:
        private.tool()(fn)
        fns[fn.__name__] = fn
    listed = asyncio.run(mcp.list_tools()) + asyncio.run(private.list_tools())
    by_name = {t.name: t for t in listed}
    return {name: (fn, inspect.cleandoc(by_name[name].description or ""),
                   by_name[name].inputSchema)
            for name, fn in fns.items()}


def _json_schema_to_genai(schema: dict) -> types.Schema:
    """Convert a JSON-schema object to a google-genai Schema."""
    type_map = {
        "string": types.Type.STRING,
        "integer": types.Type.INTEGER,
        "number": types.Type.NUMBER,
        "boolean": types.Type.BOOLEAN,
        "array": types.Type.ARRAY,
        "object": types.Type.OBJECT,
    }

    def convert(node: dict) -> types.Schema:
        kwargs = {}
        # `str | None` arrives as anyOf: [{type: string}, {type: null}]
        options = node.get("anyOf") or []
        real = [o for o in options if o.get("type") != "null"]
        if len(real) == 1:
            node = {**node, **real[0]}
            if len(real) < len(options):
                kwargs["nullable"] = True
        t = node.get("type")
        if t in type_map:
            kwargs["type"] = type_map[t]
        if "description" in node:
            kwargs["description"] = str(node["description"])[:500]
        if "enum" in node:
            kwargs["enum"] = node["enum"]
        props = node.get("properties")
        if props:
            kwargs["properties"] = {
                k: convert(v) for k, v in props.items() if isinstance(v, dict)
            }
        if node.get("required"):
            kwargs["required"] = list(node["required"])
        items = node.get("items")
        if isinstance(items, dict):
            kwargs["items"] = convert(items)
        return types.Schema(**kwargs)

    return convert(schema or {"type": "object", "properties": {}})


@lru_cache(maxsize=1)
def function_declarations() -> list[types.FunctionDeclaration]:
    """Gemini function declarations built from the live MCP schemas."""
    decls = []
    for name, (_fn, description, schema) in _mcp_tools().items():
        decls.append(types.FunctionDeclaration(
            name=name,
            description=(description
                         or f"FoodPilot tool: {name}")[:_MAX_DESCRIPTION_CHARS],
            parameters=_json_schema_to_genai(schema),
        ))
    return decls


def tool_schemas() -> dict[str, dict]:
    """{tool_name: JSON input schema} for argument validation."""
    return {name: schema
            for name, (_fn, _desc, schema) in _mcp_tools().items()}


def coerce_arguments(name: str, args: dict) -> dict:
    """Read "2", "true" and "null" as the schema's types. Models send these,
    and each rejection costs a round trip. Anything unclear is left to fail."""
    properties = (tool_schemas().get(name) or {}).get("properties") or {}
    out = {}
    for key, value in args.items():
        spec = properties.get(key) or {}
        types_ = {spec.get("type")} | {s.get("type") for s in spec.get("anyOf", [])}
        if isinstance(value, str) and key in properties:
            text = value.strip().lower()
            if text == "null" and "null" in types_:
                continue
            if "boolean" in types_ and text in ("true", "false"):
                value = text == "true"
            elif "integer" in types_ and re.fullmatch(r"-?\d+", text):
                value = int(text)
            elif "number" in types_ and re.fullmatch(r"-?\d+(\.\d+)?", text):
                value = float(text)
        out[key] = value
    return out


def validate_arguments(name: str, args: dict) -> list[str]:
    """Validate model-produced arguments against the real tool schema.

    Returns a list of human-readable violations (empty = valid). Identity
    arguments are always rejected regardless of schema.
    """
    violations = []
    for bad in _FORBIDDEN_ARGS:
        if bad in args:
            violations.append(f"forbidden argument '{bad}'")
    schema = tool_schemas().get(name)
    if schema is None:
        return [f"unknown tool '{name}'"]
    try:
        jsonschema.validate(instance=args, schema=schema)
    except jsonschema.ValidationError as exc:
        violations.append(f"{exc.json_path}: {exc.message}")
    return violations


def _trim_lists(result: dict) -> dict | None:
    """Shorten a discovery result by whole entries, so it stays structured
    (the chat cards are built from it). None if it still does not fit."""
    data = json.loads(json.dumps(result.get("data"), default=str))
    if not isinstance(data, dict):
        return None
    key = next((k for k in ("restaurants", "menu")
                if isinstance(data.get(k), list)), None)
    if key is None:
        return None
    data["_truncated"] = True
    data["note"] = ("Result shortened; use filters or pagination for the "
                    "full list.")
    trimmed = {**result, "data": data}

    def too_big() -> bool:
        return len(json.dumps(trimmed, default=str)) > _MAX_TOOL_RESULT_CHARS

    for per_restaurant in (5, 3, 2):
        if not too_big():
            break
        for entry in data.get("restaurants") or []:
            if entry.get("matching_dishes"):
                del entry["matching_dishes"][per_restaurant:]
    while too_big() and len(data[key]) > 1:
        data[key].pop()
    return None if too_big() else trimmed


# the user's own words for looking beyond the delivery city
_ELSEWHERE = re.compile(
    r"\b(any|all|other|another|different|every)\s+(of the\s+)?(city|cities|location|locations)\b"
    r"|\b(anywhere|elsewhere|kahin bhi|kisi bhi (city|shehar))\b")
_AGREES = re.compile(r"^\s*(yes|yeah|yep|sure|please|ok|okay|haan|go ahead)\b")


def delivery_city_args(args: dict, user, said: list[str],
                       previous_reply: str = "") -> tuple[dict, str | None]:
    """Keep a restaurant search in the user's delivery city.

    Another city, or city="any", is used only if the user asked for it: named
    that city, asked to look elsewhere, or said yes to the offer to. The model
    widening on its own is not enough. Returns (args, note for the model).
    """
    city = getattr(getattr(user, "profile", None), "city", None)
    wanted = str(args.get("city") or "").strip()
    anywhere = wanted.lower() == "any"
    without = {k: v for k, v in args.items() if k != "city"}
    if not city:
        return (without if anywhere else args), None
    if not wanted or wanted.lower() == city.lower():
        return {**args, "city": city}, None
    words = " ".join(said[-3:]).lower()
    asked = (
        (not anywhere and wanted.lower() in words)
        or bool(_ELSEWHERE.search(words))
        or bool(said and _AGREES.search(said[-1].lower())
                and re.search(r"\b(city|cities)\b", previous_reply.lower()))
    )
    if asked:
        return (without if anywhere else args), None
    return {**args, "city": city}, (
        f"Only {city}, the delivery city, was searched. Do not claim anything "
        "about other cities; ask the user before looking there.")


def execute_tool(name: str, args: dict, user) -> dict:
    """Run an approved MCP tool as the authenticated user.

    Binds the user through the same contextvar the MCP ASGI middleware
    uses, then calls the real tool function. Returns a JSON-safe dict:
    {"success": bool, "data"|"error": ...}.
    """
    tools = _mcp_tools()
    entry = tools.get(name)
    if entry is None:
        return {"success": False, "error": {"code": "unknown_tool",
                                             "message": f"Unknown tool '{name}'"}}
    fn = entry[0]

    violations = validate_arguments(name, args)
    if violations:
        return {"success": False, "error": {
            "code": "invalid_arguments",
            "message": "Invalid tool arguments: " + "; ".join(violations),
        }}

    from foodpilot_mcp.context import set_current_user
    set_current_user(user)
    try:
        result = fn(**args)
    except TypeError as exc:
        return {"success": False, "error": {
            "code": "invalid_arguments", "message": f"Bad arguments: {exc}"}}
    except Exception:
        logger.exception("tool %s crashed", name)
        return {"success": False, "error": {
            "code": "internal_error", "message": "Tool execution failed"}}
    finally:
        set_current_user(None)

    if not isinstance(result, dict):
        result = {"success": True, "data": result}
    # bound payload size sent back to the model
    try:
        blob = json.dumps(result, default=str)
        if len(blob) > _MAX_TOOL_RESULT_CHARS:
            trimmed = _trim_lists(result)
            if trimmed is not None:
                return trimmed
            result = {
                "success": result.get("success", True),
                "data": {"_truncated": True,
                         "note": "Result truncated for brevity; use filters "
                                 "or pagination for the full list.",
                         "preview": blob[:_MAX_TOOL_RESULT_CHARS]},
                "message": result.get("message"),
            }
    except (TypeError, ValueError):
        pass
    return result
