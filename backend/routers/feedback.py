"""Was the result correct?"""
from datetime import datetime, timezone

from fastapi import APIRouter
from pydantic import BaseModel, Field

from backend.deps import CurrentUser, StoreDep
from backend.routers.diagnoses import own_diagnosis

router = APIRouter()


class Feedback(BaseModel):
    diagnosis_id: str = Field(pattern=r"^[0-9a-f]{32}$")
    correct: bool
    comment: str = Field("", max_length=1000)


@router.post("/feedback", status_code=201)
def send(body: Feedback, user: CurrentUser, store: StoreDep):
    diagnosis = own_diagnosis(body.diagnosis_id, user, store)
    # Same id as the diagnosis: sending feedback again replaces the old feedback.
    store.save_feedback({
        "id": diagnosis["id"],
        "uid": user.uid,
        "correct": body.correct,
        "comment": body.comment.strip(),
        "created_at": datetime.now(timezone.utc),
    })
    return {"id": diagnosis["id"]}
