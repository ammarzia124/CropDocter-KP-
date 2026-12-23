"""Real Firebase login, security rules and the full flow, against the Firebase emulators."""
import os
import time
import uuid
from datetime import datetime, timezone

import pytest
import requests
from fastapi.testclient import TestClient
from firebase_admin import auth as admin_auth

from backend.auth import FirebaseAuth
from backend.errors import ApiError
from backend.factory import create_app
from backend.set_role import set_role
from backend.settings import Settings
from backend.tests.conftest import BUCKET, PROJECT, FakeModel, FakeNotifier

pytestmark = pytest.mark.skipif(not os.environ.get("FIREBASE_AUTH_EMULATOR_HOST"),
                                reason="Firebase emulators are not running")


def login_url(action):
    host = os.environ["FIREBASE_AUTH_EMULATOR_HOST"]
    return f"http://{host}/identitytoolkit.googleapis.com/v1/accounts:{action}?key=test"


@pytest.fixture
def person(firebase_app, firebase_store):
    """Make a user with a role. Returns (uid, ID token)."""
    def make(role=None):
        email = f"{uuid.uuid4().hex}@example.com"
        data = {"email": email, "password": "test-pass", "returnSecureToken": True}
        uid = requests.post(login_url("signUp"), json=data, timeout=10).json()["localId"]
        if role:
            set_role(firebase_app, firebase_store, uid, role)
        answer = requests.post(login_url("signInWithPassword"), json=data, timeout=10).json()
        return uid, answer["idToken"]
    return make


# --- Login ---

def test_login_and_roles(firebase_app, person):
    auth = FirebaseAuth(firebase_app)
    for role in (None, "expert", "admin", "farmer"):
        uid, token = person(role)
        user = auth.verify(token, strict=True)
        assert (user.uid, user.role) == (uid, role or "farmer")
    with pytest.raises(ApiError) as wrong:
        auth.verify("not-a-token", strict=False)
    assert wrong.value.status_code == 401


def test_guest_login(firebase_app):
    token = requests.post(login_url("signUp"), json={"returnSecureToken": True},
                          timeout=10).json()["idToken"]
    assert FirebaseAuth(firebase_app).verify(token, strict=True).role == "farmer"


def test_deleted_and_disabled_logins(firebase_app, person):
    auth = FirebaseAuth(firebase_app)
    uid, token = person()
    auth.delete_login(uid)
    auth.delete_login(uid)  # a second try does no harm
    expert, expert_token = person("expert")
    admin_auth.update_user(expert, disabled=True, app=firebase_app)
    # The expert is refused without strict too.
    for bad, strict in ((token, True), (expert_token, True), (expert_token, False)):
        with pytest.raises(ApiError) as refused:
            auth.verify(bad, strict=strict)
        assert refused.value.status_code == 401


# --- Everything together ---

def test_full_flow(firebase_app, firebase_store, person, photo):
    api = TestClient(create_app(Settings(), store=firebase_store, auth=FirebaseAuth(firebase_app),
                                model=FakeModel(), notifier=FakeNotifier()))
    (farmer, token), (_, other_token), (expert, expert_token) = person(), person(), person("expert")
    me, other, doctor = ({"Authorization": f"Bearer {t}"} for t in (token, other_token, expert_token))

    id = api.post("/diagnose", headers=me, files={"photo": photo},
                  data={"crop": "tomato", "save_photo": "true"}).json()["id"]
    assert api.get(f"/diagnoses/{id}/photo", headers=me).content[:2] == b"\xff\xd8"
    assert api.get(f"/diagnoses/{id}", headers=other).status_code == 404
    assert api.get(f"/diagnoses/{id}", headers=doctor).status_code == 404
    asked = api.post("/expert-requests", headers=me, json={"diagnosis_id": id, "message": "Hi"})
    assert asked.json()["expert_id"] == expert
    assert api.get(f"/diagnoses/{id}/photo", headers=doctor).status_code == 200
    assert api.post(f"/expert-requests/{id}/reply", headers=doctor,
                    json={"message": "Hello"}).status_code == 200
    assert api.get("/expert-requests", headers=me).json()["expert_requests"][0]["reply"] == "Hello"
    assert api.post("/feedback", headers=me,
                    json={"diagnosis_id": id, "correct": True}).status_code == 201

    assert api.delete("/me", headers=me).status_code == 204
    assert firebase_store.get_diagnosis(id) is None and firebase_store.get_request(id) is None
    assert firebase_store.get_photo(farmer, id) is None
    with pytest.raises(admin_auth.UserNotFoundError):
        admin_auth.get_user(farmer, app=firebase_app)
    # The old token cannot make new data.
    assert api.put("/me", headers=me, json={"name": "Ghost"}).status_code == 401


# --- Security rules: a phone that talks directly to Firebase ---

DOCUMENTS = f"projects/{PROJECT}/databases/(default)/documents"


def firestore_call(method, path, token=None, **options):
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    return requests.request(method, f"http://{os.environ['FIRESTORE_EMULATOR_HOST']}/v1/{DOCUMENTS}"
                            f"{path}", headers=headers, timeout=10, **options).status_code


def firestore_list(table, field, value, token):
    where = {"fieldFilter": {"field": {"fieldPath": field}, "op": "EQUAL",
                             "value": {"stringValue": value}}}
    query = {"from": [{"collectionId": table}], "where": where}
    return firestore_call("POST", ":runQuery", token, json={"structuredQuery": query})


def photo_status(uid, id, token=None):
    host = os.environ.get("STORAGE_EMULATOR_HOST", "http://localhost:9199").removeprefix("http://")
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    return requests.get(f"http://{host}/v0/b/{BUCKET}/o/photos%2F{uid}%2F{id}.jpg?alt=media",
                        headers=headers, timeout=10).status_code


@pytest.fixture
def case(firebase_store, person):
    """A farmer with an uncertain and a clear result; the clear one has an expert request."""
    farmer, expert = person(), person("expert")
    ids = {}
    for name, status in (("clear", "strong_match"), ("unsure", "uncertain")):
        id = ids[name] = uuid.uuid4().hex
        record = {"id": id, "uid": farmer[0], "status": status,
                  "created_at": datetime.now(timezone.utc)}
        firebase_store.add_diagnosis(record)
        firebase_store.save_photo(farmer[0], id, b"jpeg")
        firebase_store.save_feedback(record)
    firebase_store.add_request({"id": ids["clear"], "uid": farmer[0], "expert_id": expert[0],
                                "status": "assigned"})
    firebase_store.save_user(farmer[0], {"name": "Ali"})
    return farmer, expert, person("expert"), person(), ids


def test_firestore_rules(case):
    (farmer, token), (_, expert), (_, expert2), (other_uid, other), ids = case
    clear, unsure = ids["clear"], ids["unsure"]
    allowed = [(f"/users/{farmer}", token), (f"/diagnoses/{clear}", token),
               (f"/diagnoses/{clear}", expert), (f"/expert_requests/{clear}", token),
               (f"/expert_requests/{clear}", expert), (f"/feedback/{clear}", token)]
    for path, who in allowed:
        assert firestore_call("GET", path, who) == 200, path
    for path, _ in allowed:  # nobody else
        for who in (other, expert2, None):
            assert firestore_call("GET", path, who) == 403, path
    denied = [(f"/diagnoses/{unsure}", token), (f"/diagnoses/{unsure}", expert),
              (f"/users/{farmer}", expert), (f"/feedback/{clear}", expert), ("/diseases/x", token),
              ("/users", token), ("/diagnoses", token)]
    for path, who in denied:
        assert firestore_call("GET", path, who) == 403, path

    assert firestore_list("expert_requests", "uid", farmer, token) == 200
    assert firestore_list("expert_requests", "uid", farmer, other) == 403
    assert firestore_list("diagnoses", "uid", farmer, other) == 403


def test_nobody_can_write(case):
    (farmer, token), (_, expert), _, _, ids = case
    body = {"fields": {"role": {"stringValue": "admin"}}}
    for path in (f"/users/{farmer}", f"/diagnoses/{ids['clear']}",
                 f"/expert_requests/{ids['clear']}", f"/feedback/{ids['clear']}"):
        for who in (token, expert):
            assert firestore_call("PATCH", path, who, json=body) == 403
            assert firestore_call("DELETE", path, who) == 403


def test_storage_rules(case):
    (farmer, token), (_, expert), (_, expert2), (_, other), ids = case
    assert photo_status(farmer, ids["clear"], token) == 200
    assert photo_status(farmer, ids["clear"], expert) == 200
    for who in (other, expert2, None):
        assert photo_status(farmer, ids["clear"], who) == 403
    assert photo_status(farmer, ids["unsure"], expert) == 403  # not this expert's case

    upload = requests.post(
        f"http://localhost:9199/v0/b/{BUCKET}/o?name=photos%2F{farmer}%2Fnew.jpg", data=b"x",
        headers={"Authorization": f"Bearer {token}"}, timeout=10)
    assert upload.status_code == 403


def test_a_person_without_the_expert_role_loses_access(case, firebase_app, firebase_store):
    _, (expert, old_token), _, _, ids = case
    time.sleep(1.1)  # Firebase counts login times in whole seconds
    set_role(firebase_app, firebase_store, expert, "farmer")
    with pytest.raises(ApiError):
        FirebaseAuth(firebase_app).verify(old_token, strict=False)
    # The case was given to the other expert, so direct reads are refused as well.
    assert firebase_store.get_request(ids["clear"])["expert_id"] != expert
    assert firestore_call("GET", f"/diagnoses/{ids['clear']}", old_token) == 403


def test_withdrawn_photo_consent(case, firebase_store):
    (farmer, _), *_, ids = case
    record = {**firebase_store.get_diagnosis(ids["clear"]), "photo_saved": True}
    firebase_store.add_diagnosis(record)
    firebase_store.delete_photos(farmer)
    assert firebase_store.get_photo(farmer, ids["clear"]) is None
    assert firebase_store.get_diagnosis(ids["clear"]) == {**record, "photo_saved": False}
