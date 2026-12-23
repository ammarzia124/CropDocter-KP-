"""All settings and limits in one place."""
import os

from dotenv import load_dotenv

load_dotenv()  # reads .env on your computer; does nothing if the file is missing

CROPS = ("wheat", "tomato", "potato")

# --- Confidence limits ---
# IMPORTANT: "confidence" is the AI model's own estimate. It is NOT measured accuracy.
CONFIDENCE_LIKELY = 0.70  # below this: "uncertain", no treatment shown
CONFIDENCE_STRONG = 0.85  # this or higher: "strong match"

# --- Photo limits (starting values; tune them with real field photos) ---
MAX_FILE_MB = 10
MAX_SIDE_PX = 1024
MAX_PIXELS = 50_000_000  # checked after big JPEGs are reduced
MIN_SIDE_PX = 200       # smaller photos have too little detail
BLUR_LIMIT = 35.0       # lower sharpness than this = too blurry
DARK_LIMIT = 40.0       # average brightness, 0 (black) to 255 (white)
BRIGHT_LIMIT = 225.0

API_TIMEOUT_SECONDS = 60


def _get(name):
    return os.environ.get(name, "").strip()


def api_key():
    return _get("VISION_API_KEY")


def model_name():
    return _get("VISION_MODEL")


def demo_mode():
    return _get("DEMO_MODE").lower() in {"1", "true", "yes", "on"}


def expert_whatsapp():
    """Digits only, because wa.me links do not accept "+" or spaces."""
    return "".join(c for c in _get("EXPERT_WHATSAPP") if c in "0123456789")
