"""The AI model behind one small interface, so it can be replaced without changing the app."""
import hashlib
import os
from typing import Protocol

from core import config, diagnosis
from core.diagnosis import Diagnosis


class Model(Protocol):
    """Name and version are stored with every diagnosis, so models can be compared later.

    SAFETY: a new model must build its answer with core.diagnosis.apply_rules(), so the
    confidence rules stay the same for every model.
    """
    name: str
    version: str

    def diagnose(self, image, crop: str) -> Diagnosis: ...


class GeminiModel:
    """Google's Gemini API, using the code from the web demo."""

    @property
    def name(self):
        return "demo" if config.demo_mode() else config.model_name()

    @property
    def version(self):
        if config.demo_mode():
            return "sample"
        # Changing the prompt changes the results, so the prompt is part of the version.
        return "prompt-" + hashlib.sha256(diagnosis.PROMPT.encode()).hexdigest()[:8]

    def diagnose(self, image, crop):
        return diagnosis.diagnose(image, crop)


class OwnModelFirst:
    """Our own model for the crops that passed the release check, the AI service for the others."""

    def __init__(self, own, other):
        self._own, self._other = own, other

    def for_crop(self, crop) -> Model:
        return self._own if crop in self._own.released_crops else self._other


def pick_model(model, crop) -> Model:
    return model.for_crop(crop) if isinstance(model, OwnModelFirst) else model


def load_model(backend: str):
    if backend == "gemini":
        return GeminiModel()
    if backend == "local":
        # Imported here, because only this mode needs onnxruntime (pip install onnxruntime).
        from training.local_model import LocalModel
        return OwnModelFirst(LocalModel(os.environ.get("LOCAL_MODEL_DIR", "")), GeminiModel())
    raise ValueError(f"Unknown MODEL_BACKEND: {backend}")
