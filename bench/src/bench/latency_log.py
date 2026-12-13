"""Wall-clock latency of live LLM calls, keyed like the response cache.

Replaying from the cache takes no time, so the latency measured when a response was first
fetched is kept here and reported for replays instead of the near-zero cache-hit time.
"""

import sqlite3
import threading
from pathlib import Path


class LatencyLog:
    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(path, check_same_thread=False)
        self._db.execute("CREATE TABLE IF NOT EXISTS latency (key TEXT PRIMARY KEY, ms REAL)")
        self._db.commit()
        self._lock = threading.Lock()

    def record(self, key: str, ms: float) -> None:
        with self._lock:
            self._db.execute("INSERT OR REPLACE INTO latency VALUES (?, ?)", (key, ms))
            self._db.commit()

    def lookup(self, key: str) -> float | None:
        with self._lock:
            row: tuple[float] | None = self._db.execute(
                "SELECT ms FROM latency WHERE key = ?", (key,)
            ).fetchone()
        return None if row is None else row[0]
