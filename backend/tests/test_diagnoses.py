import io

import pytest
from PIL import Image

from core import config, knowledge
from core.diagnosis import Diagnosis

from backend.tests.conftest import (ADMIN, EXPERT, EXPERT2, FARMER, OTHER, ai_answer, encode,
                                    error, noise)


def test_diagnosis_follows_the_contract(api, photo):
    response = api.diagnose(photo, lang="ur")
    assert response.status_code == 200
    d = response.json()
    assert set(d) == {"id", "created_at", "crop", "status", "disease_id", "confidence", "severity",
                      "visible_signs", "guidance", "is_sample", "photo_saved", "model"}
    assert (d["status"], d["disease_id"]) == ("strong_match", "tomato_late_blight")
    assert d["guidance"] == knowledge.get_safe_guidance("tomato_late_blight", "ur")
    assert d["visible_signs"] == ["بھورے دھبے"]
    assert d["model"] == {"name": "fake", "version": "1"}
    assert d["created_at"].endswith("Z")

    # Later the same diagnosis can be read in another language.
    english = api.call("GET", f"/diagnoses/{d['id']}?lang=en").json()
    assert english["guidance"]["name"] != d["guidance"]["name"]
    assert english["visible_signs"] == ["Brown spots"]
    # No Pashto signs: use English.
    assert api.call("GET", f"/diagnoses/{d['id']}?lang=ps").json()["visible_signs"] == ["نسواري داغونه"]


# --- Safety rules ---

@pytest.mark.parametrize("changes, status", [
    ({"confidence": 0.5}, "uncertain"),
    ({"disease_id": "unknown"}, "uncertain"),
    ({"is_plant": False}, "not_a_plant"),
    ({"matches_selected_crop": False}, "crop_mismatch"),
])
def test_farmer_sees_no_disease_or_treatment_when_unsure(api, photo, changes, status):
    api.model.answer = ai_answer(**changes)
    d = api.diagnose(photo).json()
    for view in (d, api.call("GET", f"/diagnoses/{d['id']}").json(),
                 api.call("GET", "/diagnoses").json()["diagnoses"][0]):
        assert view["status"] == status
        assert view["disease_id"] is None and view["guidance"] is None
        assert "ai_suggestion" not in view and "late_blight" not in str(view)


def test_expert_and_admin_see_the_unsure_guess(api, photo):
    api.add_expert(EXPERT)
    api.model.answer = ai_answer(confidence=0.5, other_possibilities=["tomato_early_blight"])
    id = api.diagnose(photo).json()["id"]
    api.ask(id)
    for token in (EXPERT, ADMIN):
        d = api.call("GET", f"/diagnoses/{id}", token).json()
        assert d["disease_id"] is None and d["guidance"] is None
        assert d["ai_suggestion"] == {"disease_id": "tomato_late_blight",
                                      "name": "Late blight",
                                      "other_possibilities": ["tomato_early_blight"]}


def test_unverified_record_gives_no_chemicals(api, photo, monkeypatch):
    record = {**knowledge.get_disease("tomato_late_blight"), "chemical_treatment": ["SECRET"],
              "verified": False}
    monkeypatch.setattr(knowledge, "load_diseases", lambda: [record])
    for guidance in (api.diagnose(photo).json()["guidance"],
                     api.call("GET", "/diseases?crop=tomato", None).json()["diseases"][0]):
        assert guidance["chemical_treatment"] == [] and guidance["consult_expert"] is True


# --- Upload checks ---

def test_photo_problems(api, photo):
    cases = {
        "wrong_type": b"not a photo", "too_small": encode(noise(size=(100, 100, 3))),
        "too_dark": encode(noise(0, 20)), "too_bright": encode(noise(240, 255)),
        "too_blurry": encode(Image.new("RGB", (600, 600), (120, 120, 120))),
        "too_large": b"x" * (config.MAX_FILE_MB * 1024 * 1024 + 1),
    }
    for code, data in cases.items():
        assert error(api.diagnose(data)) == (422, code)
    assert api.model.calls == []


def test_gif_is_refused(api):
    assert error(api.diagnose(encode(noise(), "GIF"))) == (422, "wrong_type")


@pytest.mark.parametrize("fields, code", [
    ({"crop": "maize"}, "crop_not_available"), ({"crop": "banana"}, "invalid_request"),
    ({"lang": "fr"}, "invalid_request"), ({"save_photo": "maybe"}, "invalid_request")])
def test_wrong_fields(api, photo, fields, code):
    assert error(api.diagnose(photo, **fields)) == (422, code)


def test_missing_photo_and_broken_forms(api):
    assert error(api.call("POST", "/diagnose", data={"crop": "tomato"})) == (422, "invalid_request")
    assert error(api.call("POST", "/diagnose", content=b"junk", headers={
        "Content-Type": "multipart/form-data"})) == (422, "invalid_request")
    assert error(api.call("POST", "/diagnose", json={"photo": "x"})) == (422, "invalid_request")


async def send_endless_upload(app, token, with_length):
    """Talk to the app directly and count how much of a 1 GB upload it reads."""
    head = (b'--b\r\nContent-Disposition: form-data; name="photo"; filename="p.jpg"\r\n\r\n')
    sent, answers = [0], []

    async def receive():
        chunk = head if sent[0] == 0 else b"x" * 1024 * 1024
        sent[0] += len(chunk)
        assert sent[0] < 50 * 1024 * 1024, "the server keeps reading"
        return {"type": "http.request", "body": chunk, "more_body": True}

    async def send(message):
        answers.append(message)

    headers = [(b"content-type", b"multipart/form-data; boundary=b")]
    if token:
        headers.append((b"authorization", f"Bearer {token}".encode()))
    if with_length:
        headers.append((b"content-length", str(1024 ** 3).encode()))
    await app({"type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": "POST",
               "scheme": "http", "path": "/diagnose", "raw_path": b"/diagnose", "query_string": b"",
               "root_path": "", "headers": headers, "client": ("1.1.1.1", 1),
               "server": ("test", 80)}, receive, send)
    return sent[0], answers[0]["status"], answers[1]["body"]


@pytest.mark.parametrize("token, with_length, max_read, status, code", [
    (FARMER, False, 12 * 1024 * 1024, 422, b"too_large"),  # stops just after the limit
    (FARMER, True, 0, 422, b"too_large"),  # the size is known, so nothing is read
    (None, False, 0, 401, b"unauthenticated"),  # no login: nothing is read
])
def test_big_upload_stops_early(api, token, with_length, max_read, status, code):
    import anyio
    read, got_status, body = anyio.run(send_endless_upload, api.app, token, with_length)
    assert read <= max_read and got_status == status and code in body


def test_big_json_is_refused(api):
    assert error(api.call("PUT", "/me", json={"name": "x" * 100_000})) == (422, "too_large")


# --- Photos are private ---

def test_photo_is_saved_only_with_consent(api, photo):
    d = api.diagnose(photo).json()
    assert d["photo_saved"] is False and api.store.photos == {}
    assert error(api.call("GET", f"/diagnoses/{d['id']}/photo")) == (404, "not_found")


def test_saved_photo_has_no_location(api, photo):
    assert Image.open(io.BytesIO(photo)).getexif()
    d = api.diagnose(photo, save_photo="true").json()
    assert d["photo_saved"] is True
    assert list(api.store.photos) == [f"photos/ali/{d['id']}.jpg"]
    response = api.call("GET", f"/diagnoses/{d['id']}/photo")
    assert response.headers["content-type"] == "image/jpeg"
    assert "no-store" in response.headers["cache-control"]
    assert not Image.open(io.BytesIO(response.content)).getexif()


def test_result_survives_a_storage_problem(api, photo, monkeypatch):
    def broken(*args):
        raise OSError
    monkeypatch.setattr(api.store, "save_photo", broken)
    response = api.diagnose(photo, save_photo="true")
    assert response.status_code == 200 and response.json()["photo_saved"] is False


# --- AI problems ---

@pytest.mark.parametrize("code", ["no_internet", "api_key", "busy", "setup", "bad_response",
                                  "service"])
def test_ai_problems(api, photo, code):
    api.model.answer = Diagnosis("error", "tomato", error=code)
    assert error(api.diagnose(photo)) == (503, code)
    assert api.store.diagnoses == {}


def test_a_crash_gives_a_clean_error(api, photo, monkeypatch):
    def crash(*args):
        raise RuntimeError("private detail")
    monkeypatch.setattr(api.model, "diagnose", crash)
    response = api.diagnose(photo)
    assert error(response) == (500, "service") and "private" not in response.text


# --- History, reading and deleting ---

def test_history_is_own_only_and_newest_first(api, photo):
    ids = [api.diagnose(photo).json()["id"] for _ in range(3)]
    api.diagnose(photo, OTHER)
    found = api.call("GET", "/diagnoses?limit=2").json()["diagnoses"]
    assert [d["id"] for d in found] == [ids[2], ids[1]]
    assert error(api.call("GET", "/diagnoses?limit=0")) == (422, "invalid_request")


def test_other_farmer_gets_nothing(api, photo):
    id = api.diagnose(photo, save_photo="true").json()["id"]
    api.ask(id)
    calls = [("GET", f"/diagnoses/{id}", None), ("GET", f"/diagnoses/{id}/photo", None),
             ("DELETE", f"/diagnoses/{id}", None),
             ("POST", "/expert-requests", {"diagnosis_id": id, "message": ""}),
             ("POST", "/feedback", {"diagnosis_id": id, "correct": True})]
    for method, path, body in calls:
        assert error(api.call(method, path, OTHER, json=body)) == (404, "not_found")
    assert api.call("GET", "/diagnoses", OTHER).json() == {"diagnoses": []}
    assert api.call("GET", "/expert-requests", OTHER).json() == {"expert_requests": []}
    # Nothing changed.
    assert id in api.store.diagnoses and api.store.photos and api.store.feedback == {}


def test_only_the_assigned_expert_can_read(api, photo):
    api.add_expert(EXPERT)
    id = api.diagnose(photo, save_photo="true").json()["id"]
    paths = [f"/diagnoses/{id}", f"/diagnoses/{id}/photo"]
    for path in paths:  # not assigned yet
        assert error(api.call("GET", path, EXPERT)) == (404, "not_found")
    api.ask(id)
    for path in paths:
        assert api.call("GET", path, EXPERT).status_code == 200
        assert api.call("GET", path, ADMIN).status_code == 200
        assert error(api.call("GET", path, EXPERT2)) == (404, "not_found")
        # The same person without the expert role
        assert error(api.call("GET", path, "dev:drkhan:farmer")) == (404, "not_found")
    for token in (EXPERT, ADMIN):  # reading is not deleting
        assert error(api.call("DELETE", paths[0], token)) == (404, "not_found")


def test_delete_removes_everything_about_it(api, photo):
    id = api.diagnose(photo, save_photo="true").json()["id"]
    api.ask(id)
    api.call("POST", "/feedback", json={"diagnosis_id": id, "correct": False})
    response = api.call("DELETE", f"/diagnoses/{id}")
    assert response.status_code == 204 and response.content == b""
    store = api.store
    assert not (store.diagnoses or store.photos or store.requests or store.feedback)
    assert error(api.call("DELETE", f"/diagnoses/{id}")) == (404, "not_found")
