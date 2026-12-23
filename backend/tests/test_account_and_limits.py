import logging

import pytest

from backend.auth import User
from backend.factory import create_app
from backend.model import GeminiModel, load_model
from backend.rate_limit import RateLimiter
from backend.settings import Settings, SettingsError, load_settings
from backend.tests.conftest import EXPERT, EXPERT2, FARMER, OTHER, Api, error

PRIVATE = [("POST", "/diagnose"), ("GET", "/diagnoses"), ("GET", "/diagnoses/" + "0" * 32),
           ("GET", "/diagnoses/" + "0" * 32 + "/photo"), ("DELETE", "/diagnoses/" + "0" * 32),
           ("POST", "/expert-requests"), ("GET", "/expert-requests"),
           ("POST", "/expert-requests/" + "0" * 32 + "/assign"),
           ("POST", "/expert-requests/" + "0" * 32 + "/reply"),
           ("POST", "/feedback"), ("GET", "/me"), ("PUT", "/me"), ("DELETE", "/me")]


@pytest.mark.parametrize("method, path", PRIVATE)
@pytest.mark.parametrize("token", [None, "wrong", "dev:ali:king", "dev:a/b:farmer"])
def test_login_is_needed(api, method, path, token):
    assert error(api.call(method, path, token)) == (401, "unauthenticated")


def test_no_private_endpoint_was_forgotten(api):
    paths = api.http.get("/openapi.json").json()["paths"]
    found = {(m.upper(), p.replace("{id}", "0" * 32)) for p, ops in paths.items() for m in ops}
    public = {("GET", path) for path in (
        "/health", "/crops", "/diseases", "/districts", "/weather", "/schedule")}
    assert found == set(PRIVATE) | public


# --- Profile ---

def test_profile(api, monkeypatch):
    assert api.call("GET", "/me").json() == {
        "uid": "ali", "role": "farmer", "name": "", "phone": "", "district": "", "crops": [],
        "language": "en", "consent_photos": False, "consent_training": False}
    api.call("PUT", "/me", json={"name": "Ali", "crops": ["wheat", "wheat"], "fcm_token": "secret"})
    # A second change keeps the first one. Read-only fields are ignored.
    body = api.call("PUT", "/me", json={"language": "ps", "role": "admin", "uid": "x", "phone": "1"})
    assert body.json() == api.call("GET", "/me").json()
    me = body.json()
    assert (me["name"], me["crops"], me["language"]) == ("Ali", ["wheat"], "ps")
    assert (me["role"], me["uid"], me["phone"]) == ("farmer", "ali", "")
    assert "secret" not in body.text and "fcm_token" not in body.text
    assert api.store.get_user("ali")["fcm_token"] == "secret"

    monkeypatch.setattr(api.auth, "verify", lambda *a, **k: User("ali", "farmer", "+92300"))
    assert api.call("GET", "/me").json()["phone"] == "+92300"
    assert "+92300" not in str(api.store.users)  # the phone number stays in Firebase login


@pytest.mark.parametrize("body", [{}, {"crops": ["banana"]}, {"language": "fr"},
                                  {"name": "x" * 101}, {"consent_photos": None}])
def test_wrong_profile(api, body):
    assert error(api.call("PUT", "/me", json=body)) == (422, "invalid_request")


def test_delete_account_removes_everything(api, photo):
    for token in (FARMER, OTHER):
        api.call("PUT", "/me", token, json={"name": "Somebody"})
        id = api.diagnose(photo, token, save_photo="true").json()["id"]
        api.ask(id, token)
        api.call("POST", "/feedback", token, json={"diagnosis_id": id, "correct": True})
    assert api.call("DELETE", "/me").status_code == 204
    store = api.store
    assert api.auth.deleted == ["ali"]
    assert "ali" not in str([store.users, store.diagnoses, store.requests, store.feedback,
                             list(store.photos)])
    # The other farmer still has everything.
    assert [len(t) for t in (store.users, store.diagnoses, store.requests, store.feedback,
                             store.photos)] == [1, 1, 1, 1, 1]


def test_login_is_deleted_last(api, monkeypatch):
    def broken(uid):
        raise RuntimeError
    monkeypatch.setattr(api.store, "delete_account_data", broken)
    assert api.call("DELETE", "/me").status_code == 500
    assert api.auth.deleted == []  # so the user can sign in and try again


def test_cases_of_a_deleted_expert_go_to_another_expert(api, photo):
    api.add_expert(EXPERT)
    done, still_open = (api.diagnose(photo).json()["id"] for _ in range(2))
    api.ask(done), api.ask(still_open)
    api.call("POST", f"/expert-requests/{done}/reply", EXPERT, json={"message": "Hello"})
    api.add_expert(EXPERT2)
    api.call("DELETE", "/me", EXPERT)
    assert api.store.requests[still_open]["expert_id"] == "drshah"
    assert api.store.requests[done]["reply"] == "Hello"
    assert "drkhan" not in str(api.store.requests)


def test_changes_use_the_strict_login_check(api):
    api.call("GET", "/me")
    api.call("PUT", "/me", json={"name": "A"})
    assert api.auth.strict == [False, True]


def test_private_data_is_not_logged(api, photo, caplog):
    caplog.set_level(logging.DEBUG)
    api.call("PUT", "/me", json={"name": "PRIVATE-NAME", "fcm_token": "PRIVATE-TOKEN"})
    api.call("PUT", "/me", json={"name": "PRIVATE-NAME" * 20})
    api.diagnose(photo)
    assert "PRIVATE" not in caplog.text and "dev:ali" not in caplog.text


# --- Rate limits ---

def test_diagnose_limit_is_per_user(photo):
    api = Api(diagnose_per_minute=2)
    assert [api.diagnose(photo).status_code for _ in range(3)] == [200, 200, 429]
    response = api.diagnose(photo)
    assert error(response) == (429, "rate_limited") and int(response.headers["Retry-After"]) > 0
    assert api.diagnose(photo, OTHER).status_code == 200
    assert api.call("GET", "/diagnoses").status_code == 200
    assert len(api.model.calls) == 3


def test_diagnose_limit_per_day_and_per_address(photo):
    api = Api(diagnose_per_day=1)
    assert [api.diagnose(photo).status_code for _ in range(2)] == [200, 429]
    api = Api(diagnose_per_minute_ip=1)
    assert [api.diagnose(photo, t).status_code for t in (FARMER, OTHER)] == [200, 429]


def test_general_and_public_limits():
    api = Api(requests_per_minute=2)
    assert [api.call("GET", "/me").status_code for _ in range(3)] == [200, 200, 429]
    assert api.call("GET", "/me", OTHER).status_code == 200
    assert [api.call("GET", "/crops", None).status_code for _ in range(3)] == [200, 200, 429]
    assert api.call("GET", "/health", None).status_code == 200


def test_a_caller_cannot_fake_the_address():
    def second_call(api):
        calls = [api.call("GET", "/crops", None, headers={"X-Forwarded-For": f"{fake}, 9.9.9.9"})
                 for fake in ("1.1.1.1", "2.2.2.2")]
        return calls[1].status_code
    assert second_call(Api(requests_per_minute=1)) == 429  # header ignored
    assert second_call(Api(requests_per_minute=1, trusted_proxies=1)) == 429  # last address used
    assert second_call(Api(requests_per_minute=1, trusted_proxies=2)) == 200


def test_limiter_starts_again_and_forgets():
    now = [0.0]
    limiter = RateLimiter(clock=lambda: now[0])
    limiter.check("a", 1)
    with pytest.raises(Exception):
        limiter.check("a", 1)
    now[0] = 61
    limiter.check("b", 1)
    assert set(limiter._windows) == {"b"}
    limiter.check("a", 1)


# --- Settings ---

def test_defaults_are_the_safe_ones():
    settings = load_settings()
    assert (settings.auth_mode, settings.store_mode) == ("firebase", "firestore")


@pytest.mark.parametrize("env", [
    {"AUTH_MODE": "dev"},  # Firestore is the default
    {"AUTH_MODE": "dev", "STORE_MODE": "firestore"},
    {"AUTH_MODE": "dev", "STORE_MODE": "memory", "K_SERVICE": "api"},
    {"AUTH_MODE": "DEV", "STORE_MODE": "memory"}, {"AUTH_MODE": "none"}, {"STORE_MODE": "x"},
    {"DIAGNOSE_PER_DAY": "many"}])
def test_unsafe_settings_stop_the_server(monkeypatch, env):
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    with pytest.raises(SettingsError):
        load_settings()


def test_auth_emulator_is_refused_with_the_real_database(monkeypatch):
    monkeypatch.setenv("FIREBASE_AUTH_EMULATOR_HOST", "localhost:9099")
    monkeypatch.delenv("FIRESTORE_EMULATOR_HOST", raising=False)
    with pytest.raises(SettingsError):
        Settings()


def test_demo_mode_through_the_api(monkeypatch, photo):
    api = Api()
    api.app.state.model = load_model("gemini")
    monkeypatch.setenv("DEMO_MODE", "true")
    d = api.diagnose(photo).json()
    assert d["is_sample"] is True and d["model"] == {"name": "demo", "version": "sample"}
    monkeypatch.setenv("DEMO_MODE", "false")
    assert GeminiModel().name == "test-model" and GeminiModel().version.startswith("prompt-")
    assert error(api.diagnose(photo)) == (503, "api_key")  # no key set: no made-up result


def test_create_app_with_local_parts():
    create_app(Settings(auth_mode="dev", store_mode="memory"))
    with pytest.raises(ValueError):
        create_app(Settings(auth_mode="dev", store_mode="memory", model_backend="other"))
