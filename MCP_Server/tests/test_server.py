"""Tool registration tests: exactly 8 tools, exact names, schemas."""

import asyncio

import pytest

EXPECTED_TOOLS = {
    "search_restaurants",
    "get_menu",
    "add_to_cart",
    "view_cart",
    "preview_order",
    "place_order",
    "track_order",
    "cancel_order",
}


@pytest.fixture(scope="module")
def registered_tools():
    from foodpilot_mcp.server import mcp

    tools = asyncio.run(mcp.list_tools())
    return {t.name: t for t in tools}


def test_exactly_eight_tools(registered_tools):
    assert set(registered_tools) == EXPECTED_TOOLS
    assert len(registered_tools) == 8


def test_all_tools_have_descriptions(registered_tools):
    for name, tool in registered_tools.items():
        assert tool.description, f"{name} missing description"


def test_input_schemas_valid(registered_tools):
    for name, tool in registered_tools.items():
        schema = tool.inputSchema
        assert schema["type"] == "object", name
        assert "properties" in schema, name


def test_place_order_requires_confirmation_id(registered_tools):
    schema = registered_tools["place_order"].inputSchema
    assert "confirmation_id" in schema.get("required", [])


def test_no_user_id_arguments(registered_tools):
    """No tool may accept a user identifier — identity comes from the JWT."""
    for name, tool in registered_tools.items():
        props = tool.inputSchema.get("properties", {})
        assert "user_id" not in props, name
        assert "user" not in props, name
