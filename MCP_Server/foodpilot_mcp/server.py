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
from starlette.routing import Route
from starlette.responses import JSONResponse

from .auth import AuthMiddleware
from .config import config
from .tools import cart as cart_tools
from .tools import discovery as discovery_tools
from .tools import ordering as ordering_tools

logger = logging.getLogger("foodpilot_mcp")

mcp = FastMCP("FoodPilot AI")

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
