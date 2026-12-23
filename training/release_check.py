"""Step 6: decide which crops may be switched on.

python -m training.release_check --run training/runs/first --model training/exports/first

Writes release.json into the model folder. local_model.py answers only for the crops listed there.
A crop is refused when a minimum is missed, when something was not measured, or when the owner and
the agronomist have not approved it in release_rules.yaml.
"""
import argparse
from pathlib import Path

import yaml

from core import knowledge
from training.common import UNKNOWN, class_crop, file_sha256, read_json, write_json

RULES_FILE = Path(__file__).with_name("release_rules.yaml")
MINIMUMS = ("photos_per_class", "places_per_class", "precision", "recall", "shown_correct",
            "shown_share", "unknown_photos", "unknown_refused")


def check_crop(crop, rules, report, version):
    """Return the reasons to refuse this crop. An empty list means it may be released."""
    rule = (rules.get("crops") or {}).get(crop)
    if not rule:
        return ["not in release_rules.yaml"]
    reasons = []

    # "is True" is deliberate: a typo such as approved: "false" must not switch a crop on.
    names = [str(rule.get(k) or "").strip() for k in ("approved_by_owner", "approved_by_agronomist")]
    if rule.get("approved") is not True or not all(names):
        reasons.append("not approved by both the owner and the agronomist")
    elif rule.get("approved_model") != version:
        reasons.append(f"the approval is for model '{rule.get('approved_model')}', not '{version}'")

    minimum = rule.get("minimums") or {}
    if missing := [m for m in MINIMUMS if not is_number(minimum.get(m))]:
        return reasons + [f"release_rules.yaml has no number for: {', '.join(missing)}"]

    labels = [c for c in report["classes"] if class_crop(c) == crop]
    if not labels:
        return reasons + ["the model does not know this crop"]
    if f"{crop}_healthy" not in labels:
        reasons.append("the model has no healthy class for this crop")
    if no_record := [c for c in labels if knowledge.get_disease(c) is None]:
        reasons.append(f"no record in data/diseases.json for: {', '.join(no_record)}")

    result = report["test_sets"].get("test_field_kp")
    if not result:
        return reasons + ["not tested on KP field photos"]

    def need(name, value, rule_name):
        if value is None or value < minimum[rule_name]:
            shown = "not measured" if value is None else value
            reasons.append(f"{name}: {shown}, needs {minimum[rule_name]}")

    for label in labels:
        scores = result["per_class"][label]
        need(f"{label} photos", scores["photos"], "photos_per_class")
        need(f"{label} farms", scores["places"], "places_per_class")
        need(f"{label} precision", scores["precision"], "precision")
        need(f"{label} recall", scores["recall"], "recall")
    for name in ("shown_correct", "shown_share", "unknown_photos", "unknown_refused"):
        need(name, result["per_crop"][crop][name], name)
    return reasons


def is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def diseases_not_known(crop, classes):
    """Diseases that are in the app, but that this model has never seen."""
    ids = [d["id"] for d in knowledge.get_diseases_for_crop(crop)]
    return [i for i in ids if i not in classes]


def main():
    parser = argparse.ArgumentParser(description="Decide which crops may be switched on")
    parser.add_argument("--run", type=Path, required=True, help="folder with report.json")
    parser.add_argument("--model", type=Path, required=True, help="folder with model.json")
    parser.add_argument("--rules", type=Path, default=RULES_FILE)
    args = parser.parse_args()

    # Switch everything off first. If this script stops halfway, nothing stays on by mistake.
    (args.model / "release.json").unlink(missing_ok=True)
    report, model = read_json(args.run / "report.json"), read_json(args.model / "model.json")
    rules = yaml.safe_load(args.rules.read_text(encoding="utf-8"))
    if report["checkpoint_sha256"] != model["checkpoint_sha256"]:
        raise SystemExit("The report and the exported model are not the same model.")
    if any(report["calibration"][k] != model[k] for k in ("temperature", "threshold")):
        raise SystemExit("The confidence settings changed after the export. Export again.")
    if file_sha256(args.model / "model.onnx") != model["onnx_sha256"]:
        raise SystemExit("model.onnx was changed after the export.")

    released, refused = [], {}
    for crop in sorted({class_crop(c) for c in model["classes"] if c != UNKNOWN}):
        reasons = check_crop(crop, rules, report, model["version"])
        if reasons:
            refused[crop] = reasons
            print(f"REFUSED  {crop}")
            print("".join(f"           - {reason}\n" for reason in reasons), end="")
        else:
            released.append(crop)
            print(f"RELEASED {crop}")
        if gaps := diseases_not_known(crop, model["classes"]):
            print(f"           note: the model has never seen {', '.join(gaps)}")
    write_json(args.model / "release.json", {
        "version": model["version"], "onnx_sha256": model["onnx_sha256"],
        "released_crops": released, "refused_crops": refused,
    })
    raise SystemExit(0 if released else 1)


if __name__ == "__main__":
    main()
