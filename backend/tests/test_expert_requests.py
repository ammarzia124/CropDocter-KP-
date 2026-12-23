import pytest

from backend.tests.conftest import ADMIN, EXPERT, EXPERT2, FARMER, OTHER, error


@pytest.fixture
def new_id(api, photo):
    return lambda token=FARMER: api.diagnose(photo, token).json()["id"]


def reply(api, id, token=EXPERT, **body):
    return api.call("POST", f"/expert-requests/{id}/reply?lang=ur", token,
                    json={"message": "Remove the bad leaves", **body})


def assign(api, id, expert_id, token=ADMIN):
    return api.call("POST", f"/expert-requests/{id}/assign", token, json={"expert_id": expert_id})


def test_request_waits_when_there_is_no_expert(api, new_id):
    id = new_id()
    response = api.ask(id)
    assert response.status_code == 201
    body = response.json()
    assert set(body) == {"id", "diagnosis_id", "crop", "status", "message", "created_at",
                         "expert_id", "reply", "replied_at", "corrected_disease_id",
                         "corrected_name"}
    assert (body["status"], body["expert_id"], body["diagnosis_id"]) == ("waiting", None, id)
    assert error(api.ask(id)) == (409, "already_exists")


def test_new_case_goes_to_the_least_busy_active_expert(api, new_id):
    api.add_expert(EXPERT)
    first = api.ask(new_id()).json()
    assert (first["status"], first["expert_id"]) == ("assigned", "drkhan")
    api.add_expert(EXPERT2)
    assert api.ask(new_id()).json()["expert_id"] == "drshah"
    api.store.save_user("drshah", {"active": False})
    assert api.ask(new_id()).json()["expert_id"] == "drkhan"
    # Experts never get their own case.
    assert api.ask(new_id(EXPERT), EXPERT).json()["status"] == "waiting"


def test_who_sees_which_requests(api, new_id):
    api.add_expert(EXPERT)
    mine, other = new_id(), new_id(OTHER)
    api.ask(mine), api.ask(other, OTHER)

    def seen(token):
        found = api.call("GET", "/expert-requests", token).json()["expert_requests"]
        return [r["id"] for r in found]

    assert seen(FARMER) == [mine] and seen(OTHER) == [other]
    assert seen(EXPERT) == seen(ADMIN) == [other, mine]
    assert seen(EXPERT2) == []


def test_assign(api, new_id):
    id = new_id()
    api.ask(id)
    for token in (FARMER, EXPERT):
        assert error(assign(api, id, "drkhan", token)) == (403, "forbidden")
    assert error(assign(api, id, "ali")) == (422, "invalid_request")  # not an expert
    api.add_expert(EXPERT), api.add_expert(EXPERT2)
    assert error(assign(api, "0" * 32, "drkhan")) == (404, "not_found")
    assert assign(api, id, "drkhan").json()["status"] == "assigned"
    # After a change, the first expert has no access any more.
    assert assign(api, id, "drshah").json()["expert_id"] == "drshah"
    assert error(api.call("GET", f"/diagnoses/{id}", EXPERT)) == (404, "not_found")
    assert error(reply(api, id, EXPERT)) == (404, "not_found")
    assert reply(api, id, EXPERT2).status_code == 200
    assert error(assign(api, id, "drkhan")) == (409, "already_exists")


def test_reply(api, new_id):
    api.add_expert(EXPERT)
    api.call("PUT", "/me", json={"fcm_token": "phone-1", "language": "ps"})
    id = new_id()
    api.ask(id)

    for token in (FARMER, ADMIN):
        assert error(reply(api, id, token)) == (403, "forbidden")
    assert error(reply(api, id, EXPERT2)) == (404, "not_found")
    assert error(reply(api, id, message="  ")) == (422, "invalid_request")
    assert error(reply(api, id, corrected_disease_id="nothing")) == (422, "invalid_request")
    assert api.notifier.sent == []

    body = reply(api, id, corrected_disease_id="tomato_early_blight").json()
    assert body["status"] == "answered" and body["replied_at"].endswith("Z")
    assert api.notifier.sent == [("phone-1", id, "ps")]
    assert error(reply(api, id)) == (409, "already_exists")

    seen = api.call("GET", "/expert-requests?lang=en").json()["expert_requests"][0]
    assert seen["reply"] == "Remove the bad leaves"
    assert seen["corrected_name"] == "Early blight"


def test_notification_problems_never_stop_the_reply(api, new_id, monkeypatch):
    api.add_expert(EXPERT)
    api.call("PUT", "/me", json={"fcm_token": "old-phone"})
    first, second = new_id(), new_id()
    api.ask(first), api.ask(second)

    def crash(*args):
        raise RuntimeError
    with monkeypatch.context() as patch:
        patch.setattr(api.notifier, "expert_replied", crash)
        assert reply(api, first).status_code == 200
    api.notifier.works = False  # Firebase says that this token is dead
    assert reply(api, second).status_code == 200
    assert api.store.get_user("ali")["fcm_token"] == ""


def test_feedback(api, new_id):
    id = new_id()
    send = {"diagnosis_id": id, "correct": True, "comment": "Thanks"}
    response = api.call("POST", "/feedback", json=send)
    assert response.status_code == 201 and response.json() == {"id": id}
    api.call("POST", "/feedback", json={**send, "correct": False})
    assert [f["correct"] for f in api.store.feedback.values()] == [False]  # replaced
    assert error(api.call("POST", "/feedback", json={"diagnosis_id": id})) == (422, "invalid_request")
