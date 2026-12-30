import json

from PIL import Image
from test_ml import fixture

from dresstune_ml import detect


def test_masks_in_three_encodings():
    square = [[1, 1, 5, 1, 5, 5, 1, 5]]
    assert detect.decode(square, 8, 8).sum() == 16
    assert detect.decode({"size": [2, 2], "counts": [1, 2, 1]}, 2, 2).sum() == 2


def test_smoke_train_and_predict(tmp_path):
    fixture(tmp_path / "set")
    for split in ("train", "val"):
        path = tmp_path / "set" / f"instances_attributes_{split}2020.json"
        raw = json.loads(path.read_text())
        for a in raw["annotations"]:
            a["segmentation"] = [[2, 2, 32, 2, 32, 32, 2, 32]]
        path.write_text(json.dumps(raw))
    run = detect.main(["--root", str(tmp_path / "set"), "--out", str(tmp_path / "out"), "--smoke", "--device", "cpu"])
    assert "mask_ap" in json.loads((run / "metrics.json").read_text())
    for d in detect.Detector(run / "best.pt", "cpu").predict(Image.new("RGB", (40, 48)), 0.0):
        assert d["mask"].shape == (48, 40)
