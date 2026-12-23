import io

import numpy as np
import pytest
from PIL import Image, ImageFilter

from core import config
from core.image_checks import check_image, to_jpeg


@pytest.mark.parametrize("fmt", ["JPEG", "PNG", "WEBP"])
def test_accepts_supported_formats(photo, encode, fmt):
    assert check_image(encode(photo, fmt)).ok


def test_accepts_transparent_png(photo, encode):
    result = check_image(encode(photo.convert("RGBA"), "PNG"))
    assert result.ok and result.image.mode == "RGB"


@pytest.mark.parametrize("data", [b"", b"not a photo", b"%PDF-1.7"])
def test_rejects_other_files(data):
    assert check_image(data).reason == "wrong_type"


def test_rejects_gif_and_cut_off_file(photo, encode):
    assert check_image(encode(photo, "GIF")).reason == "wrong_type"
    data = encode(photo)
    assert check_image(data[:len(data) // 2]).reason == "wrong_type"


def test_rejects_file_over_limit():
    assert check_image(b"x" * (config.MAX_FILE_MB * 1024 * 1024 + 1)).reason == "too_large"


def test_rejects_dark_bright_blurry_small(photo, encode):
    def reason(img):
        return check_image(encode(img)).reason
    assert reason(photo.point(lambda v: v // 10)) == "too_dark"
    assert reason(photo.point(lambda v: 235 + v // 20)) == "too_bright"
    assert reason(photo.filter(ImageFilter.GaussianBlur(12))) == "too_blurry"
    assert reason(photo.resize((100, 100))) == "too_small"


def test_sharp_subject_with_blurred_background_is_ok(photo, encode):
    img = photo.filter(ImageFilter.GaussianBlur(12))
    img.paste(photo.crop((200, 150, 600, 450)), (200, 150))
    assert check_image(encode(img)).ok


def test_resizes(photo, encode):
    assert check_image(encode(photo.resize((4000, 3000)))).image.size == (1024, 768)


def test_rotates_and_removes_gps(photo, encode):
    exif = Image.Exif()
    exif[0x0112] = 6                                   # rotated 90 degrees
    exif[0x8825] = {1: "N", 2: (34.0, 1.0, 0.0)}       # GPS position
    data = encode(photo, exif=exif, comment=b"secret")
    assert Image.open(io.BytesIO(data)).getexif().get_ifd(0x8825)

    result = check_image(data)
    assert result.image.size == (600, 800)
    sent = to_jpeg(result.image)
    assert not Image.open(io.BytesIO(sent)).getexif()
    assert b"secret" not in sent and b"Exif" not in sent


def test_small_file_with_huge_picture_is_rejected(encode):
    data = encode(Image.new("RGB", (9000, 9000)), "PNG")
    assert len(data) < 1024 * 1024 and check_image(data).reason == "too_large"


def test_high_resolution_phone_jpeg_is_accepted(photo, encode):
    assert check_image(encode(photo.resize((9000, 6750)))).ok
