"""Runs the real screens without a browser."""
import json
import time

import pytest
from streamlit.testing.v1 import AppTest

from core.diagnosis import sample_result
from core.i18n import LANGUAGES, LOCALES_DIR, text


@pytest.mark.parametrize("lang", ["ur", "ps"])
def test_every_text_is_translated(lang):
    en = json.loads((LOCALES_DIR / "en.json").read_text(encoding="utf-8"))
    other = json.loads((LOCALES_DIR / f"{lang}.json").read_text(encoding="utf-8"))
    assert set(en) == set(other) and all(other.values())
    assert "native speaker" in other["_review"]


def test_missing_text_falls_back_to_english():
    assert text("start", "xx") == text("start", "en")


def open_result(photo, lang, case):
    app = AppTest.from_file("../app.py", default_timeout=20)
    for name, value in {"page": "result", "lang": lang, "crop": "tomato", "photo": photo,
                        "result": sample_result("tomato", case)}.items():
        app.session_state[name] = value
    return app.run()


def html(app):
    return " ".join(e.proto.body for e in app.get("html"))


@pytest.mark.parametrize("lang", LANGUAGES)
@pytest.mark.parametrize("case", ["strong_match", "likely", "uncertain", "healthy"])
def test_result_screen(photo, lang, case):
    app = open_result(photo, lang, case)
    assert not app.exception
    page = html(app)
    assert text("sample_banner", lang) in page and text("footer", lang) in page
    assert (text("what_to_do", lang) in page) is (case != "uncertain")
    assert (text("uncertain_title", lang) in page) is (case == "uncertain")


def test_photo_is_sent_only_once(photo, monkeypatch):
    """Changing the language or tapping twice while waiting must not pay for a second AI call."""
    calls = []

    def slow(*args, **kwargs):
        calls.append(1)
        time.sleep(0.5)
        return sample_result("tomato")
    monkeypatch.setattr("core.diagnosis.diagnose", slow)
    app = AppTest.from_file("../app.py", default_timeout=20)
    for name, value in {"page": "photo", "crop": "tomato", "photo": photo}.items():
        app.session_state[name] = value
    app.run()
    app.button(key="photo_analyze").click().run()
    job = app.session_state["job"]
    app.session_state["result"] = None  # as if the first run was interrupted
    app.run()
    assert not app.exception and len(calls) == 1 and app.session_state["job"] is job


def test_expert_screen_without_number(photo):
    app = open_result(photo, "en", "likely")
    app.button(key="result_ask_expert").click().run()
    assert not app.exception and text("expert_soon") in html(app)
