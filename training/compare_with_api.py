"""Step 5: compare our model with the vision API on the same KP field test photos.

python -m training.compare_with_api --run training/runs/first --model training/exports/first --limit 50

This only shows how many calls it would make. EVERY CALL CAN COST MONEY and sends a photo to the
API company. Add --yes to really start. Answers are saved one by one, so you never pay twice for
the same photo.
"""
import argparse
import json
import random
from collections import Counter
from pathlib import Path

import yaml

from core import config, diagnosis
from core.image_checks import check_image
from training.common import UNKNOWN, file_sha256, read_csv, read_json, write_json
from training.local_model import LocalModel


def judge(result, label):
    """Compare a Diagnosis with the agronomist's label."""
    if result["status"] == "error":
        return "error"
    if result["status"] not in ("strong_match", "likely"):
        return "no_answer"
    return "right" if result["disease_id"] == label else "wrong"


def summary(pairs):
    """pairs = list of (result, label)."""
    counts = Counter(judge(result, label) for result, label in pairs)
    shown = counts["right"] + counts["wrong"]
    return {
        "photos": len(pairs), "right": counts["right"], "wrong": counts["wrong"],
        "no_answer": counts["no_answer"], "errors": counts["error"],
        "shown_correct": round(counts["right"] / shown, 4) if shown else None,
    }


def main():
    parser = argparse.ArgumentParser(description="Compare our model with the vision API")
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--limit", type=int, required=True, help="most photos to send to the API")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--yes", action="store_true", help="yes, I accept the cost")
    args = parser.parse_args()
    if args.limit < 1:
        raise SystemExit("--limit must be 1 or more")

    if read_json(args.model / "model.json")["checkpoint_sha256"] != file_sha256(args.run / "best.pt"):
        raise SystemExit("The exported model does not come from this run.")

    settings = yaml.safe_load((args.run / "config.yaml").read_text(encoding="utf-8"))
    rows = [r for r in read_csv(settings["splits"])
            if r["split"] == "test_field_kp" and r["crop"] in config.CROPS]
    if not rows:
        raise SystemExit("There are no KP field test photos for the crops in the app.")
    random.Random(args.seed).shuffle(rows)
    rows = rows[:args.limit]

    # One file per API model. Each line is one saved answer.
    api_model = config.model_name() or "no-model"
    saved_file = args.run / f"api_answers_{api_model.replace('/', '_')}.jsonl"
    saved = {}
    if saved_file.exists():
        for line in saved_file.read_text(encoding="utf-8").splitlines():
            answer = json.loads(line)
            saved[answer["path"], answer["crop"]] = answer["result"]
    new = [r for r in rows if (r["path"], r["crop"]) not in saved]
    print(f"{len(rows)} photos, {len(new)} new API calls "
          f"(up to {2 * len(new)}, because a bad answer is tried once more).")
    if new and not args.yes:
        raise SystemExit("Nothing was sent. Each call can cost money. Add --yes to start.")
    if new and config.demo_mode():
        raise SystemExit("DEMO_MODE is on. That gives made-up answers. Turn it off in .env.")
    if new and not (config.api_key() and config.model_name()):
        raise SystemExit("Set VISION_API_KEY and VISION_MODEL in .env first.")

    model = LocalModel(args.model)
    ours, api = [], []
    for row in rows:
        check = check_image((Path(settings["images"]) / row["path"]).read_bytes())
        key = (row["path"], row["crop"])
        if key not in saved:
            result = vars(diagnosis.diagnose(check.image, row["crop"]))
            if result["status"] == "error":
                if result["error"] in ("api_key", "setup"):
                    raise SystemExit(f"The API settings are wrong ({result['error']}). Stopped.")
            else:  # errors are not saved, so they are tried again next time
                with saved_file.open("a", encoding="utf-8") as f:
                    f.write(json.dumps({"path": row["path"], "crop": row["crop"],
                                        "result": result}, ensure_ascii=False) + "\n")
            saved[key] = result
        # A photo that the API could not answer is left out for both, so the test stays fair.
        api.append((saved[key], row["label"]))
        ours.append((vars(model.diagnose_unreleased(check.image, row["crop"])), row["label"]))

    both = [i for i in range(len(rows)) if judge(*api[i]) != "error" and judge(*ours[i]) != "error"]
    result = {
        "test_set": "test_field_kp", "photos_asked": len(rows), "photos_compared": len(both),
        "unknown_photos": sum(rows[i]["label"] == UNKNOWN for i in both),
        "our_model": {"version": model.version, **summary([ours[i] for i in both])},
        "vision_api": {"model": api_model, **summary([api[i] for i in both])},
        "api_errors": sum(judge(*a) == "error" for a in api),
        "note": "Small numbers of photos can change a lot by chance. For an 'unknown' photo, "
                "'no_answer' is the good result.",
    }
    write_json(args.run / "comparison.json", result)
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
