"""In-process sliding-window rate limiter (login protection).

Scope: one API process. That matches the MVP deployment (a single uvicorn process behind nginx). If the API is
ever scaled to several processes, move the counters to a shared store and keep nginx's `limit_req` (Phase 14) as
the outer layer. Counters reset when the process restarts.
"""

import time
from collections import defaultdict, deque
from threading import Lock


class SlidingWindowLimiter:
    def __init__(self, limit: int, window_seconds: float) -> None:
        self.limit = limit
        self.window = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def _prune(self, key: str, now: float) -> deque[float]:
        hits = self._hits[key]
        while hits and hits[0] <= now - self.window:
            hits.popleft()
        return hits

    def retry_after(self, key: str) -> int | None:
        """Seconds until the key may try again, or None if it is under the limit."""
        now = time.monotonic()
        with self._lock:
            hits = self._prune(key, now)
            if len(hits) < self.limit:
                if not hits:
                    self._hits.pop(key, None)
                return None
            return max(1, int(hits[0] + self.window - now) + 1)

    def hit(self, key: str) -> None:
        with self._lock:
            self._prune(key, time.monotonic()).append(time.monotonic())

    def reset(self, key: str | None = None) -> None:
        with self._lock:
            if key is None:
                self._hits.clear()
            else:
                self._hits.pop(key, None)


class LoginLimiter:
    """Two independent limits: attempts per client IP and failed attempts per email address.

    The per-email limit counts failures for unknown emails too, so lock-out behaviour does not reveal
    which addresses have accounts.
    """

    def __init__(self, *, per_ip_per_minute: int, failures_per_email: int, failure_window_minutes: int) -> None:
        self.ip = SlidingWindowLimiter(per_ip_per_minute, 60)
        self.email = SlidingWindowLimiter(failures_per_email, failure_window_minutes * 60)

    def check(self, ip: str, email: str) -> int | None:
        waits = [w for w in (self.ip.retry_after(ip), self.email.retry_after(email.lower())) if w]
        return max(waits) if waits else None

    def record_attempt(self, ip: str) -> None:
        self.ip.hit(ip)

    def record_failure(self, email: str) -> None:
        self.email.hit(email.lower())

    def record_success(self, email: str) -> None:
        self.email.reset(email.lower())
