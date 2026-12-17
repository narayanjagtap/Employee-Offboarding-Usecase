"""In-process sliding-window rate limiter (single backend replica in the reference deployment)."""
import threading
import time
from collections import defaultdict, deque

from app.core.errors import DomainError

_lock = threading.Lock()
_hits: dict[str, deque] = defaultdict(deque)


def check(key: str, limit: int, window_s: float = 60.0) -> None:
    now = time.monotonic()
    with _lock:
        q = _hits[key]
        while q and q[0] <= now - window_s:
            q.popleft()
        if len(q) >= limit:
            retry = max(1, int(window_s - (now - q[0])) + 1)
            raise DomainError("SIM-RATE-LIMITED", "Too many requests.", 429, kind="throttled", headers={"Retry-After": str(retry)},
                              result_code="RETRYABLE_ERROR")
        q.append(now)


def reset() -> None:
    with _lock:
        _hits.clear()
