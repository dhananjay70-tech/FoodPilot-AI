"""Request-scoped user context for MCP tool handlers."""

from contextvars import ContextVar

from app.models.user import User

_current_user: ContextVar[User | None] = ContextVar("mcp_current_user", default=None)


def set_current_user(user: User | None) -> None:
    _current_user.set(user)


def get_current_user() -> User:
    """Return the authenticated user for the current request.

    Raises RuntimeError if called outside an authenticated request — tool
    handlers must never proceed without a verified user.
    """
    user = _current_user.get()
    if user is None:
        raise RuntimeError("No authenticated user in context")
    return user
