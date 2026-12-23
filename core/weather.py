"""Weather alerts for farmers, from the Open-Meteo forecast (no API key needed).

Before launch, check the terms for our type of use: https://open-meteo.com/en/terms
The free service is for non-commercial use.
"""
import json
import urllib.parse
import urllib.request
from functools import lru_cache
from pathlib import Path

DISTRICTS_FILE = Path(__file__).resolve().parent.parent / "data" / "districts.json"
API_URL = "https://api.open-meteo.com/v1/forecast"
FORECAST_DAYS = 5

# Starting values. A KP agronomist must confirm them.
RAIN_MM = 5
WIND_KMH = 30
FROST_C = 2
HEAT_C = 40
HUMID_PERCENT = 80
HUMID_TEMP_C = (10, 28)  # many leaf diseases like mild, humid weather

DAILY = ("temperature_2m_min", "temperature_2m_max", "precipitation_sum",
         "wind_speed_10m_max", "relative_humidity_2m_mean")


class WeatherError(Exception):
    """The forecast could not be loaded."""


@lru_cache(maxsize=1)
def load_districts():
    return json.loads(DISTRICTS_FILE.read_text(encoding="utf-8"))


def get_district(district_id):
    return next((d for d in load_districts() if d["id"] == district_id), None)


def fetch_daily(district):
    query = urllib.parse.urlencode({
        "latitude": district["lat"], "longitude": district["lon"], "daily": ",".join(DAILY),
        "timezone": "Asia/Karachi", "forecast_days": FORECAST_DAYS,
    })
    try:
        with urllib.request.urlopen(f"{API_URL}?{query}", timeout=15) as response:
            daily = json.load(response)["daily"]
        if any(len(daily[name]) != len(daily["time"]) for name in DAILY):
            raise ValueError("incomplete forecast")
        if not daily["time"]:
            raise ValueError("empty forecast")
        return daily
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise WeatherError(type(exc).__name__) from exc


def make_alerts(daily):
    """Turn a forecast into alert codes. The app holds the text ("may increase disease risk")."""
    alerts = []

    def add(code, day, value):
        alerts.append({"code": code, "date": day, "value": value})

    for i, day in enumerate(daily["time"]):
        low, high, rain, wind, humidity = (daily[name][i] for name in DAILY)
        # A missing value (None) never creates an alert.
        if rain is not None and rain >= RAIN_MM:
            add("rain", day, rain)
        if wind is not None and wind >= WIND_KMH:
            add("strong_wind", day, wind)
        if low is not None and low <= FROST_C:
            add("frost", day, low)
        if high is not None and high >= HEAT_C:
            add("extreme_heat", day, high)
        if None not in (humidity, low, high) and humidity >= HUMID_PERCENT \
                and HUMID_TEMP_C[0] <= (low + high) / 2 <= HUMID_TEMP_C[1]:
            add("humid_disease_risk", day, humidity)
    return alerts
