"""Reads the backend settings from environment variables (or the .env file in the repo root)."""
import os
from dataclasses import dataclass

from core import config  # noqa: F401  (importing it also loads the .env file)


class SettingsError(RuntimeError):
    """The server must not start with these settings."""


@dataclass(frozen=True)
class Settings:
    auth_mode: str = "firebase"  # "firebase" or "dev"
    store_mode: str = "firestore"  # "firestore" or "memory"
    model_backend: str = "gemini"
    firebase_project_id: str = ""
    storage_bucket: str = ""  # empty = photos are never saved
    firebase_web_api_key: str = ""  # for the expert panel's login page; not a secret
    # How many proxies stand in front of the server (Cloud Run: 1, your computer: 0).
    trusted_proxies: int = 0
    # Limits per minute, except diagnose_per_day.
    requests_per_minute: int = 60
    diagnose_per_minute: int = 5
    diagnose_per_day: int = 50
    diagnose_per_minute_ip: int = 30

    def __post_init__(self):
        """Refuse unsafe combinations. This runs every time settings are created."""
        if self.auth_mode not in ("firebase", "dev"):
            raise SettingsError("AUTH_MODE must be 'firebase' or 'dev'")
        if self.store_mode not in ("firestore", "memory"):
            raise SettingsError("STORE_MODE must be 'firestore' or 'memory'")
        if self.auth_mode == "dev" and self.store_mode != "memory":
            raise SettingsError("AUTH_MODE=dev has no real login. It works only with STORE_MODE=memory")
        # K_SERVICE is set by Google Cloud Run, so this is a public server.
        if self.auth_mode == "dev" and os.environ.get("K_SERVICE"):
            raise SettingsError("AUTH_MODE=dev is not allowed on a public server")
        # With this variable, Firebase accepts tokens without a signature.
        if os.environ.get("FIREBASE_AUTH_EMULATOR_HOST") and not (
                self.store_mode == "memory" or os.environ.get("FIRESTORE_EMULATOR_HOST")):
            raise SettingsError("FIREBASE_AUTH_EMULATOR_HOST is set, but the database is the real one")


def load_settings() -> Settings:
    def text(name, default=""):
        return os.environ.get(name, "").strip() or default

    def number(name, default):
        try:
            value = int(text(name, str(default)))
        except ValueError:
            value = -1
        if value < 0:
            raise SettingsError(f"{name} must be a whole number, 0 or higher")
        return value

    return Settings(
        auth_mode=text("AUTH_MODE", "firebase"),
        store_mode=text("STORE_MODE", "firestore"),
        model_backend=text("MODEL_BACKEND", "gemini"),
        firebase_project_id=text("FIREBASE_PROJECT_ID"),
        storage_bucket=text("FIREBASE_STORAGE_BUCKET"),
        firebase_web_api_key=text("FIREBASE_WEB_API_KEY"),
        trusted_proxies=number("TRUSTED_PROXIES", 0),
        requests_per_minute=number("REQUESTS_PER_MINUTE", 60),
        diagnose_per_minute=number("DIAGNOSE_PER_MINUTE", 5),
        diagnose_per_day=number("DIAGNOSE_PER_DAY", 50),
        diagnose_per_minute_ip=number("DIAGNOSE_PER_MINUTE_IP", 30),
    )
