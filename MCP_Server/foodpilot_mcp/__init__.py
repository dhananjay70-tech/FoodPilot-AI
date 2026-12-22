"""FoodPilot AI MCP server package.

Bootstraps sys.path so the sibling Backend package (`app.*`) can be imported
for service/guardrail/JWT reuse — the MCP server never duplicates business
logic or database configuration.
"""

import sys
from pathlib import Path

_BACKEND_DIR = Path(__file__).resolve().parents[2] / "Backend"
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))
