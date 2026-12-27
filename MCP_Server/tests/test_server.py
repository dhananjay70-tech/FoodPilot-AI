"""Tool registration tests: exactly 8 tools, exact names, schemas."""

import asyncio

import pytest
from mcp.server.transport_security import TransportSecurityMiddleware
from starlette.requests import Request

from foodpilot_mcp.server import transport_security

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


def _status(settings, host, origin=None):
    """Status the SDK's Host/Origin check answers with; None means accepted."""
    headers = [(b"host", host.encode()), (b"content-type", b"application/json")]
    if origin:
        headers.append((b"origin", origin.encode()))
    request = Request({"type": "http", "method": "POST", "headers": headers})
    response = asyncio.run(
        TransportSecurityMiddleware(settings).validate_request(request, is_post=True))
    return response.status_code if response else None


def test_only_localhost_is_accepted_by_default():
    settings = transport_security(hosts=(), origins=())
    assert _status(settings, "localhost:8100") is None
    assert _status(settings, "127.0.0.1:8100") is None
    assert _status(settings, "mcp.example.com") == 421


def test_listed_public_host_and_origin_are_accepted():
    settings = transport_security(
        hosts=("mcp.example.com",), origins=("https://app.example.com",))
    assert _status(settings, "mcp.example.com") is None
    assert _status(settings, "localhost:8100") is None
    assert _status(settings, "mcp.example.com", "https://app.example.com") is None
    assert _status(settings, "evil.example") == 421
    assert _status(settings, "mcp.example.com.evil.example") == 421
    assert _status(settings, "mcp.example.com", "https://evil.example") == 403


def test_no_user_id_arguments(registered_tools):
    """No tool may accept a user identifier — identity comes from the JWT."""
    for name, tool in registered_tools.items():
        props = tool.inputSchema.get("properties", {})
        assert "user_id" not in props, name
        assert "user" not in props, name
