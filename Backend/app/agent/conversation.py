"""In-memory conversation store.

Conversations are scoped to the authenticated user and kept in process
memory with a TTL — consistent with the project's current scale (no new
tables/migrations). On restart, history is lost; clients receive a fresh
conversation_id on the next message. This is a documented limitation.
"""

import threading
import time
import uuid
from datetime import datetime, timezone

from ..core.config import settings
from .schemas import Conversation

_lock = threading.Lock()
_STORE: dict[str, Conversation] = {}


def _ttl_seconds() -> float:
    return float(getattr(settings, "agent_conversation_ttl_seconds", 3600))


def _max_contents() -> int:
    return int(getattr(settings, "agent_history_limit", 30))


def _purge_expired() -> None:
    now = time.time()
    ttl = _ttl_seconds()
    stale = [
        cid for cid, c in _STORE.items()
        if (now - c.updated_at.timestamp()) > ttl
    ]
    for cid in stale:
        _STORE.pop(cid, None)


def get_or_create(user_id: uuid.UUID, conversation_id: str | None) -> Conversation:
    """Return the user's conversation, creating one if needed.

    Raises KeyError if conversation_id belongs to another user or expired.
    """
    with _lock:
        _purge_expired()
        if conversation_id:
            conv = _STORE.get(conversation_id)
            if conv is None or conv.user_id != user_id:
                raise KeyError(conversation_id)
            return conv
        conv = Conversation(
            conversation_id=f"conv_{uuid.uuid4().hex}",
            user_id=user_id,
        )
        _STORE[conv.conversation_id] = conv
        return conv


def append_user_turn(conv: Conversation, text: str) -> None:
    conv.display_history.append({"role": "user", "text": text})
    _trim(conv)
    conv.touch()


def append_model_turn(conv: Conversation, text: str,
                      tool_summaries: list[dict] | None = None) -> None:
    conv.display_history.append({
        "role": "assistant",
        "text": text,
        "tool_calls": tool_summaries or [],
    })
    _trim(conv)
    conv.touch()


def _trim(conv: Conversation) -> None:
    limit = _max_contents()
    if len(conv.display_history) > limit:
        conv.display_history = conv.display_history[-limit:]
    # Gemini contents are trimmed more aggressively — keep recent turns only
    max_contents = _max_contents() * 2
    if len(conv.contents) > max_contents:
        conv.contents = conv.contents[-max_contents:]
        # start at something the user said: a cut between a tool call and its
        # result is rejected by the model API
        for index, content in enumerate(conv.contents):
            if content.role == "user" and any(
                    getattr(p, "text", None) for p in content.parts or []):
                del conv.contents[:index]
                break


def clear_for_tests() -> None:
    with _lock:
        _STORE.clear()
