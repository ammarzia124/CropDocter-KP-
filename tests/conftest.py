import io

import numpy as np
import pytest
from PIL import Image


@pytest.fixture(autouse=True)
def settings(monkeypatch):
    """Fixed settings, so tests never depend on your .env file or use the real API."""
    monkeypatch.setenv("VISION_API_KEY", "test-key")
    monkeypatch.setenv("VISION_MODEL", "test-model")
    monkeypatch.setenv("DEMO_MODE", "false")
    monkeypatch.setenv("EXPERT_WHATSAPP", "")


@pytest.fixture
def photo():
    """A sharp, normally lit picture."""
    rng = np.random.default_rng(0)
    return Image.fromarray(rng.integers(40, 200, (600, 800, 3), dtype=np.uint8))


@pytest.fixture
def encode():
    def _encode(img, fmt="JPEG", **options):
        out = io.BytesIO()
        img.save(out, format=fmt, **options)
        return out.getvalue()
    return _encode
