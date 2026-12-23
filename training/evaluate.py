"""Step 3: test the model and write an honest report.

python -m training.evaluate --run training/runs/first

Saves in the run folder: calibration.json, report.json and report.md
- The confidence is corrected, and the "uncertain" limit is chosen, on VALIDATION photos only.
- Lab photos, field photos from other places and KP field photos are reported separately.
"""
import argparse
from collections import defaultdict
from pathlib import Path

import numpy as np
import torch
from torch.utils.data import DataLoader

from core import config as app_config
from training.common import UNKNOWN, class_crop, decide, file_sha256, read_csv, read_json, softmax
from training.common import write_json
from training.train import Photos, build_model, predict

TEST_SETS = {
    "test_lab": "Lab photos (plain background)",
    "test_field_other": "Field photos from other places",
    "test_field_kp": "Field photos from KP",
}
NEVER = 1.01  # a limit that no confidence can reach: every answer becomes "uncertain"


# --- Calibration (validation photos only) ---

def nll(logits, truth, temperature):
    """How surprised the model is by the right answers. Lower is better."""
    probs = softmax(logits, temperature)[np.arange(len(truth)), truth]
    return float(-np.log(np.clip(probs, 1e-12, 1)).mean())


def find_temperature(logits, truth):
    """Try many temperatures from 0.05 to 20 and keep the best one."""
    options = np.geomspace(0.05, 20, 600)
    return float(min(options, key=lambda t: nll(logits, truth, t)))


def calibration_error(probs, truth, bins=10):
    """Average gap between "how sure" and "how often right". 0 is perfect."""
    sure, right = probs.max(axis=1), probs.argmax(axis=1) == truth
    box = np.minimum((sure * bins).astype(int), bins - 1)
    return float(sum((box == b).mean() * abs(sure[box == b].mean() - right[box == b].mean())
                     for b in range(bins) if (box == b).any()))


def find_threshold(probs, truth, classes, target, min_photos):
    """The lowest limit where at least `target` of the disease answers are right.

    It is never below the app's own limit. If no limit is good enough we return NEVER.
    """
    guess, sure = probs.argmax(axis=1), probs.max(axis=1)
    is_answer = np.array([classes[g] != UNKNOWN for g in guess], dtype=bool)
    for limit in np.arange(app_config.CONFIDENCE_LIKELY, 0.991, 0.01):
        shown = is_answer & (sure >= limit)
        if shown.sum() < min_photos:
            break
        if (guess[shown] == truth[shown]).mean() >= target:
            return round(float(limit), 2)
    return NEVER


# --- Scores ---

def divide(a, b):
    return round(a / b, 4) if b else None  # None = cannot be measured


def class_scores(truth, guess, classes, rows):
    """Precision, recall and F1 for each class, with the number of photos and places."""
    result = {}
    for c, label in enumerate(classes):
        mine = truth == c
        hits = int((mine & (guess == c)).sum())
        photos, answers = int(mine.sum()), int((guess == c).sum())
        result[label] = {
            "photos": photos,
            "places": len({row["group"] for row, m in zip(rows, mine) if m}),
            "precision": divide(hits, answers) if photos else None,
            "recall": divide(hits, photos),
            "f1": divide(2 * hits, photos + answers) if photos else None,
        }
    return result


def farmer_scores(probs, truth, classes, rows, threshold):
    """What happens in the app: how often do we show an answer, and is it right?"""
    result = {}
    for crop in sorted({class_crop(label) for label in classes} - {""}):
        photos = shown = right = strange = strange_shown = 0
        for p, t, row in zip(probs, truth, rows):
            is_strange = classes[t] == UNKNOWN and row["crop"] in (crop, "other")
            if row["crop"] != crop and not is_strange:
                continue
            outcome, label, _ = decide(p, classes, crop, threshold)
            if is_strange:  # the right behaviour is to show no disease
                strange += 1
                strange_shown += outcome == "shown"
            if row["crop"] == crop:
                photos += 1
                shown += outcome == "shown"
                right += outcome == "shown" and label == classes[t]
        result[crop] = {
            "photos": photos, "answers_shown": shown, "shown_share": divide(shown, photos),
            "shown_correct": divide(right, shown), "unknown_photos": strange,
            "unknown_refused": divide(strange - strange_shown, strange),
        }
    return result


def score_set(logits, truth, rows, classes, temperature, threshold):
    probs = softmax(logits, temperature)
    guess = probs.argmax(axis=1)
    matrix = np.zeros((len(classes), len(classes)), dtype=int)
    np.add.at(matrix, (truth, guess), 1)
    return {
        "photos": len(rows),
        "calibration_error": round(calibration_error(probs, truth), 4),
        "per_class": class_scores(truth, guess, classes, rows),
        "confusion_matrix": matrix.tolist(),  # line = true class, column = model's answer
        "per_crop": farmer_scores(probs, truth, classes, rows, threshold),
    }


# --- Report ---

def percent(value):
    return "not measured" if value is None else f"{value:.0%}"


def write_markdown(path, report):
    classes, calibration = report["classes"], report["calibration"]
    out = [
        "# Test report", "",
        f"Model: `{report['model']}`, checkpoint `{report['checkpoint_sha256'][:12]}`", "",
        "These numbers describe only the photos listed here. They do not promise the same result "
        "on other farms, phones or seasons. Results from few photos can change a lot by chance.", "",
        "## Confidence and the uncertain limit", "",
        f"Chosen on {calibration['photos']} validation photos ({calibration['photos_from']}), "
        "not on test photos.", "",
        f"- Temperature: {calibration['temperature']:.2f}",
        f"- Gap between confidence and truth: {calibration['error_before']:.3f} before, "
        f"{calibration['error_after']:.3f} after (0 is perfect)",
    ]
    if calibration["threshold"] >= NEVER:
        out.append(f"- **No limit reached the goal of {calibration['target']:.0%} right answers, or there "
                   "were too few validation photos to prove it. "
                   "The model will always say \"uncertain\". It is not ready.**")
    else:
        out.append(f"- Below {calibration['threshold']:.2f} the app says \"uncertain\"")
    if calibration["photos_from"] != "field photos":
        out.append("- **Warning: there were too few field photos in the validation set. The limit "
                   "may be wrong in real fields.**")

    for name, title in TEST_SETS.items():
        out += ["", f"## {title}", ""]
        result = report["test_sets"].get(name)
        if not result:
            out.append("**NOT MEASURED. There are no photos in this set.**")
            continue
        out += [f"{result['photos']} photos. Confidence gap: {result['calibration_error']:.3f}", "",
                "| Class | Photos | Farms/plants | Precision | Recall | F1 |",
                "|---|---|---|---|---|---|"]
        for label, s in result["per_class"].items():
            few = " (few photos)" if 0 < s["photos"] < 50 else ""
            out.append(f"| {label} | {s['photos']}{few} | {s['places']} | {percent(s['precision'])} "
                       f"| {percent(s['recall'])} | {percent(s['f1'])} |")
        out += ["", "What the farmer would see:", "",
                "| Crop | Photos | Answer shown | Shown answer was right | Unknown photos | "
                "Unknown photos refused |", "|---|---|---|---|---|---|"]
        for crop, s in result["per_crop"].items():
            out.append(f"| {crop} | {s['photos']} | {percent(s['shown_share'])} | "
                       f"{percent(s['shown_correct'])} | {s['unknown_photos']} | "
                       f"{percent(s['unknown_refused'])} |")
        out += ["", "Confusion matrix (line = true class, column = model's answer):", "",
                "| | " + " | ".join(f"{i + 1}" for i in range(len(classes))) + " |",
                "|---" * (len(classes) + 1) + "|"]
        out += [f"| {i + 1} {label} | " + " | ".join(map(str, result["confusion_matrix"][i])) + " |"
                for i, label in enumerate(classes)]
    path.write_text("\n".join(out) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="Test the model and write a report")
    parser.add_argument("--run", type=Path, required=True, help="the run folder from train.py")
    parser.add_argument("--target", type=float, default=0.90,
                        help="goal for right answers when choosing the uncertain limit")
    parser.add_argument("--min-photos", type=int, default=50,
                        help="photos needed to trust the uncertain limit")
    args = parser.parse_args()

    device = "cuda" if torch.cuda.is_available() else "cpu"
    saved = torch.load(args.run / "best.pt", map_location=device, weights_only=True)
    classes, config = saved["classes"], saved["config"]
    model = build_model(config["model"], len(classes), pretrained=False).to(device)
    model.load_state_dict(saved["model"])
    if read_json(args.run / "info.json")["splits_sha256"] != file_sha256(config["splits"]):
        raise SystemExit("splits.csv changed after training. Test photos may have been used for "
                         "training. Train again in a new run_dir.")

    by_split = defaultdict(list)
    for row in read_csv(config["splits"]):
        by_split[row["split"]].append(row)

    def run(rows):
        photos = Photos(rows, classes, config["images"], config["image_size"])
        return predict(model, DataLoader(photos, config["batch_size"],
                                         num_workers=config["workers"]), device)

    field_rows = [r for r in by_split["val"] if r["setting"] == "field"]
    use_field = len(field_rows) >= 2 * args.min_photos
    val_rows = field_rows if use_field else by_split["val"]
    logits, truth = run(val_rows)
    temperature = find_temperature(logits, truth)
    probs = softmax(logits, temperature)
    calibration = {
        "temperature": temperature,
        "threshold": find_threshold(probs, truth, classes, args.target, args.min_photos),
        "target": args.target,
        "photos": len(val_rows),
        "photos_from": "field photos" if use_field else "lab and field photos mixed",
        "error_before": calibration_error(softmax(logits), truth),
        "error_after": calibration_error(probs, truth),
    }
    report = {
        "model": config["model"],
        "checkpoint_sha256": file_sha256(args.run / "best.pt"),
        "classes": classes,
        "calibration": calibration,
        "test_sets": {},
    }
    for name in TEST_SETS:
        if rows := by_split[name]:
            logits, truth = run(rows)
            report["test_sets"][name] = score_set(
                logits, truth, rows, classes, temperature, calibration["threshold"])
    write_json(args.run / "calibration.json",
               {**calibration, "checkpoint_sha256": report["checkpoint_sha256"]})
    write_json(args.run / "report.json", report)
    write_markdown(args.run / "report.md", report)
    print(f"Saved {args.run / 'report.md'} and report.json")


if __name__ == "__main__":
    main()
