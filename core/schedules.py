"""Fertilizer and spray calendar.

SAFETY: only complete, agronomist-verified records are used. data/schedules.json is empty until
an agronomist gives us checked data. Never fill it with guesses. The format is in
docs/SCHEDULE_FORMAT.md.
"""
import json
from datetime import date, timedelta
from pathlib import Path

from core.knowledge import is_complete_chemical

DATA_FILE = Path(__file__).resolve().parent.parent / "data" / "schedules.json"
SPRAY_FIELDS = ("product", "active_ingredient", "dose", "safety_equipment", "waiting_period_days")
BAD_SPRAY_WEATHER = {"rain", "strong_wind"}


def load_schedules():
    return json.loads(DATA_FILE.read_text(encoding="utf-8"))


def _entry_ok(entry):
    texts_ok = all(entry.get(f, {}).get("en") for f in ("growth_stage", "title", "instructions"))
    first, last = entry.get("from_day"), entry.get("to_day")
    days_ok = type(first) is int and type(last) is int and 0 <= first <= last
    if entry.get("type") == "fertilizer":
        return texts_ok and days_ok
    return (entry.get("type") == "spray" and texts_ok and days_ok
            and is_complete_chemical(entry.get("chemical"), SPRAY_FIELDS))


def is_usable(record):
    return (record.get("verified") is True and bool(str(record.get("verified_by") or "").strip())
            and bool(record.get("entries")) and all(_entry_ok(e) for e in record["entries"]))


def get_schedule(crop, sowing_date: date, language="en", weather_alerts=(),
                 forecast_until=None):
    """Calendar for one crop. forecast_until is the last day of the forecast ("2026-12-26")."""
    record = next((r for r in load_schedules() if r.get("crop") == crop and is_usable(r)), None)
    if record is None:
        return {"verified": False, "entries": [], "consult_expert": True}

    bad_days = {a["date"] for a in weather_alerts if a["code"] in BAD_SPRAY_WEATHER}
    entries = []
    for entry in record["entries"]:
        start = sowing_date + timedelta(days=entry["from_day"])
        end = sowing_date + timedelta(days=entry["to_day"])
        spray = entry["type"] == "spray"
        entries.append({
            "type": entry["type"],
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
            **{f: entry[f].get(language) or entry[f]["en"]
               for f in ("growth_stage", "title", "instructions")},
            "chemical": entry["chemical"] if spray else None,
            "follow_label": spray,  # the app shows "Follow the product label"
            # Days in this period with rain or strong wind in the forecast: do not spray.
            "do_not_spray_dates": sorted(
                d for d in bad_days if start.isoformat() <= d <= end.isoformat()) if spray else [],
            # False = the forecast does not reach this far: "check the weather first".
            "weather_known": bool(forecast_until) and end.isoformat() <= forecast_until,
        })
    return {"verified": True, "entries": entries, "consult_expert": False}
