"""Ask an expert about a diagnosis, and the expert's answer."""
from datetime import datetime, timezone
from typing import Annotated, Optional

from fastapi import APIRouter, BackgroundTasks, Query, Request
from pydantic import BaseModel, Field

from core import knowledge

from backend.deps import CurrentUser, ItemId, LangQuery, StoreDep, require_role
from backend.errors import ApiError, invalid, not_found
from backend.experts import choose_expert
from backend.notify import notify_farmer
from backend.routers.diagnoses import own_diagnosis
from backend.views import request_view

router = APIRouter(prefix="/expert-requests")


class NewRequest(BaseModel):
    diagnosis_id: str = Field(pattern=r"^[0-9a-f]{32}$")
    message: str = Field("", max_length=1000)


class Assign(BaseModel):
    expert_id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,128}$")


class Reply(BaseModel):
    message: str = Field(max_length=2000)
    corrected_disease_id: Optional[str] = None


@router.post("", status_code=201)
def ask(body: NewRequest, user: CurrentUser, store: StoreDep, lang: LangQuery = "en"):
    diagnosis = own_diagnosis(body.diagnosis_id, user, store)
    expert_id = choose_expert(store, user.uid)
    record = {
        "id": diagnosis["id"],
        "uid": user.uid,
        "crop": diagnosis["crop"],
        "status": "assigned" if expert_id else "waiting",
        "message": body.message.strip(),
        "created_at": datetime.now(timezone.utc),
        "expert_id": expert_id,
        "reply": None,
        "replied_at": None,
        "corrected_disease_id": None,
    }
    if not store.add_request(record):
        raise ApiError(409, "already_exists", "You already asked an expert about this result")
    return request_view(record, lang, user)


@router.get("")
def list_requests(user: CurrentUser, store: StoreDep, lang: LangQuery = "en",
                  limit: Annotated[int, Query(ge=1, le=200)] = 100):
    if user.role == "admin":
        found = store.list_requests(limit)
    elif user.role == "expert":
        found = store.list_requests(limit, expert_id=user.uid)
    else:
        found = store.list_requests(limit, uid=user.uid)
    return {"expert_requests": [request_view(r, lang, user) for r in found]}


@router.post("/{id}/assign")
def assign(id: ItemId, body: Assign, store: StoreDep, user: CurrentUser,
           _=require_role("admin"), lang: LangQuery = "en"):
    if store.get_request(id) is None:
        raise not_found()
    expert = store.get_user(body.expert_id)
    if not expert or expert.get("role") != "expert":
        raise invalid("expert_id is not an expert")
    record = store.assign_request(id, body.expert_id)
    if record is None:
        raise ApiError(409, "already_exists", "This request already has an answer")
    return request_view(record, lang, user)


@router.post("/{id}/reply")
def reply(id: ItemId, body: Reply, request: Request, tasks: BackgroundTasks, store: StoreDep,
          user: CurrentUser, _=require_role("expert"), lang: LangQuery = "en"):
    record = store.get_request(id)
    if record is None or record["expert_id"] != user.uid:
        raise not_found()
    if not body.message.strip():
        raise invalid("The reply is empty")
    if body.corrected_disease_id:
        disease = knowledge.get_disease(body.corrected_disease_id)
        if disease is None or disease["crop"] != record["crop"]:
            raise invalid("corrected_disease_id is not a disease of this crop")

    record = store.reply_request(id, user.uid, {
        "reply": body.message.strip(),
        "replied_at": datetime.now(timezone.utc),
        "corrected_disease_id": body.corrected_disease_id or None,
    })
    if record is None:
        raise ApiError(409, "already_exists", "This request already has an answer")
    tasks.add_task(notify_farmer, store, request.app.state.notifier, record)
    return request_view(record, lang, user)
