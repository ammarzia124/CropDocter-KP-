import copy
import json
from datetime import date

import pytest

from core import schedules, weather


def forecast(**changes):
    day = {"temperature_2m_min": 15, "temperature_2m_max": 25, "precipitation_sum": 0,
           "wind_speed_10m_max": 5, "relative_humidity_2m_mean": 40, **changes}
    return {"time": ["2026-12-23"], **{k: [v] for k, v in day.items()}}


@pytest.mark.parametrize("changes,codes", [
    ({}, []),
    ({"precipitation_sum": 5}, ["rain"]),
    ({"wind_speed_10m_max": 45}, ["strong_wind"]),
    ({"temperature_2m_min": -1}, ["frost"]),
    ({"temperature_2m_max": 44}, ["extreme_heat"]),
    ({"relative_humidity_2m_mean": 90}, ["humid_disease_risk"]),
    ({"relative_humidity_2m_mean": 90, "temperature_2m_max": 60}, ["extreme_heat"]),
    ({"precipitation_sum": None, "temperature_2m_min": None}, []),
])
def test_alerts(changes, codes):
    assert [a["code"] for a in weather.make_alerts(forecast(**changes))] == codes


def test_districts_are_complete_and_inside_kp():
    districts = weather.load_districts()
    assert len({d["id"] for d in districts}) == len(districts)
    for d in districts:
        assert all(d["name"][lang] for lang in ("en", "ur", "ps"))
        assert 31 < d["lat"] < 37 and 69 < d["lon"] < 74.2


def test_weather_failure_is_one_clear_error(monkeypatch):
    def fail(*args, **kwargs):
        raise OSError("offline")
    monkeypatch.setattr(weather.urllib.request, "urlopen", fail)
    with pytest.raises(weather.WeatherError):
        weather.fetch_daily(weather.get_district("peshawar"))


TEXT = {"en": "TEST"}
RECORD = {
    "crop": "wheat", "verified": True, "verified_by": "Test Person",
    "entries": [{
        "type": "spray", "from_day": 10, "to_day": 12,
        "growth_stage": TEXT, "title": TEXT, "instructions": TEXT,
        "chemical": {"product": "TEST", "active_ingredient": "TEST", "dose": "TEST",
                     "safety_equipment": "TEST", "waiting_period_days": 0},
    }],
}


def use(monkeypatch, record):
    monkeypatch.setattr(schedules, "load_schedules", lambda: [record])


def test_real_file_has_no_schedules_yet():
    assert schedules.load_schedules() == []
    assert schedules.get_schedule("wheat", date(2026, 11, 1))["consult_expert"]


def test_verified_schedule_and_spray_weather(monkeypatch):
    use(monkeypatch, RECORD)
    alerts = [{"code": "rain", "date": "2026-11-12", "value": 9},
              {"code": "frost", "date": "2026-11-11", "value": 0},
              {"code": "rain", "date": "2026-11-20", "value": 9}]
    entry = schedules.get_schedule("wheat", date(2026, 11, 1), "ur", alerts, "2026-11-13")["entries"][0]
    assert (entry["start_date"], entry["end_date"]) == ("2026-11-11", "2026-11-13")
    assert entry["do_not_spray_dates"] == ["2026-11-12"] and entry["follow_label"]
    entry = schedules.get_schedule("wheat", date(2026, 11, 1))["entries"][0]
    assert entry["weather_known"] is False
    entry = schedules.get_schedule("wheat", date(2026, 11, 1), "en", [], "2026-11-12")["entries"][0]
    assert entry["weather_known"] is False  # the forecast ends before the period does


@pytest.mark.parametrize("path,value", [
    (("verified",), False), (("verified",), "true"), (("verified_by",), " "),
    (("entries", 0, "chemical", "dose"), ""), (("entries", 0, "chemical"), None),
    (("entries", 0, "chemical", "waiting_period_days"), None),
    (("entries", 0, "from_day"), 99), (("entries", 0, "type"), "other"),
])
def test_incomplete_or_unverified_records_are_hidden(monkeypatch, path, value):
    record = copy.deepcopy(RECORD)
    target = record
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    use(monkeypatch, record)
    assert schedules.get_schedule("wheat", date(2026, 11, 1))["entries"] == []


def test_files_are_valid_json():
    json.loads(schedules.DATA_FILE.read_text(encoding="utf-8"))
