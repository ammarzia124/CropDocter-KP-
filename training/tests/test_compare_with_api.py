import pytest

from training import compare_with_api as compare
from training.common import write_csv, write_json


def result(status, disease_id=None):
    return {"status": status, "disease_id": disease_id}


def test_judge_and_summary():
    label = "tomato_early_blight"
    pairs = [(result("likely", label), label), (result("strong_match", "tomato_healthy"), label),
             (result("uncertain", label), label), (result("crop_mismatch"), label),
             (result("error"), label), (result("likely", label), "unknown")]
    assert [compare.judge(*p) for p in pairs] == [
        "right", "wrong", "no_answer", "no_answer", "error", "wrong"]
    assert compare.summary(pairs)["shown_correct"] == 0.3333


def test_nothing_is_sent_without_yes(tmp_path, monkeypatch, capsys):
    (tmp_path / "best.pt").write_bytes(b"x")
    write_json(tmp_path / "model.json", {"checkpoint_sha256": compare.file_sha256(tmp_path / "best.pt")})
    (tmp_path / "config.yaml").write_text(
        f"splits: {tmp_path / 'splits.csv'}\nimages: {tmp_path}\n", encoding="utf-8")
    write_csv(tmp_path / "splits.csv", [{"path": f"{i}.jpg", "crop": "tomato", "label": "unknown",
                                         "split": "test_field_kp"} for i in range(9)],
              ("path", "crop", "label", "split"))
    monkeypatch.setattr(compare.diagnosis, "diagnose", lambda *a: pytest.fail("API was called"))
    base = ["x", "--run", str(tmp_path), "--model", str(tmp_path), "--limit", "5"]

    monkeypatch.setattr("sys.argv", base)
    with pytest.raises(SystemExit, match="Nothing was sent"):
        compare.main()
    assert "5 new API calls" in capsys.readouterr().out

    monkeypatch.setattr("sys.argv", [*base, "--yes"])  # --yes, but DEMO_MODE gives made-up answers
    monkeypatch.setenv("DEMO_MODE", "true")
    with pytest.raises(SystemExit, match="DEMO_MODE"):
        compare.main()
