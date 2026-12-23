import io
import os

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from core.diagnosis import Diagnosis, apply_rules

from backend.auth import DevAuth
from backend.factory import create_app
from backend.settings import Settings
from backend.storage.memory import MemoryStore

FARMER, OTHER = "dev:ali:farmer", "dev:zara:farmer"
EXPERT, EXPERT2 = "dev:drkhan:expert", "dev:drshah:expert"
ADMIN = "dev:boss:admin"


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch):
    """Tests never depend on your .env file and never use the real AI."""
    for name in ("VISION_API_KEY", "AUTH_MODE", "STORE_MODE", "K_SERVICE"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("DEMO_MODE", "false")
    monkeypatch.setenv("VISION_MODEL", "test-model")


def ai_answer(crop="tomato", **changes) -> Diagnosis:
    """What core returns after its safety rules."""
    return apply_rules({
        "is_plant": True, "matches_selected_crop": True, "disease_id": "tomato_late_blight",
        "confidence": 0.9, "severity": "moderate",
        "visible_signs": ["brown_spots"],
        "other_possibilities": [], **changes,
    }, crop)


class FakeModel:
    name, version = "fake", "1"

    def __init__(self):
        self.answer = ai_answer()
        self.calls = []

    def diagnose(self, image, crop):
        self.calls.append((image, crop))
        return self.answer


class FakeNotifier:
    def __init__(self):
        self.sent, self.works = [], True

    def expert_replied(self, fcm_token, request_id, lang):
        self.sent.append((fcm_token, request_id, lang))
        return self.works


class RecordingAuth(DevAuth):
    def __init__(self):
        self.deleted, self.strict = [], []

    def verify(self, token, strict):
        self.strict.append(strict)
        return super().verify(token, strict)

    def delete_login(self, uid):
        self.deleted.append(uid)


class Api:
    """A test client with short helpers. Every helper returns the response."""

    def __init__(self, **limits):
        settings = Settings(auth_mode="dev", store_mode="memory",
                            **{"requests_per_minute": 1000, "diagnose_per_minute": 1000,
                               "diagnose_per_minute_ip": 1000, "diagnose_per_day": 1000, **limits})
        self.store, self.auth = MemoryStore(), RecordingAuth()
        self.model, self.notifier = FakeModel(), FakeNotifier()
        self.app = create_app(settings, store=self.store, auth=self.auth, model=self.model,
                              notifier=self.notifier)
        self.http = TestClient(self.app, raise_server_exceptions=False)

    def call(self, method, path, token=FARMER, **options):
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        headers.update(options.pop("headers", {}))
        return self.http.request(method, path, headers=headers, **options)

    def diagnose(self, photo, token=FARMER, crop="tomato", **fields):
        return self.call("POST", "/diagnose", token, files={"photo": ("p.jpg", photo)},
                         data={"crop": crop, **fields})

    def ask(self, id, token=FARMER, message="Help"):
        return self.call("POST", "/expert-requests", token,
                         json={"diagnosis_id": id, "message": message})

    def add_expert(self, token):
        assert self.call("GET", "/me", token).status_code == 200


@pytest.fixture
def api():
    return Api()


def noise(low=40, high=200, size=(600, 800, 3)):
    return Image.fromarray(np.random.default_rng(0).integers(low, high, size, dtype=np.uint8))


def encode(image, fmt="JPEG", **options):
    out = io.BytesIO()
    image.save(out, format=fmt, **options)
    return out.getvalue()


@pytest.fixture(scope="session")
def photo():
    """A sharp photo that contains a GPS location."""
    exif = Image.Exif()
    exif[0x8825] = {1: "N", 2: (34.0, 1.0, 0.0), 3: "E", 4: (71.0, 31.0, 0.0)}
    return encode(noise(), exif=exif)


def error(response):
    body = response.json()
    assert set(body) == {"error"} and set(body["error"]) == {"code", "message"}
    return response.status_code, body["error"]["code"]


# --- Firebase emulators (used only when they are running, see README) ---

PROJECT, BUCKET = "demo-cropdoctor", "demo-cropdoctor.appspot.com"


@pytest.fixture(scope="session")
def firebase_app():
    import firebase_admin
    from firebase_admin import credentials
    from google.auth.credentials import AnonymousCredentials

    class NoCredential(credentials.Base):
        def get_credential(self):
            return AnonymousCredentials()

    return firebase_admin.initialize_app(NoCredential(), {"projectId": PROJECT}, name="tests")


@pytest.fixture
def firebase_store(firebase_app):
    """An empty store in the emulators."""
    import requests

    from backend.storage.firebase import FirebaseStore
    requests.delete(f"http://{os.environ['FIRESTORE_EMULATOR_HOST']}/emulator/v1/projects/{PROJECT}"
                    "/databases/(default)/documents", timeout=10).raise_for_status()
    return FirebaseStore(firebase_app, BUCKET)
