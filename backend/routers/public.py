"""Endpoints without login."""
from fastapi import APIRouter, Depends

from core import knowledge

from backend.crops import CROPS, require_available
from backend.deps import LangQuery, limit_public

router = APIRouter()


@router.get("/health")
def health():
    return {"status": "ok"}


@router.get("/crops", dependencies=[Depends(limit_public)])
def crops():
    return {"crops": CROPS}


@router.get("/diseases", dependencies=[Depends(limit_public)])
def diseases(crop: str, lang: LangQuery = "en"):
    require_available(crop)
    return {"diseases": [knowledge.get_safe_guidance(d["id"], lang)
                         for d in knowledge.get_diseases_for_crop(crop)]}
