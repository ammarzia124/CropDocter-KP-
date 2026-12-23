import json
from types import SimpleNamespace

import httpx2
import pytest
from google.genai import errors

from core import diagnosis as d

GOOD = {
    "is_plant": True, "matches_selected_crop": True, "disease_id": "tomato_late_blight",
    "confidence": 0.92, "severity": "moderate", "visible_signs": ["dark_wet_patches"],
    "other_possibilities": ["tomato_early_blight"],
}


class FakeClient:
    """Pretends to be the Gemini client. Gives the answers in order."""

    def __init__(self, *answers):
        self.answers = list(answers)
        self.calls = []
        self.models = SimpleNamespace(generate_content=self._generate)

    def _generate(self, **request):
        self.calls.append(request)
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return SimpleNamespace(text=json.dumps(answer) if isinstance(answer, dict) else answer)


def run(photo, *answers):
    client = FakeClient(*answers)
    return d.diagnose(photo, "tomato", client=client), client


@pytest.mark.parametrize("confidence,status", [
    (1, "strong_match"), (0.85, "strong_match"), (0.8499, "likely"),
    (0.70, "likely"), (0.6999, "uncertain"), (0, "uncertain"),
])
def test_confidence_limits(photo, confidence, status):
    result, _ = run(photo, {**GOOD, "confidence": confidence})
    assert result.status == status
    assert result.can_show_guidance is (status != "uncertain")


def test_strong_match_details(photo):
    result, client = run(photo, GOOD)
    assert result.disease_id == "tomato_late_blight" and not result.is_sample
    assert result.other_possibilities == ["tomato_early_blight"]
    assert result.visible_signs == ["dark_wet_patches"]
    assert client.calls[0]["model"] == "test-model"


def test_unknown_is_uncertain_even_with_high_confidence(photo):
    result, _ = run(photo, {**GOOD, "disease_id": "unknown", "confidence": 0.99})
    assert result.status == "uncertain" and result.disease_id is None


def test_healthy_uses_our_healthy_record(photo):
    result, _ = run(photo, {**GOOD, "disease_id": "healthy"})
    assert result.disease_id == "tomato_healthy" and result.severity == "unknown"


def test_wrong_crop_and_not_a_plant(photo):
    wrong, _ = run(photo, {**GOOD, "matches_selected_crop": False})
    assert wrong.status == "crop_mismatch" and not wrong.can_show_guidance
    not_plant, _ = run(photo, {**GOOD, "is_plant": False, "matches_selected_crop": False})
    assert not_plant.status == "not_a_plant" and not not_plant.can_show_guidance


@pytest.mark.parametrize("bad", [
    "not json", "", None, "[]", {},
    {**GOOD, "disease_id": "wheat_leaf_rust"}, {**GOOD, "disease_id": "made_up"},
    {**GOOD, "confidence": "high"}, {**GOOD, "confidence": 82}, {**GOOD, "confidence": True},
    {**GOOD, "confidence": float("nan")}, {**GOOD, "is_plant": "yes"},
])
def test_bad_answer_is_retried_once(photo, bad):
    result, client = run(photo, bad, GOOD)
    assert result.status == "strong_match" and len(client.calls) == 2
    result, client = run(photo, bad, bad, GOOD)
    assert (result.status, result.error) == ("error", "bad_response") and len(client.calls) == 2


@pytest.mark.parametrize("signs", [["Use mancozeb now"], ["مینکوزیب ڈالیں"], "rot", None, [1, {}]])
def test_free_text_from_the_ai_is_never_kept(photo, signs):
    result, _ = run(photo, {**GOOD, "visible_signs": signs})
    assert result.visible_signs == []


def api_error(code, message="x"):
    return errors.APIError(code, {"error": {"code": code, "message": message, "status": "S"}})


@pytest.mark.parametrize("exc,reason", [
    (httpx2.ConnectError("offline"), "no_internet"),
    (httpx2.ReadTimeout("slow"), "no_internet"),
    (api_error(400, "API_KEY_INVALID"), "api_key"),
    (api_error(403), "api_key"),
    (api_error(404), "setup"),
    (api_error(429), "busy"),
    (api_error(503), "service"),
    (RuntimeError("surprise"), "service"),
])
def test_failures_become_friendly_errors(photo, exc, reason):
    result, _ = run(photo, exc)
    assert (result.status, result.error) == ("error", reason)


def test_missing_settings(photo, monkeypatch):
    monkeypatch.setenv("VISION_MODEL", "")
    assert d.diagnose(photo, "tomato").error == "setup"
    monkeypatch.setenv("VISION_API_KEY", "")
    assert d.diagnose(photo, "tomato").error == "api_key"


@pytest.mark.parametrize("crop", ["wheat", "tomato", "potato"])
def test_demo_mode_never_calls_the_api(photo, monkeypatch, crop):
    monkeypatch.setenv("DEMO_MODE", "true")
    client = FakeClient()
    for case in d.SAMPLE_CASES:
        result = d.diagnose(photo, crop, sample=case, client=client)
        assert result.is_sample
        assert result.can_show_guidance is (case != "uncertain")
    assert client.calls == []
