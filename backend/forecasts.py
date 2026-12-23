"""Keeps each district's forecast for a while, so many farmers cause only one weather request."""
import threading
import time
from datetime import datetime, timezone

from core import weather

KEEP_SECONDS = 3600
RETRY_SECONDS = 60  # after a failure, do not ask again at once


class ForecastCache:
    def __init__(self, clock=time.monotonic):
        self._clock = clock
        self._saved = {}  # district id -> (valid until, result or None)
        self._lock = threading.Lock()

    def get(self, district):
        """Return {"district", "updated_at", "alerts"}, or None if the weather is not available."""
        with self._lock:
            until, result = self._saved.get(district["id"], (0, None))
            if self._clock() < until:
                return result
        try:
            daily = weather.fetch_daily(district)
            result = {
                "district": district["id"],
                "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "alerts": weather.make_alerts(daily),
                "forecast_until": daily["time"][-1],
            }
            keep = KEEP_SECONDS
        except weather.WeatherError:
            result, keep = None, RETRY_SECONDS
        with self._lock:
            self._saved[district["id"]] = (self._clock() + keep, result)
        return result
