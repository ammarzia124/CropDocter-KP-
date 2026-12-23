import copy

import pytest
import yaml

from training import release_check
from training.common import file_sha256, read_json, write_json

LABELS = ("tomato_early_blight", "tomato_healthy")


@pytest.fixture
def rules():
    """The real rules file, with tomato approved for model "m-1"."""
    data = yaml.safe_load(release_check.RULES_FILE.read_text(encoding="utf-8"))
    data["crops"]["tomato"].update(approved=True, approved_by_owner="A",
                                   approved_by_agronomist="B", approved_model="m-1")
    return data


@pytest.fixture
def report():
    good = {"photos": 60, "places": 6, "precision": 0.9, "recall": 0.9, "f1": 0.9}
    crop = {"shown_correct": 0.95, "shown_share": 0.7, "unknown_photos": 60, "unknown_refused": 0.9}
    result = {"per_class": {c: dict(good) for c in LABELS}, "per_crop": {"tomato": crop}}
    return {"classes": [*LABELS, "unknown"], "test_sets": {"test_field_kp": result}}


def check(rules, report):
    return release_check.check_crop("tomato", rules, report, "m-1")


def test_good_and_approved_crop_passes(rules, report):
    assert check(rules, report) == []


def test_nothing_is_approved_in_the_file_we_ship():
    data = yaml.safe_load(release_check.RULES_FILE.read_text(encoding="utf-8"))
    assert len(data["crops"]) == 8
    for crop in data["crops"].values():
        assert crop["approved"] is False
        assert set(crop["minimums"]) == set(release_check.MINIMUMS)


@pytest.mark.parametrize("change", [
    {"approved": False}, {"approved": "true"}, {"approved_by_agronomist": " "},
    {"approved_by_owner": None}, {"approved_model": "older-model"}, {"minimums": {}},
])
def test_missing_approval_is_refused(rules, report, change):
    rules["crops"]["tomato"].update(change)
    assert check(rules, report)


@pytest.mark.parametrize("name, value", [
    ("photos", 49), ("places", 4), ("precision", 0.79), ("recall", 0.79), ("recall", None)])
def test_one_weak_class_is_enough_to_refuse(rules, report, name, value):
    report["test_sets"]["test_field_kp"]["per_class"]["tomato_early_blight"][name] = value
    assert len(check(rules, report)) == 1


@pytest.mark.parametrize("name, value", [
    ("shown_correct", 0.89), ("shown_share", 0.1), ("unknown_photos", 3), ("unknown_refused", None)])
def test_weak_crop_result_is_refused(rules, report, name, value):
    report["test_sets"]["test_field_kp"]["per_crop"]["tomato"][name] = value
    assert len(check(rules, report)) == 1


def test_lab_results_alone_are_never_enough(rules, report):
    report["test_sets"] = {"test_lab": report["test_sets"]["test_field_kp"]}
    assert check(rules, report) == ["not tested on KP field photos"]


def test_class_without_disease_record_is_refused(rules, report):
    report["classes"].append("tomato_new_disease")
    report["test_sets"]["test_field_kp"]["per_class"]["tomato_new_disease"] = copy.deepcopy(
        report["test_sets"]["test_field_kp"]["per_class"]["tomato_healthy"])
    assert "no record" in check(rules, report)[0]


def run_script(tmp_path, monkeypatch, rules, report, checkpoint="same"):
    (tmp_path / "model.onnx").write_bytes(b"model")
    calibration = {"temperature": 1.2, "threshold": 0.8}
    write_json(tmp_path / "report.json",
               {**report, "checkpoint_sha256": "same", "calibration": calibration})
    write_json(tmp_path / "model.json", {
        "version": "m-1", "classes": report["classes"], "checkpoint_sha256": checkpoint,
        "onnx_sha256": file_sha256(tmp_path / "model.onnx"), **calibration})
    (tmp_path / "rules.yaml").write_text(yaml.safe_dump(rules), encoding="utf-8")
    monkeypatch.setattr("sys.argv", ["x", "--run", str(tmp_path), "--model", str(tmp_path),
                                     "--rules", str(tmp_path / "rules.yaml")])
    with pytest.raises(SystemExit) as stop:
        release_check.main()
    return stop.value.code


def test_script_writes_the_release_file(tmp_path, monkeypatch, rules, report):
    assert run_script(tmp_path, monkeypatch, rules, report) == 0
    assert read_json(tmp_path / "release.json")["released_crops"] == ["tomato"]
    # Taking the approval back switches the crop off again.
    rules["crops"]["tomato"]["approved"] = False
    assert run_script(tmp_path, monkeypatch, rules, report) == 1
    assert read_json(tmp_path / "release.json")["released_crops"] == []


def test_report_of_another_model_is_refused_and_switches_off(tmp_path, monkeypatch, rules, report):
    write_json(tmp_path / "release.json", {"released_crops": ["tomato"]})
    assert "not the same model" in run_script(tmp_path, monkeypatch, rules, report, "other")
    assert not (tmp_path / "release.json").exists()
