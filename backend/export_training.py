"""Export expert-checked photos for training, ONLY for farmers who agreed to it.

Run from the repo root:  python -m backend.export_training OUTPUT_FOLDER
Keep the output private and never put it in the repo.
"""
import argparse
import csv
import hashlib
from pathlib import Path

from core import knowledge

FIELDS = ("path", "crop", "label", "source", "location_id", "plant_id", "setting")


def export(store, folder: Path, limit=10_000):
    """Write photos and manifest.csv (the format of training/prepare_data.py). Return the count."""
    folder.mkdir(parents=True, exist_ok=True)
    rows = []
    for request in store.list_requests(limit):
        label = request["corrected_disease_id"]
        # Only the expert's own diagnosis counts as a label, never the AI's guess.
        if request["status"] != "answered" or not label:
            continue
        # Read the consent now, because the farmer may have changed it.
        if (store.get_user(request["uid"]) or {}).get("consent_training") is not True:
            continue
        photo = store.get_photo(request["uid"], request["id"])
        if photo is None:
            continue
        name = f"{request['id']}.jpg"
        (folder / name).write_bytes(photo)
        # The same code for every photo of one farmer keeps the farm in one data set.
        farm = hashlib.sha256(request["uid"].encode()).hexdigest()[:16]
        # The expert may have found that it is a different crop, so use the crop of the label.
        crop = knowledge.get_disease(label)["crop"]
        rows.append((name, crop, label, "kp_field", farm, request["id"], "field"))
    with open(folder / "manifest.csv", "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(FIELDS)
        writer.writerows(rows)
    return len(rows)


if __name__ == "__main__":
    from backend.factory import start_firebase
    from backend.settings import load_settings
    from backend.storage.firebase import FirebaseStore

    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    settings = load_settings()
    if settings.store_mode != "firestore" or not settings.storage_bucket:
        raise SystemExit("Set STORE_MODE=firestore and FIREBASE_STORAGE_BUCKET first.")
    count = export(FirebaseStore(start_firebase(settings), settings.storage_bucket), args.folder)
    print(f"{count} photos exported to {args.folder}")
