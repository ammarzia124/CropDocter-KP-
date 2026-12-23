"""Diagnose a photo, and the user's history."""
import logging
import re
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response
from starlette.datastructures import UploadFile

from core import knowledge
from core.image_checks import check_image, to_jpeg

from backend.crops import require_available
from backend.deps import CurrentUser, ItemId, LangQuery, StoreDep, client_ip, recheck_login
from backend.errors import ApiError, invalid, not_found
from backend.model import pick_model
from backend.views import diagnosis_view

log = logging.getLogger(__name__)
router = APIRouter()

PHOTO_PROBLEMS = {
    "wrong_type": "Please send a JPEG, PNG or WEBP photo",
    "too_large": "The photo is too large",
    "too_small": "The photo is too small",
    "too_dark": "The photo is too dark",
    "too_bright": "The photo is too bright",
    "too_blurry": "The photo is too blurry",
}


@dataclass
class DiagnoseForm:
    photo: bytes
    crop: str
    lang: str
    save_photo: bool
    request_id: str


def limit_diagnose(request: Request, user: CurrentUser):
    limiter, settings = request.app.state.limiter, request.app.state.settings
    limiter.check(f"diagnose:{user.uid}", settings.diagnose_per_minute)
    limiter.check(f"diagnose-day:{user.uid}", settings.diagnose_per_day, seconds=24 * 3600)
    # Anyone can make many guest accounts, so also count by address.
    limiter.check(f"diagnose-ip:{client_ip(request)}", settings.diagnose_per_minute_ip)


async def read_form(request: Request, _=Depends(limit_diagnose)) -> DiagnoseForm:
    """Read the upload by hand, so that login and limits are checked BEFORE the photo is read."""
    async with request.form(max_files=1, max_fields=5) as form:
        photo, crop = form.get("photo"), form.get("crop")
        lang, save_photo = form.get("lang", "en"), form.get("save_photo", "false")
        if not isinstance(photo, UploadFile):
            raise invalid("Please send a photo")
        if not isinstance(crop, str):
            raise invalid("Please choose a crop")
        if lang not in knowledge.LANGUAGES:
            raise invalid("lang must be en, ur or ps")
        if save_photo not in ("true", "false"):
            raise invalid("save_photo must be true or false")
        request_id = form.get("request_id") or uuid.uuid4().hex
        if not isinstance(request_id, str) or not re.fullmatch("[0-9a-f]{32}", request_id):
            raise invalid("request_id must be 32 characters: 0-9 and a-f")
        require_available(crop)
        return DiagnoseForm(await photo.read(), crop, lang, save_photo == "true", request_id)


# The form is read by hand above, so describe it here for the /docs page.
FORM_DOCS = {"requestBody": {"required": True, "content": {"multipart/form-data": {"schema": {
    "type": "object",
    "required": ["photo", "crop"],
    "properties": {
        "photo": {"type": "string", "format": "binary"},
        "crop": {"type": "string"},
        "lang": {"type": "string", "enum": ["en", "ur", "ps"], "default": "en"},
        "save_photo": {"type": "boolean", "default": False},
        "request_id": {"type": "string", "pattern": "^[0-9a-f]{32}$"},
    }}}}}}


# "def" and not "async def": FastAPI runs it in a thread, so the slow AI call blocks nobody.
@router.post("/diagnose", openapi_extra=FORM_DOCS)
def diagnose(request: Request, user: CurrentUser, store: StoreDep,
             form: Annotated[DiagnoseForm, Depends(read_form)]):
    # The same request_id means: the phone lost our answer and tries again. Do not pay twice.
    saved = store.get_diagnosis(form.request_id)
    if saved:
        if saved["uid"] != user.uid:
            raise invalid("Please use a new request_id")
        return diagnosis_view(saved, form.lang, user, store.get_request(saved["id"]))

    check = check_image(form.photo)
    if not check.ok:
        raise ApiError(422, check.reason, PHOTO_PROBLEMS.get(check.reason, "Photo problem"))

    model = pick_model(request.app.state.model, form.crop)
    result = model.diagnose(check.image, form.crop)
    if result.status == "error":
        raise ApiError(503, result.error or "service", "The AI service could not answer")

    raw_id = result.disease_id
    record = {
        "id": form.request_id,
        "uid": user.uid,
        "created_at": datetime.now(timezone.utc),
        "crop": form.crop,
        "status": result.status,
        "disease_id": raw_id if result.can_show_guidance else None,
        # The unsure guess is kept apart. Only experts and admins see it.
        "ai_suggestion": {"disease_id": raw_id, "other_possibilities": result.other_possibilities},
        "confidence": result.confidence,
        "severity": result.severity,
        "visible_signs": result.visible_signs,
        "is_sample": result.is_sample,
        "photo_saved": False,
        "model": {"name": model.name, "version": model.version},
    }
    if form.save_photo and store.can_save_photos:
        try:
            # The cleaned image has no GPS location or other hidden data.
            store.save_photo(user.uid, record["id"], to_jpeg(check.image))
            record["photo_saved"] = True
        except Exception as exc:  # the farmer still gets the result
            log.error("Photo not saved: %s", type(exc).__name__)
    store.add_diagnosis(record)
    try:
        # The AI needs some seconds. If the account was deleted meanwhile, keep nothing.
        recheck_login(request)
    except ApiError:
        store.delete_diagnosis(record)
        raise
    return diagnosis_view(record, form.lang, user)


def readable_diagnosis(id: ItemId, user: CurrentUser, store: StoreDep) -> dict:
    """The diagnosis, if this user is the owner, its assigned expert or an admin."""
    record = store.get_diagnosis(id)
    if record is None:
        raise not_found()
    if record["uid"] == user.uid or user.role == "admin":
        return record
    if user.role == "expert":
        request = store.get_request(id)
        if request and request["expert_id"] == user.uid:
            return record
    raise not_found()


def own_diagnosis(id, user, store) -> dict:
    record = store.get_diagnosis(id)
    if record is None or record["uid"] != user.uid:
        raise not_found()
    return record


Readable = Annotated[dict, Depends(readable_diagnosis)]


@router.get("/diagnoses")
def history(user: CurrentUser, store: StoreDep, lang: LangQuery = "en",
            limit: Annotated[int, Query(ge=1, le=100)] = 20):
    requests = {r["id"]: r for r in store.list_requests(1000, uid=user.uid)}
    return {"diagnoses": [diagnosis_view(r, lang, user, requests.get(r["id"]))
                          for r in store.list_diagnoses(user.uid, limit)]}


@router.get("/diagnoses/{id}")
def one(record: Readable, user: CurrentUser, store: StoreDep, lang: LangQuery = "en"):
    return diagnosis_view(record, lang, user, store.get_request(record["id"]))


@router.get("/diagnoses/{id}/photo", response_class=Response,
            responses={200: {"content": {"image/jpeg": {}}}})
def photo(record: Readable, store: StoreDep):
    jpeg = store.get_photo(record["uid"], record["id"]) if record["photo_saved"] else None
    if jpeg is None:
        raise not_found()
    return Response(jpeg, media_type="image/jpeg", headers={"Cache-Control": "private, no-store"})


@router.delete("/diagnoses/{id}", status_code=204)
def delete(id: ItemId, user: CurrentUser, store: StoreDep):
    store.delete_diagnosis(own_diagnosis(id, user, store))
