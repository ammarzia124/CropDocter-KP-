"""Small helpers shared by the training scripts and by local_model.py.

This file must not import torch, so the server can use it without installing PyTorch.
"""
import csv
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

from core import config

UNKNOWN = "unknown"
# Average and spread of the ImageNet photos. The pretrained models expect these numbers.
MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)


def class_crop(label):
    """"tomato_early_blight" -> "tomato". "unknown" belongs to no crop."""
    return "" if label == UNKNOWN else label.split("_")[0]


def load_photo(path):
    """Open a photo the same way the app does: turned upright, RGB, at most 1024 pixels."""
    with Image.open(path) as img:
        img.draft("RGB", (config.MAX_SIDE_PX * 2, config.MAX_SIDE_PX * 2))
        img = ImageOps.exif_transpose(img).convert("RGB")
    img.thumbnail((config.MAX_SIDE_PX, config.MAX_SIDE_PX))
    return img


def preprocess(image, size):
    """Turn a photo into the numbers the model reads. Used in training tests AND on the server,
    so the model always sees photos prepared in the same way."""
    image = image.convert("RGB").resize((size, size), Image.Resampling.BILINEAR)
    pixels = (np.asarray(image, dtype=np.float32) / 255.0 - MEAN) / STD
    return pixels.transpose(2, 0, 1)  # height x width x colour -> colour x height x width


def softmax(logits, temperature=1.0):
    """Turn raw model scores into probabilities. A temperature above 1 makes them less sure."""
    scores = np.asarray(logits, dtype=np.float64) / temperature
    scores = np.exp(scores - scores.max(axis=-1, keepdims=True))
    return scores / scores.sum(axis=-1, keepdims=True)


def decide(probs, classes, crop, threshold):
    """What the farmer would get when they selected this crop.

    Returns (result, class name, confidence). result is "shown", "uncertain" or "crop_mismatch".
    evaluate.py and local_model.py both use this, so we measure what the farmer really sees.
    """
    best = int(np.argmax(probs))
    label, confidence = classes[best], float(probs[best])
    if label != UNKNOWN and class_crop(label) != crop:
        return "crop_mismatch", label, confidence
    # The app has its own limit too. Our model can be stricter than the app, never looser.
    if label == UNKNOWN or confidence < max(threshold, config.CONFIDENCE_LIKELY):
        return "uncertain", label, confidence
    return "shown", label, confidence


def file_sha256(path):
    """A fingerprint of a file. If one byte changes, the fingerprint changes."""
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_csv(path):
    with open(path, newline="", encoding="utf-8-sig") as f:  # -sig: Excel adds a hidden mark
        return list(csv.DictReader(f))


def write_csv(path, rows, columns):
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_json(path, data):
    Path(path).write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
