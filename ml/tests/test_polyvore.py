import json

import numpy as np
import torch
from PIL import Image
from test_ml import fixture

from dresstune_ml import polyvore, train


def layout(root):
    """Tiny files in the authors' layout."""
    rng = np.random.default_rng(2)
    (root / "images").mkdir(parents=True)
    (root / "disjoint").mkdir()
    meta = {}
    for s, split in enumerate(("train", "valid", "test")):
        outfits = []
        for n in range(6):
            items = []
            for k, kind in enumerate(("tops", "bottoms", "shoes")):
                item = f"{s}{n}{k}"
                meta[item] = {"semantic_category": kind}
                Image.fromarray(rng.integers(0, 255, (32, 32, 3), dtype=np.uint8)).save(root / "images" / f"{item}.jpg")
                items.append({"item_id": item, "index": k + 1})
            outfits.append({"set_id": f"{s}{n}", "items": items})
        (root / "disjoint" / f"{split}.json").write_text(json.dumps(outfits))
        if split != "train":
            (root / "disjoint" / f"compatibility_{split}.txt").write_text(f"1 {s}0_1 {s}0_2 {s}0_3\n0 {s}1_1 {s}2_2 {s}3_3\n")
            (root / "disjoint" / f"fill_in_blank_{split}.json").write_text(json.dumps(
                [{"question": [f"{s}0_1", f"{s}0_2"], "answers": [f"{s}1_3", f"{s}0_3"], "blank_position": 3}]))
    (root / "polyvore_item_metadata.json").write_text(json.dumps(meta))


def test_auc():
    assert polyvore.auc([1, 0], torch.tensor([0.9, 0.1])) == 1 and polyvore.auc([1, 0], torch.tensor([0.1, 0.9])) == 0


def test_train_evaluate_and_score(tmp_path):
    fixture(tmp_path / "set")
    classifier = train.main(["--root", str(tmp_path / "set"), "--out", str(tmp_path / "c"), "--smoke", "--device", "cpu", "--cache", str(tmp_path / "k")]) / "best.pt"
    layout(tmp_path / "pv")
    run = polyvore.main(["--root", str(tmp_path / "pv"), "--classifier", str(classifier), "--out", str(tmp_path / "r"),
                         "--cache", str(tmp_path / "f"), "--epochs", "2", "--workers", "0", "--device", "cpu"])
    saved = json.loads((run / "metrics.json").read_text())
    assert saved["train_items_also_in_valid_or_test"] == 0 and saved["test"]["questions"] == 1 and "test_cosine_baseline" in saved
    assert polyvore.Scorer(run / "best.pt").model.scale == 16  # sqrt of the 256-wide test encoder
    old = torch.load(run / "best.pt", weights_only=True)
    del old["scale"]
    torch.save(old, run / "old.pt")
    assert polyvore.Scorer(run / "old.pt").model.scale == 1
    result = polyvore.Scorer(run / "best.pt").assess({k: [0.1] * 256 for k in "abc"})
    assert 0 <= result["score"] <= 1 and 0 <= result["beats"] <= 1


def test_shared_items_and_imagenet_encoder(tmp_path, monkeypatch):
    real = polyvore.models.convnext_tiny
    monkeypatch.setattr(polyvore.models, "convnext_tiny", lambda weights: real(weights=None))  # no download
    layout(tmp_path / "pv")
    path = tmp_path / "pv" / "disjoint" / "train.json"
    outfits = json.loads(path.read_text())
    outfits[0]["items"][0]["item_id"] = "200"  # a test item leaks into train
    path.write_text(json.dumps(outfits))
    (tmp_path / "pv" / "polyvore_item_metadata.json").write_text("{}")
    args = ["--root", str(tmp_path / "pv"), "--encoder", "imagenet", "--out", str(tmp_path / "r"),
            "--cache", str(tmp_path / "f"), "--epochs", "1", "--workers", "0", "--device", "cpu"]
    for extra, removed in (([], True), (["--keep-shared"], False)):
        saved = json.loads((polyvore.main(args + extra + ["--run", str(removed)]) / "metrics.json").read_text())
        assert saved["train_items_also_in_valid_or_test"] == 1 and saved["shared_items_removed_from_train"] is removed
