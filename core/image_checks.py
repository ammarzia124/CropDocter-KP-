"""Checks and cleans a photo before it is sent to the AI."""
import io
from dataclasses import dataclass
from typing import Optional

import cv2
import numpy as np
from PIL import Image, ImageOps

from core import config

# MPO is the JPEG variant that many phone cameras save.
ALLOWED_FORMATS = {"JPEG", "MPO", "PNG", "WEBP"}


@dataclass
class ImageCheck:
    ok: bool
    # "ok", "wrong_type", "too_large", "too_small", "too_dark", "too_bright" or "too_blurry"
    reason: str
    image: Optional[Image.Image] = None  # cleaned photo, only when ok


def check_image(data: bytes) -> ImageCheck:
    """Validate a photo. The returned image has no metadata, so no GPS location."""
    if len(data) > config.MAX_FILE_MB * 1024 * 1024:
        return ImageCheck(False, "too_large")
    try:
        img = Image.open(io.BytesIO(data))
        if img.format not in ALLOWED_FORMATS:
            return ImageCheck(False, "wrong_type")
        # Decode big JPEGs at reduced size to save memory (no effect on PNG/WEBP).
        img.draft("RGB", (config.MAX_SIDE_PX * 2, config.MAX_SIDE_PX * 2))
        # A tiny PNG file can unpack into a huge picture and fill the memory.
        if img.width * img.height > config.MAX_PIXELS:
            return ImageCheck(False, "too_large")
        img = ImageOps.exif_transpose(img).convert("RGB")
    except Image.DecompressionBombError:
        return ImageCheck(False, "too_large")
    except Exception:  # Pillow raises many different errors for damaged files
        return ImageCheck(False, "wrong_type")

    img.thumbnail((config.MAX_SIDE_PX, config.MAX_SIDE_PX))
    if min(img.size) < config.MIN_SIDE_PX:
        return ImageCheck(False, "too_small")

    # A new image built only from the pixels carries no EXIF, GPS or comments.
    pixels = np.asarray(img)
    img = Image.fromarray(pixels)

    gray = cv2.cvtColor(pixels, cv2.COLOR_RGB2GRAY)
    brightness = float(gray.mean())
    if brightness < config.DARK_LIMIT:
        return ImageCheck(False, "too_dark")
    if brightness > config.BRIGHT_LIMIT:
        return ImageCheck(False, "too_bright")
    if sharpness(gray) < config.BLUR_LIMIT:
        return ImageCheck(False, "too_blurry")
    return ImageCheck(True, "ok", img)


def sharpness(gray) -> float:
    """Sharpness of the sharpest part of the photo.

    A good close-up often has a blurred background, so we score a 4x4 grid and use the
    second-sharpest tile instead of averaging the whole photo.
    """
    edges = cv2.Laplacian(gray, cv2.CV_64F)
    tiles = [t for row in np.array_split(edges, 4) for t in np.array_split(row, 4, axis=1)]
    return float(sorted(t.var() for t in tiles)[-2])


def to_jpeg(img: Image.Image) -> bytes:
    out = io.BytesIO()
    img.save(out, format="JPEG", quality=88)
    return out.getvalue()
