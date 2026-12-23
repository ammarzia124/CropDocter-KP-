"""The list of crops. A crop is available when core/ has data and AI support for it."""
import json
from pathlib import Path

from core import config

from backend.errors import ApiError, invalid

_DATA = json.loads((Path(__file__).parent / "crops.json").read_text(encoding="utf-8"))
CROPS = [{"id": c["id"], "available": c["id"] in config.CROPS, "name": c["name"]}
         for c in _DATA["crops"]]
CROP_IDS = {c["id"] for c in CROPS}


def require_available(crop):
    if crop in config.CROPS:
        return
    if crop in CROP_IDS:
        raise ApiError(422, "crop_not_available", "This crop is coming soon")
    raise invalid("Unknown crop")
