"""Puts the parts together. Tests call create_app() with their own fake parts."""
import logging

from fastapi import FastAPI

from backend.auth import DevAuth, FirebaseAuth
from backend.body_limit import BodyLimit
from backend.errors import add_error_handlers
from backend.forecasts import ForecastCache
from backend.model import load_model
from backend.notify import FirebaseNotifier, NoNotifier
from backend.rate_limit import RateLimiter
from backend.routers import diagnoses, expert_requests, farm, feedback, me, panel, public
from backend.settings import Settings
from backend.storage.memory import MemoryStore

log = logging.getLogger("uvicorn.error")  # uvicorn shows this one in the terminal


def start_firebase(settings):
    import firebase_admin
    options = {}
    if settings.firebase_project_id:
        options["projectId"] = settings.firebase_project_id
    return firebase_admin.initialize_app(options=options)


def create_app(settings: Settings, *, store=None, auth=None, model=None, notifier=None):
    app = FastAPI(title="CropDoctor KP API")
    state = app.state
    state.settings = settings
    state.limiter = RateLimiter()
    state.forecasts = ForecastCache()
    state.model = model or load_model(settings.model_backend)

    # Local parts. settings.py makes sure that dev login never meets the real database.
    firebase = None
    if settings.auth_mode == "firebase" and auth is None or (
            settings.store_mode == "firestore" and store is None):
        firebase = start_firebase(settings)

    if auth is None:
        auth = FirebaseAuth(firebase) if settings.auth_mode == "firebase" else DevAuth()
    if store is None:
        if settings.store_mode == "firestore":
            from backend.storage.firebase import FirebaseStore
            store = FirebaseStore(firebase, settings.storage_bucket)
        else:
            store = MemoryStore()
    state.auth, state.store = auth, store
    state.notifier = notifier or (FirebaseNotifier(firebase) if firebase else NoNotifier())

    if settings.auth_mode == "dev":
        log.warning("DEV MODE: fake login is on. Never use this on a public server.")
    if settings.store_mode == "memory":
        log.warning("Data is kept in memory only. It is lost when the server stops.")

    app.add_middleware(BodyLimit)
    add_error_handlers(app)
    # A new feature = a new file in routers/ and one more name here.
    for part in (public, farm, diagnoses, expert_requests, feedback, me, panel):
        app.include_router(part.router)
    return app
