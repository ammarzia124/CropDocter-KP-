import numpy as np
import pytest

from core import config
from training import evaluate as ev
from training.common import decide, softmax

CLASSES = ["potato_healthy", "tomato_early_blight", "tomato_healthy", "unknown"]


def test_temperature_repairs_a_model_that_is_too_sure():
    rng = np.random.default_rng(0)
    real = rng.normal(size=(4000, 4)) * 1.5
    truth = np.array([rng.choice(4, p=p) for p in softmax(real)])
    logits = real * 3  # three times too sure
    temperature = ev.find_temperature(logits, truth)
    assert temperature == pytest.approx(3, rel=0.15)
    before = ev.calibration_error(softmax(logits), truth)
    after = ev.calibration_error(softmax(logits, temperature), truth)
    assert after < before / 2
    # Calibration changes how sure the model is, never which class it chooses.
    assert (softmax(logits, temperature).argmax(1) == logits.argmax(1)).all()


def sure(values, class_index=1):
    probs = np.zeros((len(values), 4))
    probs[:, class_index] = values
    probs[:, 0] = 1 - probs[:, class_index]
    return probs


def test_threshold_is_the_lowest_limit_that_reaches_the_goal():
    probs = sure([0.75] * 50 + [0.90] * 50)
    truth = np.array([0] * 50 + [1] * 50)  # wrong at 0.75, right at 0.90
    assert ev.find_threshold(probs, truth, CLASSES, 0.9, 20) == 0.76
    assert ev.find_threshold(probs, np.ones(100), CLASSES, 0.9, 20) == config.CONFIDENCE_LIKELY


def test_threshold_is_never_when_the_model_is_bad_or_there_is_no_proof():
    probs = sure([0.95] * 100)
    assert ev.find_threshold(probs, np.zeros(100), CLASSES, 0.9, 20) == ev.NEVER
    assert ev.find_threshold(probs[:5], np.ones(5), CLASSES, 0.9, 20) == ev.NEVER
    # "unknown" answers are not proof that the disease answers are good.
    assert ev.find_threshold(sure([0.95] * 100, 3), np.full(100, 3), CLASSES, 0.9, 20) == ev.NEVER


def test_scores_on_a_small_example():
    truth, guess = np.array([1, 1, 1, 2]), np.array([1, 1, 2, 2])
    scores = ev.class_scores(truth, guess, CLASSES, [{"group": g} for g in "aabc"])
    assert scores["tomato_early_blight"] == {
        "photos": 3, "places": 2, "precision": 1.0, "recall": 0.6667, "f1": 0.8}
    assert scores["tomato_healthy"]["precision"] == 0.5
    assert scores["potato_healthy"]["recall"] is None  # no photos: not measured, not 0


def test_farmer_scores_count_unknown_photos():
    probs = sure([0.95, 0.95, 0.95, 0.5])
    truth = np.array([1, 2, 3, 1])
    rows = [{"crop": "tomato"}, {"crop": "tomato"}, {"crop": "other"}, {"crop": "tomato"}]
    tomato = ev.farmer_scores(probs, truth, CLASSES, rows, 0.8)["tomato"]
    assert (tomato["photos"], tomato["answers_shown"], tomato["shown_correct"]) == (3, 2, 0.5)
    assert (tomato["unknown_photos"], tomato["unknown_refused"]) == (1, 0.0)


def test_our_limit_can_be_stricter_than_the_app_but_never_looser():
    probs = sure([0.6, 0.8, 0.95])
    assert decide(probs[0], CLASSES, "tomato", 0.3)[0] == "uncertain"
    assert decide(probs[1], CLASSES, "tomato", 0.9)[0] == "uncertain"
    assert decide(probs[2], CLASSES, "tomato", 0.9)[0] == "shown"
    assert decide(probs[2], CLASSES, "potato", 0.9)[0] == "crop_mismatch"
