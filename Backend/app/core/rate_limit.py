"""A small sliding-window limiter, held in this process's memory.

With several worker processes each keeps its own count; the per-address limits
on emailed codes live in the database and hold regardless.
"""

import threading
import time
from collections import defaultdict, deque


class SlidingWindow:
    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def retry_after(self, key: str, limit: int, window: int) -> int:
        """Seconds until `key` may act again; 0 if it may now."""
        with self._lock:
            hits = self._hits.get(key)
            if not hits:
                return 0
            cutoff = time.monotonic() - window
            while hits and hits[0] <= cutoff:
                hits.popleft()
            if not hits:
                del self._hits[key]
                return 0
            return int(hits[0] - cutoff) + 1 if len(hits) >= limit else 0

    def hit(self, key: str) -> None:
        with self._lock:
            self._hits[key].append(time.monotonic())

    def clear(self, key: str | None = None) -> None:
        with self._lock:
            if key is None:
                self._hits.clear()
            else:
                self._hits.pop(key, None)


limiter = SlidingWindow()
