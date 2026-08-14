"""Per-IP rate limiting.

A fixed-window counter held in memory. That is the right size of solution here:
the app runs as a single uvicorn process for one user, so there is no shared
state to coordinate. It is deliberately *not* a distributed limiter — if this
ever runs behind more than one worker, each worker enforces its own budget and
the effective limit multiplies. The redis:// URL already in settings is the
upgrade path when that day comes.

Two buckets:

* a wide one on the whole API, to stop a runaway script or scraper;
* a narrow one on login, which is the only endpoint where a wrong guess is
  cheap for an attacker and expensive for the account holder.
"""

from __future__ import annotations

import threading
import time
from collections import deque


class RateLimiter:
    """Sliding-window request counter, keyed by an arbitrary string.

    Sliding rather than fixed-window because a fixed window lets an attacker
    fire two full budgets back-to-back across the boundary.
    """

    def __init__(self, limit: int, window_seconds: int) -> None:
        self.limit = max(1, int(limit))
        self.window = max(1, int(window_seconds))
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def _prune(self, hits: deque[float], now: float) -> None:
        cutoff = now - self.window
        while hits and hits[0] <= cutoff:
            hits.popleft()

    def check(self, key: str) -> tuple[bool, int]:
        """Record a hit against ``key``.

        Returns ``(allowed, retry_after_seconds)``. ``retry_after`` is 0 when
        allowed. A rejected request is *not* recorded, so a client that keeps
        hammering does not extend its own penalty indefinitely.
        """
        now = time.monotonic()
        with self._lock:
            hits = self._hits.setdefault(key, deque())
            self._prune(hits, now)
            if len(hits) >= self.limit:
                retry_after = max(1, int(self.window - (now - hits[0])) + 1)
                return False, retry_after
            hits.append(now)

            # Opportunistic cleanup so idle keys do not accumulate forever.
            if len(self._hits) > 1024:
                for k in [k for k, v in self._hits.items() if not v]:
                    self._hits.pop(k, None)
            return True, 0

    def reset(self, key: str | None = None) -> None:
        """Forget one key's history, or all of them. Used after a good login."""
        with self._lock:
            if key is None:
                self._hits.clear()
            else:
                self._hits.pop(key, None)
