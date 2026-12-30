import json
import sys
from pathlib import Path

import numpy as np
import pytest
import torch
from PIL import Image

sys.path.insert(0, str(Path(__file__).parents[1]))
from dresstune_ml import data, metrics, train  # noqa: E402
from dresstune_ml.inference import Predictor  # noqa: E402
from dresstune_ml.model import GarmentNet  # noqa: E402


def fixture(root: Path):
    rng = np.random.default_rng(0)
    for split, folder, count in (("train", "train", 30), ("val", "test", 8)):
        (root / folder).mkdir(parents=True)
        images, anns = [], []
        for i in range(count):
            Image.fromarray(rng.integers(0, 255, (48, 40, 3), dtype=np.uint8)).save(root / folder / f"{split}{i}.png")
            images.append({"id": i, "file_name": f"{split}{i}.png", "width": 40, "height": 48})
            anns.append({"id": i, "image_id": i, "category_id": i % 2, "attribute_ids": [[5], [5, 9], []][i % 3], "bbox": [2, 2, 30, 30]})
        (root / f"instances_attributes_{split}2020.json").write_text(json.dumps({
            "categories": [{"id": 0, "name": "shirt"}, {"id": 1, "name": "top"}],
            "attributes": [{"id": 5, "name": "plain"}, {"id": 9, "name": "long"}], "images": images, "annotations": anns}))


def test_multilabel_and_unknown_mask(tmp_path):
    fixture(tmp_path)
    records = data.build_records(tmp_path, "train", data.read_split(tmp_path, "train"), True, 0)
    crops = data.Crops(records, [0, 1], [5, 9], 32)
    targets = {tuple(r["attributes"]): crops[i] for i, r in enumerate(records)}
    assert targets[(5, 9)][2].tolist() == [1, 1] and targets[()][3] == 0


def test_metrics():
    report = metrics.category_report(np.array([0, 0, 1]), np.array([0, 1, 1]), ["a", "b"])
    assert report["confusion_matrix"] == [[1, 1], [0, 1]]
    assert metrics.average_precision(np.array([1, 0]), np.array([0.9, 0.1])) == 1


def test_smoke_train_resume_and_infer(tmp_path):
    fixture(tmp_path / "set")
    args = ["--root", str(tmp_path / "set"), "--out", str(tmp_path / "out"), "--smoke", "--device", "cpu", "--cache", str(tmp_path / "cache"), "--attr-loss", "asl"]
    run = train.main(args)
    train.main([*args, "--resume", str(run / "last.pt")])
    saved = json.loads((run / "metrics.json").read_text())
    assert saved["smoke"] and saved["category"]["per_class"] and (run / "config.json").is_file()
    assert list((tmp_path / "cache").rglob("*.jpg"))
    result = Predictor(run / "best.pt", "cpu").predict(Image.new("RGB", (20, 20)))
    assert result["categories"][0]["name"] in ("shirt", "top")


@pytest.mark.parametrize("arch", ["mobilenet", "efficientnet", "convnext"])
def test_backbones(arch):
    category, attribute = GarmentNet(arch, 3, 5)(torch.zeros(2, 3, 64, 64))
    assert category.shape == (2, 3) and attribute.shape == (2, 5)
