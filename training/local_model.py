"""Our own model, with the same interface as core.diagnosis.

model = LocalModel("training/exports/first")     # load once, when the server starts
model.name, model.version, model.released_crops
model.diagnose(image, "tomato")                  # returns core.diagnosis.Diagnosis

It needs onnxruntime and numpy, but not PyTorch. It answers only for released crops.
"""
import logging
from pathlib import Path

import numpy as np
import onnxruntime as ort

from core import config, knowledge
from core.diagnosis import Diagnosis, apply_rules
from training.common import UNKNOWN, class_crop, decide, file_sha256, preprocess, read_json, softmax

log = logging.getLogger(__name__)

OTHER_POSSIBLE = 0.10  # show another disease as "also possible" from this confidence


class LocalModel:
    name = "local_model"

    def __init__(self, model_dir):
        """Raises an error when the files are missing or damaged, so you notice at start-up."""
        folder = Path(model_dir)
        info = read_json(folder / "model.json")
        if file_sha256(folder / "model.onnx") != info["onnx_sha256"]:
            raise ValueError("model.onnx does not belong to model.json")
        self.version = info["version"]
        self.classes = info["classes"]
        self.size = info["image_size"]
        self.temperature = info["temperature"]
        self.threshold = info["threshold"]
        self.released_crops = self._read_release(folder / "release.json", info["onnx_sha256"])
        self._session = ort.InferenceSession(str(folder / "model.onnx"),
                                             providers=["CPUExecutionProvider"])

    def _read_release(self, path, onnx_sha256):
        """No release file, or a release of another model, means: nothing is released."""
        if not path.exists():
            return ()
        release = read_json(path)
        if release["onnx_sha256"] != onnx_sha256:
            log.error("release.json belongs to another model. No crop is switched on.")
            return ()
        return tuple(crop for crop in release["released_crops"] if self._has_records(crop))

    def _has_records(self, crop):
        """Every class of this crop must have a record in data/diseases.json."""
        labels = [c for c in self.classes if class_crop(c) == crop]
        return bool(labels) and all(knowledge.get_disease(c) for c in labels)

    def diagnose(self, image, crop) -> Diagnosis:
        """Diagnose a cleaned photo (the image returned by check_image)."""
        if crop not in config.CROPS:
            raise ValueError(f"Unsupported crop: {crop}")
        if crop not in self.released_crops:
            log.warning("%s is not released for model %s", crop, self.version)
            return Diagnosis("error", crop, error="setup")
        return self.diagnose_unreleased(image, crop)

    def diagnose_unreleased(self, image, crop) -> Diagnosis:
        """The same, without the release check. ONLY for tests and compare_with_api.py."""
        try:
            pixels = preprocess(image, self.size)[None]
            scores = self._session.run(None, {"image": pixels})[0][0]
            if not np.isfinite(scores).all():
                raise ValueError("the model returned invalid numbers")
            return self._apply_rules(softmax(scores, self.temperature), crop)
        except Exception:  # the farmer must always get a friendly message, never a crash
            log.exception("The local model failed")
            return Diagnosis("error", crop, error="service")

    def _apply_rules(self, probs, crop):
        """Put our result in the same form as the AI service, then use the app's own rules."""
        outcome, label, confidence = decide(probs, self.classes, crop, self.threshold)
        healthy = f"{crop}_healthy"
        others = sorted(
            ((p, c) for p, c in zip(probs, self.classes)
             if p >= OTHER_POSSIBLE and class_crop(c) == crop and c not in (label, healthy)),
            reverse=True)
        return apply_rules({
            # The model cannot say "this is not a plant". Such photos should become "unknown".
            "is_plant": True,
            "matches_selected_crop": outcome != "crop_mismatch",
            "disease_id": (UNKNOWN if outcome == "uncertain"
                           else "healthy" if label == healthy else label),
            "confidence": min(confidence, 1.0),
            "severity": "unknown",  # this model does not measure severity
            "visible_signs": [],    # and it cannot describe the photo
            "other_possibilities": [c for _, c in others[:3]],
        }, crop)
