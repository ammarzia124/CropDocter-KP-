"""Districts, weather alerts and the crop calendar. No login needed."""
from datetime import date

from fastapi import APIRouter, Depends, Request

from core import schedules, weather

from backend.crops import CROPS
from backend.deps import LangQuery, limit_public
from backend.errors import ApiError, invalid, not_found

router = APIRouter(dependencies=[Depends(limit_public)])


def find_district(district_id):
    district = weather.get_district(district_id)
    if district is None:
        raise not_found()
    return district


@router.get("/districts")
def districts():
    return {"districts": [{"id": d["id"], "name": d["name"]} for d in weather.load_districts()]}


@router.get("/weather")
def weather_alerts(district: str, request: Request):
    forecast = request.app.state.forecasts.get(find_district(district))
    if forecast is None:
        raise ApiError(503, "weather_unavailable", "The weather service could not answer")
    return forecast


@router.get("/schedule")
def schedule(crop: str, sowing_date: date, request: Request, district: str = "",
             lang: LangQuery = "en"):
    if crop not in {c["id"] for c in CROPS}:
        raise invalid("Unknown crop")
    # Without weather the calendar still works; it then says "check the weather first".
    forecast = request.app.state.forecasts.get(find_district(district)) if district else None
    try:
        return schedules.get_schedule(
            crop, sowing_date, lang, forecast["alerts"] if forecast else (),
            forecast["forecast_until"] if forecast else None)
    except OverflowError as exc:  # a date like 9999-12-31
        raise invalid("Please check: sowing_date") from exc
