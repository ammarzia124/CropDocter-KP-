"""Turns saved records into the JSON of docs/API_CONTRACT.md, in the user's language."""
import hashlib
from datetime import timezone

from core import knowledge
from core.diagnosis import Diagnosis


def iso(time):
    if time is None:
        return None
    return time.astimezone(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def disease_name(disease_id, lang):
    guidance = knowledge.get_safe_guidance(disease_id, lang) if disease_id else None
    return guidance["name"] if guidance else None


def diagnosis_view(record, lang, user, request=None):
    """request = the expert request about this diagnosis, if there is one."""
    expert_id = (request or {}).get("corrected_disease_id")
    if expert_id and not user.is_staff:
        # The expert's own diagnosis replaces the AI's result for the farmer.
        record = {**record, "status": "expert_confirmed", "disease_id": expert_id,
                  "confidence": None, "severity": "unknown"}
    # core decides when a disease and its guidance can be shown.
    show = (record["status"] == "expert_confirmed"
            or Diagnosis(record["status"], record["crop"]).can_show_guidance)
    disease_id = record["disease_id"] if show else None
    view = {
        "id": record["id"],
        "created_at": iso(record["created_at"]),
        "crop": record["crop"],
        "status": record["status"],
        "disease_id": disease_id,
        "confidence": record["confidence"],
        "severity": record["severity"],
        "visible_signs": knowledge.sign_texts(record["visible_signs"], lang),
        # Built now, not saved, so corrected or newly verified data is used at once.
        "guidance": knowledge.get_safe_guidance(disease_id, lang) if disease_id else None,
        "is_sample": record["is_sample"],
        "photo_saved": record["photo_saved"],
        "model": record["model"],
    }
    if user.is_staff:  # farmers never see an unsure guess
        raw = record["ai_suggestion"]
        view["ai_suggestion"] = {**raw, "name": disease_name(raw["disease_id"], lang)}
    return view


def request_view(record, lang, user):
    view = {
        "id": record["id"],
        "diagnosis_id": record["id"],  # same id: one request per diagnosis
        "crop": record["crop"],
        "status": record["status"],
        "message": record["message"],
        "created_at": iso(record["created_at"]),
        "expert_id": record["expert_id"],
        "reply": record["reply"],
        "replied_at": iso(record["replied_at"]),
        "corrected_disease_id": record["corrected_disease_id"],
        "corrected_name": disease_name(record["corrected_disease_id"], lang),
    }
    if user.is_staff:
        # A code, not the uid: it only groups the cases of the same farmer in the expert panel.
        view["farmer"] = hashlib.sha256(record["uid"].encode()).hexdigest()[:12]
    return view
