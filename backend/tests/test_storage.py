"""The same tests for both stores. The Firebase part needs the emulators (see README)."""
import os
import uuid
from datetime import datetime, timedelta, timezone

import pytest

from backend.storage.memory import MemoryStore
from backend.views import iso

NOW = datetime(2026, 12, 1, 8, 30, tzinfo=timezone.utc)


@pytest.fixture(params=["memory", "firebase"])
def store(request):
    if request.param == "memory":
        return MemoryStore()
    if not os.environ.get("FIRESTORE_EMULATOR_HOST"):
        pytest.skip("Firebase emulators are not running")
    return request.getfixturevalue("firebase_store")


def new_record(uid, minutes=0, **more):
    return {"id": uuid.uuid4().hex, "uid": uid, "created_at": NOW + timedelta(minutes=minutes),
            "status": "strong_match", **more}


def new_request(store, uid="u1", expert_id=None, minutes=0):
    record = new_record(uid, minutes, expert_id=expert_id, reply=None)
    record["status"] = "assigned" if expert_id else "waiting"
    assert store.add_request(record)
    return record["id"]


def test_users(store):
    assert store.get_user("u1") is None
    store.save_user("u1", {"name": "Ali", "role": "expert"})
    store.save_user("u1", {"language": "ps"})
    store.save_user("u2", {"role": "farmer"})
    assert store.get_user("u1") == {"name": "Ali", "role": "expert", "language": "ps"}
    assert [e["uid"] for e in store.list_experts()] == ["u1"]


def test_diagnoses(store):
    old, new, other = new_record("u1"), new_record("u1", 5), new_record("u2")
    for record in (new, old, other):
        store.add_diagnosis(record)
    assert [r["id"] for r in store.list_diagnoses("u1", 10)] == [new["id"], old["id"]]
    assert [r["id"] for r in store.list_diagnoses("u1", 1)] == [new["id"]]
    assert iso(store.get_diagnosis(old["id"])["created_at"]) == "2026-12-01T08:30:00.000Z"
    assert store.get_diagnosis("nothing") is None


def test_delete_diagnosis(store):
    record = new_record("u1")
    store.add_diagnosis(record)
    store.save_photo("u1", record["id"], b"jpeg")
    store.add_request({**record, "expert_id": None})
    store.save_feedback(record)
    assert store.get_photo("u1", record["id"]) == b"jpeg"
    store.delete_diagnosis(record)
    assert store.get_diagnosis(record["id"]) is None and store.get_request(record["id"]) is None
    assert store.get_photo("u1", record["id"]) is None
    store.delete_diagnosis(record)  # a second try does no harm


def test_requests(store):
    first = new_request(store)
    second = new_request(store, "u2", "e1", minutes=1)
    assert store.add_request({"id": first}) is False
    assert store.get_request(first)["uid"] == "u1"
    assert [r["id"] for r in store.list_requests(10)] == [second, first]
    assert [r["id"] for r in store.list_requests(10, uid="u1")] == [first]
    assert [r["id"] for r in store.list_requests(10, expert_id="e1")] == [second]
    assert store.open_cases() == ["e1"]

    assert store.assign_request("nothing", "e1") is None
    assert store.assign_request(first, "e1")["status"] == "assigned"
    assert store.reply_request(first, "e2", {"reply": "x"}) is None
    assert store.reply_request(first, "e1", {"reply": "Hello"})["status"] == "answered"
    assert store.reply_request(first, "e1", {"reply": "again"}) is None
    assert store.assign_request(first, "e2") is None
    assert store.get_request(first)["reply"] == "Hello"

    assert [(r["id"], r["status"]) for r in store.release_expert("e1")] == [(second, "waiting")]
    assert store.get_request(first)["status"] == "answered"
    assert store.list_requests(10, expert_id="e1") == [] and store.open_cases() == []


def test_delete_account(store):
    for uid in ("u1", "u10"):  # u10 starts with u1: it must stay
        record = new_record(uid)
        store.save_user(uid, {"name": uid})
        store.add_diagnosis(record)
        store.save_photo(uid, record["id"], b"jpeg")
        store.add_request({**record, "expert_id": None})
        store.save_feedback(record)
        last_id = record["id"]
    store.delete_account_data("u1")
    assert store.get_user("u1") is None and store.list_diagnoses("u1", 10) == []
    assert store.list_requests(10, uid="u1") == []
    assert store.get_user("u10") and store.get_photo("u10", last_id) == b"jpeg"
    assert store.get_diagnosis(last_id) and store.get_request(last_id)
