"""FoodPilot AI MCP server — Streamable HTTP transport.

Registers the 8 assessment tools and serves them over MCP Streamable HTTP.
All tool logic lives in foodpilot_mcp.tools.* and delegates to the Backend's
service/guardrail modules — no business logic is duplicated here.

Run:
    cd MCP_Server
    python -m foodpilot_mcp.server

Environment: see .env.example (JWT_* and DATABASE_URL are inherited from the
Backend configuration — the MCP server does NOT define its own).
"""

import logging

import uvicorn
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from starlette.routing import Route
from starlette.responses import JSONResponse

from .auth import AuthMiddleware
from .config import config
from .tools import cart as cart_tools
from .tools import discovery as discovery_tools
from .tools import ordering as ordering_tools

logger = logging.getLogger("foodpilot_mcp")


def transport_security(
    hosts: tuple[str, ...] = config.allowed_hosts,
    origins: tuple[str, ...] = config.allowed_origins,
) -> TransportSecuritySettings:
    """DNS-rebinding protection stays on: localhost plus the listed names.

    A name matches the Host header exactly, so list it as clients send it
    (`mcp.example.com`, or `mcp.example.com:*` for any port).
    """
    local = ("127.0.0.1", "localhost", "[::1]")
    return TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=[f"{name}:*" for name in local] + list(hosts),
        allowed_origins=[f"http://{name}:*" for name in local] + list(origins),
    )


mcp = FastMCP("FoodPilot AI", transport_security=transport_security())

# --- Register the 8 tools (contract: search_restaurants, get_menu,
# add_to_cart, view_cart, preview_order, place_order, track_order,
# cancel_order) ---
mcp.tool()(discovery_tools.search_restaurants)
mcp.tool()(discovery_tools.get_menu)
mcp.tool()(cart_tools.add_to_cart)
mcp.tool()(cart_tools.view_cart)
mcp.tool()(ordering_tools.preview_order)
mcp.tool()(ordering_tools.place_order)
mcp.tool()(ordering_tools.track_order)
mcp.tool()(ordering_tools.cancel_order)


def _health(_request) -> JSONResponse:
    return JSONResponse({"status": "ok", "service": "foodpilot-mcp"})


def build_app():
    """Starlette app: MCP streamable-http endpoint + /health, behind auth."""
    app = mcp.streamable_http_app()
    app.router.routes.insert(0, Route("/health", _health))
    return AuthMiddleware(app)


def main() -> None:
    logging.basicConfig(
        level=getattr(logging, config.log_level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    logger.info(
        "Starting FoodPilot MCP server on %s:%s (transport=%s)",
        config.host,
        config.port,
        config.transport,
    )
    uvicorn.run(
        build_app(),
        host=config.host,
        port=config.port,
        log_level=config.log_level.lower(),
    )


if __name__ == "__main__":
    main()
