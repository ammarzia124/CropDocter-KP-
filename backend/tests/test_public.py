import pytest

from core import config, knowledge

from backend.tests.conftest import error


def test_health(api):
    assert api.call("GET", "/health", None).json() == {"status": "ok"}


def test_crops(api):
    crops = api.call("GET", "/crops", None).json()["crops"]
    assert len(crops) == 8
    assert {c["id"] for c in crops if c["available"]} == set(config.CROPS)
    assert all(c["name"][lang] for c in crops for lang in ("en", "ur", "ps"))


@pytest.mark.parametrize("lang", ["en", "ur", "ps"])
def test_diseases(api, lang):
    found = api.call("GET", f"/diseases?crop=tomato&lang={lang}", None).json()["diseases"]
    ids = [d["id"] for d in knowledge.get_diseases_for_crop("tomato")]
    assert found == [knowledge.get_safe_guidance(id, lang) for id in ids]


@pytest.mark.parametrize("query, code", [
    ("crop=maize", "crop_not_available"), ("crop=banana", "invalid_request"),
    ("", "invalid_request"), ("crop=tomato&lang=fr", "invalid_request")])
def test_diseases_errors(api, query, code):
    assert error(api.call("GET", f"/diseases?{query}", None)) == (422, code)


def test_unknown_address(api):
    assert error(api.call("GET", "/nothing", None)) == (404, "not_found")
