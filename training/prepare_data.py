"""Step 1: clean the photos and split them into training, validation and test sets.

python -m training.prepare_data --manifest manifest.csv --images photos --out training/data

The manifest is a CSV file with one line per photo and these columns:
  path         photo file, inside the --images folder
  crop         for example tomato. Use "other" when it is none of our crops
  label        for example tomato_early_blight, tomato_healthy or unknown
  source       where the photo came from. Your own KP field photos must use "kp_field"
  location_id  farm or orchard, for example SWAT-F03 (always needed for field photos)
  plant_id     must be unique in the whole file, for example SWAT-F03-P12
  setting      lab or field
"""
import argparse
import hashlib
import random
import re
from collections import Counter, defaultdict
from pathlib import Path

import cv2
import numpy as np

from core import knowledge
from core.image_checks import check_image
from training.common import UNKNOWN, file_sha256, read_csv, write_csv, write_json

COLUMNS = ("path", "crop", "label", "source", "location_id", "plant_id", "setting")
KP_SOURCE = "kp_field"
SPLITS = {"train": 0.70, "val": 0.15, "test": 0.15}
HASH_SIDE = 16           # the picture fingerprint has 16 x 16 = 256 bits
NEAR_DUPLICATE_BITS = 24  # this many different bits, or fewer, means "the same photo"


# --- 1. Check the manifest ---

def check_manifest(rows):
    """Return a list of problems in simple words. An empty list means it is fine."""
    if not rows:
        return ["the manifest is empty"]
    missing = [c for c in COLUMNS if c not in rows[0]]
    if missing:
        return [f"missing columns: {', '.join(missing)}"]
    problems, seen = [], set()
    for line, row in enumerate(rows, start=2):  # line 1 is the header
        for column in COLUMNS:
            row[column] = (row[column] or "").strip()
        if row["path"] in seen:
            problems.append(f"line {line}: {row['path']} is listed twice")
        seen.add(row["path"])
        if not re.fullmatch(r"[a-z]+", row["crop"]):
            problems.append(f"line {line}: crop must be one small-letter word, or 'other'")
        elif row["label"] != UNKNOWN and not re.fullmatch(rf"{row['crop']}_[a-z_]+", row["label"]):
            problems.append(f"line {line}: label must be 'unknown' or start with '{row['crop']}_'")
        elif row["crop"] == "other" and row["label"] != UNKNOWN:
            problems.append(f"line {line}: crop 'other' must have the label 'unknown'")
        if row["setting"] not in ("lab", "field"):
            problems.append(f"line {line}: setting must be lab or field")
        if row["setting"] == "field" and not row["location_id"]:
            problems.append(f"line {line}: a field photo needs a location_id")
        if row["source"] == KP_SOURCE and row["setting"] != "field":
            problems.append(f"line {line}: source {KP_SOURCE} is only for field photos")
        if not row["location_id"] and not row["plant_id"]:
            problems.append(f"line {line}: needs a location_id or a plant_id")
    return problems


# --- 2. Remove bad photos and duplicates ---

def fingerprints(gray):
    """Fingerprint of the photo in all 8 turned and mirrored versions.

    Public datasets often contain turned copies of one photo. We must find those too.
    """
    result = []
    for picture in (gray, cv2.flip(gray, 1)):
        for _ in range(4):
            small = cv2.resize(picture, (HASH_SIDE + 1, HASH_SIDE), interpolation=cv2.INTER_AREA)
            bits = small[:, 1:] > small[:, :-1]  # is each point brighter than its neighbour?
            result.append(np.packbits(bits).view(np.uint64))
            picture = cv2.rotate(picture, cv2.ROTATE_90_CLOCKWISE)
    return np.array(result)


def clean_photos(rows, image_root):
    """Return (kept rows, removed rows). Every removed row has a "reason"."""
    kept, removed, by_file = [], [], {}
    hashes = np.zeros((len(rows), 4), dtype=np.uint64)
    conflicts = set()  # kept photos that have a copy with another label

    for row in rows:
        try:
            data = (Path(image_root) / row["path"]).read_bytes()
        except OSError:
            removed.append({**row, "reason": "file_not_found"})
            continue
        # The same check as in the app: damaged, too small, too dark, too bright or blurry.
        check = check_image(data)
        if not check.ok:
            removed.append({**row, "reason": check.reason})
            continue

        file_id = hashlib.sha256(data).digest()
        gray = cv2.cvtColor(np.asarray(check.image), cv2.COLOR_RGB2GRAY)
        versions = fingerprints(gray)
        twin, reason = by_file.get(file_id), "exact_duplicate"
        if twin is None and kept:
            known = hashes[:len(kept)]
            distance = np.bitwise_count(known[None] ^ versions[:, None]).sum(axis=2).min(axis=0)
            if distance.min() <= NEAR_DUPLICATE_BITS:
                twin, reason = int(distance.argmin()), "near_duplicate"
        if twin is not None:
            if kept[twin]["label"] != row["label"]:
                reason = "same_photo_different_label"
                conflicts.add(twin)
            removed.append({**row, "reason": reason, "same_as": kept[twin]["path"]})
            continue
        by_file[file_id] = len(kept)
        hashes[len(kept)] = versions[0]
        kept.append(row)

    # We cannot know which label is right, so the first copy must go as well.
    removed += [{**kept[i], "reason": "same_photo_different_label"} for i in sorted(conflicts)]
    return [row for i, row in enumerate(kept) if i not in conflicts], removed


# --- 3. Split by farm and plant ---

def add_groups(rows):
    """Photos that share a location OR a plant get the same group number."""
    parent = {}

    def find(key):
        parent.setdefault(key, key)
        while parent[key] != key:
            key = parent[key]
        return key

    def keys(row):
        return [(c, row[c].lower()) for c in ("location_id", "plant_id") if row[c]]

    for row in rows:
        names = [find(key) for key in keys(row)]
        for name in names[1:]:
            parent[name] = names[0]
    numbers = {}
    for row in rows:
        row["group"] = numbers.setdefault(find(keys(row)[0]), len(numbers))
    return rows


def split_groups(rows, seed):
    """Give every row a "split". A whole group always goes to one place."""
    groups = defaultdict(list)
    for row in rows:
        groups[row["group"]].append(row)
    kind = lambda row: (row["label"], row["setting"], row["source"] == KP_SOURCE)
    totals = Counter(kind(row) for row in rows)
    filled = {name: Counter() for name in SPLITS}

    order = sorted(groups)
    random.Random(seed).shuffle(order)
    order.sort(key=lambda g: -len(groups[g]))  # biggest farms first, small ones fill the gaps
    for group in order:
        counts = Counter(kind(row) for row in groups[group])

        def need(name):
            """How empty is this set for the kinds of photo in this group?"""
            return sum(n * (1 - filled[name][k] / (SPLITS[name] * totals[k]))
                       for k, n in counts.items())
        best = max(SPLITS, key=need)
        filled[best].update(counts)
        for row in groups[group]:
            row["split"] = best if best != "test" else test_name(row)
    return rows


def test_name(row):
    """Three separate test sets. Only test_field_kp tells us about farms in KP."""
    if row["setting"] == "lab":
        return "test_lab"
    return "test_field_kp" if row["source"] == KP_SOURCE else "test_field_other"


# --- 4. Refuse classes that are too small ---

def small_classes(rows, min_photos, min_groups):
    """Return {label: reason} for classes that cannot be trained and tested."""
    photos = Counter(row["label"] for row in rows)
    groups = defaultdict(set)
    for row in rows:
        groups[row["label"]].add(row["group"])
    return {
        label: f"{photos[label]} photos from {len(groups[label])} farms/plants "
               f"(needs {min_photos} photos and {min_groups} farms/plants)"
        for label in sorted(photos)
        if photos[label] < min_photos or len(groups[label]) < min_groups
    }


def class_problems(rows):
    """Every crop needs "healthy" photos, and the model needs "unknown" photos."""
    labels = {row["label"] for row in rows}
    crops = {row["crop"] for row in rows if row["label"] != UNKNOWN}
    problems = [] if UNKNOWN in labels else ["there are no 'unknown' photos"]
    problems += [f"{crop}: there are no '{crop}_healthy' photos" for crop in sorted(crops)
                 if f"{crop}_healthy" not in labels]
    for split in ("train", "val"):
        have = {row["label"] for row in rows if row.get("split") == split}
        if missing := sorted(labels - have):
            problems.append(f"no photos in {split} for: {', '.join(missing)}. "
                            "Collect photos from more farms.")
    return problems


def main():
    parser = argparse.ArgumentParser(description="Clean and split the photos")
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--images", type=Path, required=True, help="folder with the photos")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--min-photos", type=int, default=100)
    parser.add_argument("--min-groups", type=int, default=5)
    parser.add_argument("--drop-small", action="store_true",
                        help="use the photos of classes that are too small as 'unknown'")
    args = parser.parse_args()

    rows = read_csv(args.manifest)
    if problems := check_manifest(rows):
        raise SystemExit("Fix the manifest first:\n  " + "\n  ".join(problems[:20]))

    rows, removed = clean_photos(rows, args.images)
    rows = add_groups(rows)
    small = small_classes(rows, args.min_photos, args.min_groups)
    if small:
        print("These classes are TOO SMALL:")
        for label, reason in small.items():
            print(f"  {label}: {reason}")
        if not args.drop_small:
            raise SystemExit("Stopped. Collect more photos, or add --drop-small to use them as "
                             "'unknown'. The model will then NOT know these diseases.")
        # They stay in the data: the model must learn, and be tested on, saying "I do not know".
        for row in rows:
            if row["label"] in small:
                row["label"] = UNKNOWN
    rows = split_groups(rows, args.seed)
    if problems := class_problems(rows):
        raise SystemExit("Stopped:\n  " + "\n  ".join(problems))

    counts = defaultdict(Counter)
    for row in rows:
        counts[row["label"]][row["split"]] += 1
    known_ids = {record["id"] for record in knowledge.load_diseases()}
    report = {
        "seed": args.seed,
        "manifest_sha256": file_sha256(args.manifest),
        "photos_kept": len(rows),
        "removed": dict(Counter(row["reason"] for row in removed)),
        "too_small_so_used_as_unknown": small,
        "labels_without_a_record_in_diseases_json": sorted(set(counts) - known_ids - {UNKNOWN}),
        "photos_per_class": {label: dict(c) for label, c in sorted(counts.items())},
    }
    args.out.mkdir(parents=True, exist_ok=True)
    write_csv(args.out / "splits.csv", rows, (*COLUMNS, "group", "split"))
    write_csv(args.out / "removed.csv", removed, (*COLUMNS, "reason", "same_as"))
    write_json(args.out / "prepare_report.json", report)

    names = ("train", "val", "test_lab", "test_field_other", "test_field_kp")
    print(f"{'class':32}" + "".join(f"{name:>18}" for name in names))
    for label, c in sorted(counts.items()):
        print(f"{label:32}" + "".join(f"{c[name]:>18}" for name in names))
    print(f"Removed photos: {report['removed'] or 'none'}")
    if report["labels_without_a_record_in_diseases_json"]:
        print("WARNING, not in data/diseases.json yet:",
              ", ".join(report["labels_without_a_record_in_diseases_json"]))
    if not any(row["split"] == "test_field_kp" for row in rows):
        print("WARNING: no KP field photos in the test set. No crop can be released without them.")
    print(f"Saved to {args.out}")


if __name__ == "__main__":
    main()
