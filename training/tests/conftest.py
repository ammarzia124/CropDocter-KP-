import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

# So that "pytest training/tests" finds core/ and training/ from any folder.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


@pytest.fixture(autouse=True)
def settings(monkeypatch):
    """Tests never use your .env file or the real API."""
    monkeypatch.setenv("VISION_API_KEY", "")
    monkeypatch.setenv("VISION_MODEL", "")
    monkeypatch.setenv("DEMO_MODE", "false")


@pytest.fixture
def make_photo():
    """A sharp picture. Another seed gives another picture."""
    def _make(seed):
        rng = np.random.default_rng(seed)
        blocks = Image.fromarray(rng.integers(30, 220, (12, 16, 3), dtype=np.uint8))
        return blocks.resize((640, 480), Image.Resampling.NEAREST)
    return _make
