import numpy as np
import pytest
from PIL import Image

from training import prepare_data as prep


def row(path, label="tomato_early_blight", location="F1", plant="", setting="field",
        source="kp_field", crop="tomato"):
    return {"path": path, "crop": crop, "label": label, "source": source,
            "location_id": location, "plant_id": plant, "setting": setting}


def reasons(removed):
    return {r["path"]: r["reason"] for r in removed}


def test_manifest_problems_are_found():
    assert prep.check_manifest([row("a.jpg")]) == []
    bad = [row("a.jpg", label="potato_healthy"), row("a.jpg"), row("b.jpg", location=""),
           row("c.jpg", setting="garden"), row("d.jpg", crop="other", label="other_rust")]
    text = "\n".join(prep.check_manifest(bad))
    for words in ("start with 'tomato_'", "listed twice", "needs a location_id",
                  "lab or field", "must have the label 'unknown'"):
        assert words in text
    assert "missing columns" in prep.check_manifest([{"path": "a.jpg"}])[0]


def test_duplicates_and_bad_photos_are_removed(tmp_path, make_photo):
    make_photo(1).save(tmp_path / "a.png")
    (tmp_path / "copy.png").write_bytes((tmp_path / "a.png").read_bytes())
    make_photo(1).resize((400, 300)).save(tmp_path / "small.jpg", quality=60)
    make_photo(1).rotate(90, expand=True).save(tmp_path / "turned.jpg", quality=80)
    make_photo(1).transpose(Image.Transpose.FLIP_LEFT_RIGHT).save(tmp_path / "mirror.jpg")
    make_photo(2).save(tmp_path / "other.jpg")
    Image.fromarray(np.full((400, 400, 3), 120, np.uint8)).save(tmp_path / "blurry.jpg")
    (tmp_path / "broken.jpg").write_bytes(b"not a photo")
    names = ["a.png", "copy.png", "small.jpg", "turned.jpg", "mirror.jpg", "other.jpg",
             "blurry.jpg", "broken.jpg", "missing.jpg"]

    kept, removed = prep.clean_photos([row(n) for n in names], tmp_path)

    assert [r["path"] for r in kept] == ["a.png", "other.jpg"]
    assert reasons(removed) == {
        "copy.png": "exact_duplicate", "small.jpg": "near_duplicate",
        "turned.jpg": "near_duplicate", "mirror.jpg": "near_duplicate",
        "blurry.jpg": "too_blurry", "broken.jpg": "wrong_type", "missing.jpg": "file_not_found"}


def test_same_photo_with_two_labels_is_removed_completely(tmp_path, make_photo):
    make_photo(1).save(tmp_path / "a.jpg")
    make_photo(1).save(tmp_path / "b.jpg", quality=70)
    kept, removed = prep.clean_photos(
        [row("a.jpg"), row("b.jpg", label="tomato_healthy")], tmp_path)
    assert kept == []
    assert set(reasons(removed).values()) == {"same_photo_different_label"}


def many_rows():
    rng = np.random.default_rng(3)
    rows = []
    for i in range(600):
        farm = int(rng.integers(0, 40))
        label = ("tomato_early_blight", "tomato_healthy", "unknown")[int(rng.integers(0, 3))]
        if i % 3 == 0:
            rows.append(row(f"{i}.jpg", label, "", f"LEAF{farm}", "lab", "plantvillage"))
        else:
            # Some farms have two names. The shared plant connects them.
            rows.append(row(f"{i}.jpg", label, f"F{farm}{'ab'[i % 2]}", f"P{farm}", "field",
                            "kp_field" if farm % 2 else "public"))
    return rows


def test_no_farm_or_plant_is_in_two_sets():
    rows = prep.split_groups(prep.add_groups(many_rows()), seed=42)
    for column in ("location_id", "plant_id"):
        places = {}
        for r in rows:
            if r[column]:
                places.setdefault(r[column], set()).add(r["split"].split("_")[0])
        assert places and all(len(splits) == 1 for splits in places.values())
    assert {r["split"] for r in rows} == {
        "train", "val", "test_lab", "test_field_kp", "test_field_other"}
    train_share = sum(r["split"] == "train" for r in rows) / len(rows)
    assert 0.6 < train_share < 0.8


def test_test_sets_do_not_mix_lab_and_field():
    rows = prep.split_groups(prep.add_groups(many_rows()), seed=42)
    assert all(r["setting"] == "lab" for r in rows if r["split"] == "test_lab")
    assert all(r["source"] == "kp_field" for r in rows if r["split"] == "test_field_kp")


def test_same_seed_gives_the_same_split():
    split = lambda seed: [r["split"] for r in prep.split_groups(prep.add_groups(many_rows()), seed)]
    assert split(1) == split(1)
    assert split(1) != split(2)


def test_small_classes_are_reported():
    rows = prep.add_groups([row(f"{i}.jpg", location=f"F{i}") for i in range(10)]
                           + [row("x.jpg", "tomato_healthy")])
    assert list(prep.small_classes(rows, 10, 5)) == ["tomato_healthy"]
    # Many photos from one farm are not enough.
    one_farm = prep.add_groups([row(f"{i}.jpg") for i in range(100)])
    assert "from 1 farms" in prep.small_classes(one_farm, 10, 5)["tomato_early_blight"]


def test_small_class_stops_the_script(tmp_path, make_photo, monkeypatch):
    make_photo(1).save(tmp_path / "a.jpg")
    prep.write_csv(tmp_path / "m.csv", [row("a.jpg")], prep.COLUMNS)
    monkeypatch.setattr("sys.argv", ["x", "--manifest", str(tmp_path / "m.csv"), "--images",
                                     str(tmp_path), "--out", str(tmp_path / "out")])
    with pytest.raises(SystemExit, match="Collect more photos"):
        prep.main()
    assert not (tmp_path / "out").exists()


def test_healthy_and_unknown_are_required():
    text = "\n".join(prep.class_problems([{**row("a.jpg"), "split": "train"}]))
    assert "unknown" in text and "tomato_healthy" in text and "val" in text


def test_drop_small_turns_the_class_into_unknown(tmp_path, make_photo, monkeypatch):
    rows = []
    for i in range(24):
        make_photo(i).save(tmp_path / f"{i}.png")
        label = "tomato_early_blight" if i < 2 else ("tomato_healthy", "unknown")[i % 2]
        rows.append(row(f"{i}.png", label, f"F{i}"))
    prep.write_csv(tmp_path / "m.csv", rows, prep.COLUMNS)
    monkeypatch.setattr("sys.argv", [
        "x", "--manifest", str(tmp_path / "m.csv"), "--images", str(tmp_path), "--out",
        str(tmp_path / "out"), "--min-photos", "5", "--drop-small"])
    prep.main()
    result = {r["path"]: r["label"] for r in prep.read_csv(tmp_path / "out" / "splits.csv")}
    assert len(result) == 24
    assert result["0.png"] == result["1.png"] == "unknown"
