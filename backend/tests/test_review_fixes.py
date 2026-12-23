"""Problems that a safety review found. Each test failed before the fix."""
import pytest

from backend.auth import unauthenticated
from backend.tests.conftest import EXPERT, FARMER, OTHER, ai_answer, error


def answer(api, id, corrected, status=200):
    reply = api.call("POST", f"/expert-requests/{id}/reply", EXPERT,
                     json={"message": "ok", "corrected_disease_id": corrected})
    assert reply.status_code == status
    return reply


@pytest.fixture
def case(api, photo):
    api.add_expert(EXPERT)
    id = api.diagnose(photo, save_photo="true").json()["id"]
    api.ask(id)
    return id


def test_expert_diagnosis_replaces_the_ai_guidance(api, case):
    answer(api, case, "tomato_early_blight")
    listed = api.call("GET", "/diagnoses").json()["diagnoses"][0]
    for d in (listed, api.call("GET", f"/diagnoses/{case}").json()):
        assert (d["status"], d["disease_id"]) == ("expert_confirmed", "tomato_early_blight")
        assert d["guidance"]["id"] == "tomato_early_blight" and d["confidence"] is None
    assert api.call("GET", f"/diagnoses/{case}", EXPERT).json()["status"] == "strong_match"


def test_expert_answer_also_helps_after_an_uncertain_result(api, photo):
    api.add_expert(EXPERT)
    api.model.answer = ai_answer(confidence=0.3)
    id = api.diagnose(photo).json()["id"]
    api.ask(id)
    assert api.call("GET", f"/diagnoses/{id}").json()["guidance"] is None
    answer(api, id, "tomato_early_blight")
    assert api.call("GET", f"/diagnoses/{id}").json()["guidance"]["id"] == "tomato_early_blight"


def test_expert_cannot_choose_a_disease_of_another_crop(api, case):
    assert error(answer(api, case, "wheat_loose_smut", 422)) == (422, "invalid_request")


def test_nothing_is_saved_when_the_account_is_deleted_during_the_ai_call(api, photo, monkeypatch):
    normal = api.auth.verify

    def verify(token, strict):
        if api.auth.deleted:
            raise unauthenticated()
        return normal(token, strict)
    monkeypatch.setattr(api.auth, "verify", verify)

    def slow_ai(image, crop):
        assert api.call("DELETE", "/me").status_code == 204
        return ai_answer()
    monkeypatch.setattr(api.model, "diagnose", slow_ai)
    assert api.diagnose(photo, save_photo="true").status_code == 401
    assert not api.store.photos and not api.store.diagnoses and not api.store.users


def test_withdrawing_photo_consent_deletes_old_photos(api, photo):
    api.call("PUT", "/me", json={"consent_photos": True})
    id = api.diagnose(photo, save_photo="true").json()["id"]
    api.call("PUT", "/me", json={"name": "Ali"})
    assert api.store.photos
    api.call("PUT", "/me", json={"consent_photos": False})
    assert not api.store.photos
    assert api.call("GET", f"/diagnoses/{id}", FARMER).json()["photo_saved"] is False


def test_only_staff_see_the_farmer_code(api, case):
    assert "farmer" not in api.call("GET", "/expert-requests").json()["expert_requests"][0]
    assert "ali" not in api.call("GET", "/expert-requests", EXPERT).json()["expert_requests"][0]["farmer"]


def test_retry_with_the_same_request_id_is_not_paid_twice(api, photo):
    first = api.diagnose(photo, request_id="a" * 32).json()
    assert first["id"] == "a" * 32
    assert api.diagnose(photo, request_id="a" * 32).json() == first
    assert len(api.model.calls) == 1
    assert error(api.diagnose(photo, OTHER, request_id="a" * 32)) == (422, "invalid_request")
    assert error(api.diagnose(photo, request_id="../x")) == (422, "invalid_request")
