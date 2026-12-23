"""The web page for experts: /panel. It uses the same API as the app, with the same checks."""
from pathlib import Path

from fastapi import APIRouter, Depends, Request
from fastapi.responses import FileResponse

from backend.deps import limit_public

FOLDER = Path(__file__).resolve().parent.parent / "panel"
HEADERS = {
    # Only our own script, and only Google's login servers.
    "Content-Security-Policy": (
        "default-src 'none'; script-src 'self'; style-src 'self'; img-src blob:; "
        "connect-src 'self' https://identitytoolkit.googleapis.com https://securetoken.googleapis.com; "
        "base-uri 'none'; form-action 'none'; frame-ancestors 'none'"),
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
}
router = APIRouter(prefix="/panel", dependencies=[Depends(limit_public)], include_in_schema=False)


@router.get("")
def page():
    return FileResponse(FOLDER / "index.html", headers=HEADERS)


@router.get("/panel.js")
def script():
    return FileResponse(FOLDER / "panel.js", headers=HEADERS)


@router.get("/panel.css")
def style():
    return FileResponse(FOLDER / "panel.css", headers=HEADERS)


@router.get("/config")
def config(request: Request):
    settings = request.app.state.settings
    return {"dev_login": settings.auth_mode == "dev", "api_key": settings.firebase_web_api_key}
