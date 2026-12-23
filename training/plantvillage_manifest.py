"""Write a manifest for the public PlantVillage photos, so you can start practising.

git clone https://github.com/spMohanty/PlantVillage-Dataset plantvillage
python -m training.plantvillage_manifest --repo plantvillage --out manifest.csv --crops tomato potato

These are LAB photos: single leaves on a plain background. They are not enough to release a crop.
"""
import argparse
import random
from pathlib import Path

from training.common import UNKNOWN, read_json, write_csv
from training.prepare_data import COLUMNS

CROPS = {"Tomato": "tomato", "Potato": "potato", "Corn_(maize)": "maize", "Peach": "peach",
         "Orange": "citrus"}
# Only the classes that match our disease list. Everything else is "unknown".
LABELS = {
    "Tomato___Early_blight": "tomato_early_blight",
    "Tomato___Late_blight": "tomato_late_blight",
    "Tomato___Septoria_leaf_spot": "tomato_septoria_leaf_spot",
    "Tomato___Bacterial_spot": "tomato_bacterial_spot",
    "Tomato___Tomato_Yellow_Leaf_Curl_Virus": "tomato_leaf_curl_virus",
    "Tomato___healthy": "tomato_healthy",
    "Potato___Early_blight": "potato_early_blight",
    "Potato___Late_blight": "potato_late_blight",
    "Potato___healthy": "potato_healthy",
    "Corn_(maize)___Northern_Leaf_Blight": "maize_northern_leaf_blight",
    "Corn_(maize)___Common_rust_": "maize_common_rust",
    "Corn_(maize)___Cercospora_leaf_spot Gray_leaf_spot": "maize_gray_leaf_spot",
    "Corn_(maize)___healthy": "maize_healthy",
    "Orange___Haunglongbing_(Citrus_greening)": "citrus_greening",
    "Peach___healthy": "peach_healthy",
}


def main():
    parser = argparse.ArgumentParser(description="Make a manifest for PlantVillage")
    parser.add_argument("--repo", type=Path, required=True, help="the PlantVillage folder")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--crops", nargs="+", default=["tomato", "potato"],
                        choices=sorted(CROPS.values()))
    parser.add_argument("--limit", type=int, default=0,
                        help="most photos per disease folder, for a quicker practice run")
    args = parser.parse_args()

    color = args.repo / "raw" / "color"
    leaf_map = read_json(args.repo / "leaf_grouping" / "leaf-map.json")
    photos = []
    for folder in sorted(color.iterdir()):
        files = sorted(folder.iterdir())
        if args.limit and len(files) > args.limit:
            files = random.Random(42).sample(files, args.limit)
        photos += files

    rows, no_leaf = [], 0
    for photo in photos:
        folder = photo.parent.name
        crop = CROPS.get(folder.split("___")[0], "other")
        if crop not in args.crops:
            crop = "other"
        label = LABELS.get(folder, UNKNOWN) if crop != "other" else UNKNOWN
        # The dataset's own list says which photos show the same leaf.
        name = photo.stem.split("___")[-1].strip().lower()
        leaf = next((x.split(":::")[1] for x in leaf_map.get(name, [])
                     if x.split(":::")[0] == folder), None)
        if leaf is None:
            no_leaf += 1
        rows.append({
            "path": photo.relative_to(color).as_posix(), "crop": crop, "label": label,
            "source": "plantvillage", "location_id": "", "setting": "lab",
            "plant_id": f"pv-{folder}-{leaf or name}",
        })
    if not rows:
        raise SystemExit(f"No photos found in {color}")
    write_csv(args.out, rows, COLUMNS)
    print(f"{len(rows)} photos written to {args.out}")
    print(f"{no_leaf} of them are not in the dataset's leaf list, so each counts as its own leaf. "
          "A few photos of one leaf may therefore still be in two sets.")


if __name__ == "__main__":
    main()
