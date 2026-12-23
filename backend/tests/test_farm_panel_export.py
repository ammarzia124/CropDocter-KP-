import csv

import pytest

from core import weather

from backend.export_training import export
from backend.forecasts import ForecastCache
from backend.model import OwnModelFirst
from backend.tests.conftest import EXPERT, FARMER, OTHER, FakeModel, error
from training.prepare_data import check_manifest

DAILY = {"time": ["2026-12-23"], "temperature_2m_min": [-1], "temperature_2m_max": [12],
         "precipitation_sum": [9], "wind_speed_10m_max": [5], "relative_humidity_2m_mean": [50]}


@pytest.fixture
def forecast(monkeypatch):
    calls = []

    def fetch(district):
        calls.append(district["id"])
        return DAILY
    monkeypatch.setattr(weather, "fetch_daily", fetch)
    return calls


def test_districts(api):
    found = api.call("GET", "/districts", None).json()["districts"]
    assert {"id", "name"} == set(found[0]) and "peshawar" in {d["id"] for d in found}


def test_weather_is_cached(api, forecast):
    for _ in range(3):
        body = api.call("GET", "/weather?district=peshawar", None).json()
        assert [a["code"] for a in body["alerts"]] == ["rain", "frost"]
    assert forecast == ["peshawar"]


def test_weather_errors(api, monkeypatch):
    def fail(district):
        raise weather.WeatherError("offline")
    monkeypatch.setattr(weather, "fetch_daily", fail)
    assert error(api.call("GET", "/weather?district=peshawar", None)) == (503, "weather_unavailable")
    assert error(api.call("GET", "/weather?district=london", None)) == (404, "not_found")
    # The calendar must still work without weather.
    ok = api.call("GET", "/schedule?crop=wheat&sowing_date=2026-11-10&district=peshawar", None)
    assert ok.json() == {"verified": False, "entries": [], "consult_expert": True}


def test_cache_expires(forecast):
    now = [0.0]
    cache = ForecastCache(clock=lambda: now[0])
    district = weather.get_district("swat")
    cache.get(district)
    now[0] = 3601
    cache.get(district)
    assert len(forecast) == 2


@pytest.mark.parametrize("query", ["crop=banana&sowing_date=2026-11-10", "crop=wheat&sowing_date=x", "crop=wheat"])
def test_schedule_errors(api, query):
    assert error(api.call("GET", f"/schedule?{query}", None)) == (422, "invalid_request")


def test_panel_page(api):
    page = api.call("GET", "/panel", None)
    assert page.status_code == 200 and "script-src 'self'" in page.headers["content-security-policy"]
    assert api.call("GET", "/panel/config", None).json()["dev_login"] is True


@pytest.mark.parametrize("consent, corrected, count", [
    (True, "tomato_early_blight", 1), (False, "tomato_early_blight", 0), (True, None, 0)])
def test_export_needs_consent_and_expert_label(api, photo, tmp_path, consent, corrected, count):
    api.add_expert(EXPERT)
    api.call("PUT", "/me", FARMER, json={"consent_training": consent})
    id = api.diagnose(photo, save_photo="true").json()["id"]
    api.ask(id)
    api.diagnose(photo, OTHER, save_photo="true")
    assert api.call("POST", f"/expert-requests/{id}/reply", EXPERT, json={
        "message": "ok", "corrected_disease_id": corrected}).status_code == 200
    assert export(api.store, tmp_path) == count
    rows = list(csv.DictReader(open(tmp_path / "manifest.csv", encoding="utf-8")))
    assert [r["label"] for r in rows] == [corrected] * count
    assert not rows or check_manifest(rows) == []  # training/prepare_data.py accepts it
    assert "ali" not in (tmp_path / "manifest.csv").read_text()
    assert len(list(tmp_path.glob("*.jpg"))) == count


def test_own_model_is_used_only_for_released_crops(api, photo):
    own = FakeModel()
    own.name, own.released_crops = "own", ("tomato",)
    api.app.state.model = OwnModelFirst(own, FakeModel())
    assert api.diagnose(photo).json()["model"]["name"] == "own"
    assert api.diagnose(photo, crop="potato").json()["model"]["name"] == "fake"
