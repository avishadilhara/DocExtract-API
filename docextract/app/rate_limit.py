from collections import OrderedDict
from math import ceil
from threading import Lock
from time import monotonic


class InMemoryRateLimiter:
    def __init__(self, max_entries: int = 10_000):
        self._windows: OrderedDict[str, tuple[int, float]] = OrderedDict()
        self._max_entries = max_entries
        self._lock = Lock()

    def check(self, key: str, limit: int, window_seconds: int) -> int | None:
        _, retry_after = self.check_with_remaining(key, limit, window_seconds)
        return retry_after

    def check_with_remaining(
        self,
        key: str,
        limit: int,
        window_seconds: int,
    ) -> tuple[int, int | None]:
        now = monotonic()
        with self._lock:
            window = self._windows.get(key)
            if window is None or window[1] <= now:
                count = 0
                expires_at = now + window_seconds
            else:
                count, expires_at = window
                self._windows.move_to_end(key)
                if count >= limit:
                    return 0, max(1, ceil(expires_at - now))

            self._windows[key] = (count + 1, expires_at)
            self._windows.move_to_end(key)
            if len(self._windows) > self._max_entries:
                self._windows.popitem(last=False)
            return max(0, limit - count - 1), None
