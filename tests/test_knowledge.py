import copy

import pytest

from core import knowledge as k


CHEMICAL = dict.fromkeys(k.CHEMICAL_FIELDS, "TEST")


def test_data_has_no_problems():
    assert k.validate_data() == []


@pytest.mark.parametrize("crop,count", [("wheat", 6), ("tomato", 6), ("potato", 5)])
def test_every_crop_has_its_diseases_and_healthy(crop, count):
    ids = [d["id"] for d in k.get_diseases_for_crop(crop)]
    assert len(ids) == count and f"{crop}_healthy" in ids


def test_nothing_is_verified_or_has_chemicals_yet():
    """Remove this test when an agronomist verifies the first record."""
    for d in k.load_diseases():
        assert d["verified"] is False and d["chemical_treatment"] == []
        assert d["translation_reviewed"] is False


@pytest.mark.parametrize("verified,by,shown", [
    (False, "", False), (False, "Dr A", False), (True, "", False),
    ("false", "Dr A", False), (True, "Dr A", True),
])
def test_chemicals_only_when_verified(monkeypatch, verified, by, shown):
    record = copy.deepcopy(k.get_disease("tomato_late_blight"))
    record.update(verified=verified, verified_by=by, chemical_treatment=[CHEMICAL])
    monkeypatch.setattr(k, "load_diseases", lambda: [record])
    guidance = k.get_safe_guidance("tomato_late_blight", "ur")
    assert bool(guidance["chemical_treatment"]) is shown
    assert guidance["consult_expert"] is not shown


def test_missing_translation_falls_back_to_english(monkeypatch):
    record = copy.deepcopy(k.get_disease("tomato_late_blight"))
    record["name"]["ps"] = ""
    monkeypatch.setattr(k, "load_diseases", lambda: [record])
    assert k.get_safe_guidance(record["id"], "ps")["name"] == record["name"]["en"]


def test_validate_reports_duplicates_and_missing_fields():
    a = copy.deepcopy(k.get_disease("tomato_late_blight"))
    b = copy.deepcopy(a)
    del b["cause"]
    problems = k.validate_data([a, b])
    assert any("duplicate" in p for p in problems)
    assert any("missing field 'cause'" in p for p in problems)


def test_unknown_id():
    assert k.get_disease("nope") is None and k.get_safe_guidance("nope") is None


@pytest.mark.parametrize("field", k.CHEMICAL_FIELDS)
def test_incomplete_chemical_is_never_shown(monkeypatch, field):
    record = copy.deepcopy(k.get_disease("tomato_late_blight"))
    record.update(verified=True, verified_by="Dr A", chemical_treatment=[{**CHEMICAL, field: ""}])
    monkeypatch.setattr(k, "load_diseases", lambda: [record])
    assert k.get_safe_guidance(record["id"])["chemical_treatment"] == []
    assert any("each chemical needs" in p for p in k.validate_data())


def test_every_sign_is_translated():
    assert all(sign[lang] for sign in k.load_signs().values() for lang in k.LANGUAGES)
