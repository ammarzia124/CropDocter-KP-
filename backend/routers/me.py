"""The user's own profile and account."""
from typing import Annotated, Optional

from fastapi import APIRouter, Request
from pydantic import AfterValidator, BaseModel, Field

from backend.crops import CROP_IDS
from backend.deps import CurrentUser, Lang, StoreDep
from backend.errors import invalid
from backend.experts import hand_over_cases

router = APIRouter()

DEFAULTS = {"name": "", "district": "", "crops": [], "language": "en",
            "consent_photos": False, "consent_training": False}


def _known_crops(crops):
    if not set(crops) <= CROP_IDS:
        raise ValueError("unknown crop")
    return list(dict.fromkeys(crops))  # no doubles


class Profile(BaseModel):
    """Only these fields can change. uid, role and phone in the request are ignored."""
    name: str = Field("", max_length=100)
    district: str = Field("", max_length=100)
    crops: Annotated[list[str], Field(max_length=20), AfterValidator(_known_crops)] = []
    language: Lang = "en"
    consent_photos: bool = False
    consent_training: bool = False
    fcm_token: Optional[str] = Field(None, max_length=4096)  # null or "" = no notifications


def _view(user, saved):
    saved = saved or {}
    # fcm_token is never returned.
    return {"uid": user.uid, "role": user.role, "phone": user.phone,
            **{field: saved.get(field, default) for field, default in DEFAULTS.items()}}


@router.get("/me")
def get_profile(user: CurrentUser, store: StoreDep):
    saved = store.get_user(user.uid)
    if user.is_staff and (saved or {}).get("role") != user.role:
        # New cases are given to the experts found in the users collection.
        store.save_user(user.uid, {"role": user.role})
    return _view(user, saved)


@router.put("/me")
def update_profile(body: Profile, user: CurrentUser, store: StoreDep):
    changes = body.model_dump(exclude_unset=True)  # fields that were not sent stay the same
    if not changes:
        raise invalid("Nothing to change")
    had_consent = (store.get_user(user.uid) or {}).get("consent_photos")
    store.save_user(user.uid, {**changes, "role": user.role})
    if had_consent and changes.get("consent_photos") is False:
        store.delete_photos(user.uid)  # consent withdrawn: also remove the old photos
    return _view(user, store.get_user(user.uid))


@router.delete("/me", status_code=204)
def delete_account(request: Request, user: CurrentUser, store: StoreDep):
    store.delete_account_data(user.uid)
    if user.role == "expert":
        hand_over_cases(store, user.uid)
    # The login goes after the data: if a step above fails, the user can sign in and try again.
    request.app.state.auth.delete_login(user.uid)
    # Once more, for a photo that was being checked just now. From here on, POST /diagnose
    # notices that the login is gone and deletes its own result.
    store.delete_account_data(user.uid)
