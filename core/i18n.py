"""Loads the text shown to the user. Missing translations fall back to English."""
import json
from functools import lru_cache
from pathlib import Path

LOCALES_DIR = Path(__file__).resolve().parent.parent / "locales"
LANGUAGES = {"en": "English", "ur": "اردو", "ps": "پښتو"}
RTL = {"ur", "ps"}


@lru_cache(maxsize=None)
def _load(language):
    try:
        return json.loads((LOCALES_DIR / f"{language}.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        if language == "en":
            raise  # English is the fallback, so it must exist
        return {}


def text(key, language="en"):
    return _load(language).get(key) or _load("en").get(key) or key
