"""Per-client sliding-window limiter. In-process on purpose: the API runs as one instance next to
its HydraDB, so a shared store would add a dependency without adding protection."""

import threading
import time
from collections import deque
from collections.abc import Callable

MAX_TRACKED_CLIENTS = 10_000


class SlidingWindowLimiter:
    def __init__(
        self,
        limit: int,
        window_s: float,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if limit < 1 or window_s <= 0:
            raise ValueError("limit must be >= 1 and window_s > 0")
        self._limit = limit
        self._window = window_s
        self._clock = clock
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def acquire(self, client: str) -> float | None:
        """Records a hit and returns None, or the seconds to wait if the client is over limit."""
        now = self._clock()
        with self._lock:
            hits = self._hits.get(client)
            if hits is None:
                if len(self._hits) >= MAX_TRACKED_CLIENTS:
                    self._evict_idle(now)
                hits = self._hits.setdefault(client, deque())
            while hits and now - hits[0] >= self._window:
                hits.popleft()
            if len(hits) >= self._limit:
                return self._window - (now - hits[0])
            hits.append(now)
            return None

    def _evict_idle(self, now: float) -> None:
        idle = [c for c, h in self._hits.items() if not h or now - h[-1] >= self._window]
        for client in idle:
            del self._hits[client]
        if len(self._hits) >= MAX_TRACKED_CLIENTS:
            # Under a flood of distinct clients, forget the oldest rather than grow without bound.
            oldest = min(self._hits, key=lambda c: self._hits[c][-1])
            del self._hits[oldest]
