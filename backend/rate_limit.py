"""A simple rate limiter in memory. Each server process counts on its own (see README)."""
import threading
import time

from backend.errors import ApiError


class RateLimiter:
    def __init__(self, clock=time.monotonic):
        self._clock = clock
        self._windows = {}  # key -> [end of the window, number of requests]
        self._next_cleanup = 0.0
        self._lock = threading.Lock()

    def check(self, key, limit, seconds=60):
        """Count one request. Raise "rate_limited" when the limit is passed."""
        now = self._clock()
        with self._lock:
            if now >= self._next_cleanup:  # forget old keys, so memory does not grow forever
                self._windows = {k: w for k, w in self._windows.items() if w[0] > now}
                self._next_cleanup = now + 60
            window = self._windows.get(key)
            if window is None or window[0] <= now:
                window = self._windows[key] = [now + seconds, 0]
            window[1] += 1
            if window[1] <= limit:
                return
            wait = int(window[0] - now) + 1
        raise ApiError(429, "rate_limited", "Too many requests. Please wait.",
                       {"Retry-After": str(wait)})
