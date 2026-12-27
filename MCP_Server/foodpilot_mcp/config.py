"""MCP server configuration.

JWT settings are NOT duplicated here — the server reuses the Backend's
`app.core.config.settings` (same JWT_SECRET/JWT_ALGORITHM) so tokens issued
by the backend validate identically.

MCP-specific settings are loaded from MCP_Server/.env (placeholders only —
see .env.example). Secrets are never read from or written to this file.
"""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

_ENV_FILE = Path(__file__).resolve().parents[1] / ".env"  # MCP_Server/.env
load_dotenv(_ENV_FILE)  # no-op if the file does not exist


def _csv(name: str) -> tuple[str, ...]:
    return tuple(v.strip() for v in os.environ.get(name, "").split(",") if v.strip())


@dataclass(frozen=True)
class MCPConfig:
    host: str = os.environ.get("MCP_HOST", "127.0.0.1")
    port: int = int(os.environ.get("MCP_PORT", "8100"))
    transport: str = os.environ.get("MCP_TRANSPORT", "streamable-http")
    log_level: str = os.environ.get("MCP_LOG_LEVEL", "INFO")
    # public Host headers and browser Origins accepted besides localhost
    allowed_hosts: tuple[str, ...] = _csv("MCP_ALLOWED_HOSTS")
    allowed_origins: tuple[str, ...] = _csv("MCP_ALLOWED_ORIGINS")
    confirmation_ttl_seconds: int = int(
        os.environ.get("CONFIRMATION_TTL_SECONDS", "300")
    )


config = MCPConfig()
