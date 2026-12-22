"""Consistent, safe error payloads for MCP tools.

Tool handlers return {"success": False, "error": {...}} for expected
business/validation failures and never expose internals (SQL, stack traces,
tokens, secrets).
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class ToolError(Exception):
    """Expected tool failure with a stable machine-readable code."""

    code: str
    message: str

    def payload(self) -> dict:
        return {
            "success": False,
            "error": {"code": self.code, "message": self.message},
        }


def ok(data: dict | None = None, message: str = "Operation completed") -> dict:
    return {"success": True, "message": message, "data": data or {}}


def fail(code: str, message: str) -> dict:
    return ToolError(code, message).payload()


def safe_error(exc: Exception, *, code: str = "internal_error") -> dict:
    """Map unexpected exceptions to a generic safe payload."""
    return fail(code, "An unexpected error occurred. Please try again.")
