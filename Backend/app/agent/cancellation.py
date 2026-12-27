"""Cooperative interruption of an in-flight chat turn.

Setting the flag never aborts a running tool or model call. The orchestrator
checks it between steps and starts nothing new, so whatever already executed
is still recorded and reported. Per process, like the conversation store.
"""

import threading
import uuid

_MAX_ENTRIES = 500
_lock = threading.Lock()
_events: dict[tuple[uuid.UUID, str], threading.Event] = {}


def event_for(user_id: uuid.UUID, request_id: str) -> threading.Event:
    """Get or create; an interrupt may arrive before its chat request."""
    with _lock:
        key = (user_id, request_id)
        if key not in _events:
            while len(_events) >= _MAX_ENTRIES:
                _events.pop(next(iter(_events)))
            _events[key] = threading.Event()
        return _events[key]


def finish(user_id: uuid.UUID, request_id: str) -> None:
    with _lock:
        _events.pop((user_id, request_id), None)
