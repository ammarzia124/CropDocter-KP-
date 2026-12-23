import numpy as np
import onnx
import pytest
from onnx import TensorProto, helper

from core.diagnosis import Diagnosis
from training.common import file_sha256, write_json
from training.local_model import LocalModel

CLASSES = ["potato_healthy", "potato_late_blight", "tomato_early_blight", "tomato_healthy",
           "tomato_late_blight", "unknown"]


@pytest.fixture
def make_model(tmp_path):
    """Build a tiny ONNX model that always gives the probabilities we choose."""
    def _make(probs=None, released=("tomato",), threshold=0.75, release=True, classes=CLASSES):
        probs = {"tomato_early_blight": 0.95} if probs is None else probs
        rest = (1 - sum(probs.values())) / (len(classes) - len(probs))
        scores = np.log([probs.get(c, max(rest, 1e-9)) for c in classes]).astype(np.float32)
        graph = helper.make_graph(
            [helper.make_node("ReduceSum", ["image"], ["sum"], keepdims=0),
             helper.make_node("Mul", ["sum", "zero"], ["nothing"]),
             helper.make_node("Add", ["fixed", "nothing"], ["scores"])],
            "test",
            [helper.make_tensor_value_info("image", TensorProto.FLOAT, [1, 3, 32, 32])],
            [helper.make_tensor_value_info("scores", TensorProto.FLOAT, [1, len(classes)])],
            [helper.make_tensor("zero", TensorProto.FLOAT, [], [0.0]),
             helper.make_tensor("fixed", TensorProto.FLOAT, [1, len(classes)], scores)])
        path = tmp_path / "model.onnx"
        onnx.save(helper.make_model(graph, opset_imports=[helper.make_opsetid("", 18)],
                                    ir_version=10), str(path))
        sha = file_sha256(path)
        write_json(tmp_path / "model.json", {
            "version": "test-1", "classes": list(classes), "image_size": 32, "temperature": 1.0,
            "threshold": threshold, "onnx_sha256": sha})
        if release:
            write_json(tmp_path / "release.json",
                       {"onnx_sha256": sha, "released_crops": list(released)})
        return LocalModel(tmp_path)
    return _make


def test_strong_match_uses_the_same_result_type(make_model, make_photo):
    model = make_model()
    result = model.diagnose(make_photo(1), "tomato")
    assert isinstance(result, Diagnosis)
    assert (result.status, result.disease_id) == ("strong_match", "tomato_early_blight")
    assert result.confidence == pytest.approx(0.95, abs=0.001)
    assert (result.severity, result.visible_signs) == ("unknown", [])
    assert (model.name, model.version) == ("local_model", "test-1")


def test_likely_with_another_possibility(make_model, make_photo):
    result = make_model({"tomato_early_blight": 0.8, "tomato_late_blight": 0.15}).diagnose(
        make_photo(1), "tomato")
    assert (result.status, result.other_possibilities) == ("likely", ["tomato_late_blight"])


def test_healthy(make_model, make_photo):
    result = make_model({"tomato_healthy": 0.95}).diagnose(make_photo(1), "tomato")
    assert (result.status, result.disease_id) == ("strong_match", "tomato_healthy")


@pytest.mark.parametrize("probs, threshold", [
    ({"unknown": 0.95}, 0.75),               # the model says "unknown"
    ({"tomato_early_blight": 0.60}, 0.10),   # below the app's own limit
    ({"tomato_early_blight": 0.90}, 0.92),   # below the limit of this model
    ({"tomato_early_blight": 0.99}, 1.01),   # evaluate.py found no safe limit
])
def test_uncertain_never_shows_guidance(make_model, make_photo, probs, threshold):
    result = make_model(probs, threshold=threshold).diagnose(make_photo(1), "tomato")
    assert result.status == "uncertain"
    assert result.disease_id is None
    assert not result.can_show_guidance


def test_prediction_for_another_crop_is_a_mismatch(make_model, make_photo):
    result = make_model({"potato_late_blight": 0.95}).diagnose(make_photo(1), "tomato")
    assert (result.status, result.disease_id) == ("crop_mismatch", None)


def test_crop_that_is_not_released_gets_no_diagnosis(make_model, make_photo):
    result = make_model({"potato_late_blight": 0.95}).diagnose(make_photo(1), "potato")
    assert (result.status, result.error, result.disease_id) == ("error", "setup", None)


def test_without_release_file_nothing_is_released(make_model, make_photo):
    model = make_model(release=False)
    assert model.released_crops == ()
    assert model.diagnose(make_photo(1), "tomato").status == "error"


def test_release_of_another_model_is_ignored(make_model, tmp_path):
    make_model()
    write_json(tmp_path / "release.json", {"onnx_sha256": "old", "released_crops": ["tomato"]})
    assert LocalModel(tmp_path).released_crops == ()


def test_crop_with_a_class_without_disease_record_is_not_released(make_model):
    assert make_model(classes=[*CLASSES, "tomato_new_disease"]).released_crops == ()


def test_changed_model_file_is_refused(make_model, tmp_path):
    make_model()
    with (tmp_path / "model.onnx").open("ab") as f:
        f.write(b"x")
    with pytest.raises(ValueError):
        LocalModel(tmp_path)


def test_unsupported_crop_and_broken_photo(make_model):
    model = make_model()
    with pytest.raises(ValueError):
        model.diagnose(None, "banana")
    assert model.diagnose(None, "tomato").error == "service"
