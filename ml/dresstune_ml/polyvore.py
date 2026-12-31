"""Outfit compatibility on Polyvore Outfits (Vasileva et al., CC BY 4.0 per the authors' dataset card).

python -m dresstune_ml.polyvore --root <polyvore_outfits> --classifier <best.pt>
python -m dresstune_ml.polyvore --root <polyvore_outfits> --encoder imagenet
The image encoder stays frozen; only a small set model is trained on its features.
"""
import argparse, bisect, hashlib, json, random, time
from functools import partial
from pathlib import Path
from types import SimpleNamespace

import torch
from torch import nn
from torchvision import models

from .features import extract
from .inference import Predictor
from .model import pick_device

MAX_ITEMS = 12


class SetScorer(nn.Module):
    """Order-independent: a summary token attends over the items of one outfit."""

    def __init__(self, width: int, dim: int = 256, scale: float = 1.0):
        super().__init__()
        self.scale = scale  # unit-length features are tiny per dimension
        self.project = nn.Linear(width, dim)
        self.summary = nn.Parameter(torch.zeros(1, 1, dim))
        layer = nn.TransformerEncoderLayer(dim, 4, 2 * dim, 0.2, batch_first=True, norm_first=True)
        self.encoder = nn.TransformerEncoder(layer, 2, enable_nested_tensor=False)
        self.head = nn.Sequential(nn.LayerNorm(dim), nn.Linear(dim, 1))

    def forward(self, items, padding):
        x = torch.cat([self.summary.expand(len(items), -1, -1), self.project(items * self.scale)], 1)
        mask = torch.cat([padding.new_zeros(len(items), 1), padding], 1)
        return self.head(self.encoder(x, src_key_padding_mask=mask)[:, 0]).squeeze(1)


def pack(outfits: list[list[str]], features, device):
    n = max(len(o) for o in outfits)
    x = torch.zeros(len(outfits), n, len(next(iter(features.values()))))
    padding = torch.ones(len(outfits), n, dtype=torch.bool)
    for row, outfit in enumerate(outfits):
        x[row, : len(outfit)] = torch.stack([features[i] for i in outfit])
        padding[row, : len(outfit)] = False
    return x.to(device), padding.to(device)


@torch.inference_mode()
def score(model, outfits, features, device) -> torch.Tensor:
    model.eval()
    return torch.cat([model(*pack(outfits[s : s + 256], features, device)).sigmoid().cpu() for s in range(0, len(outfits), 256)])


def cosine_score(outfits, features) -> torch.Tensor:
    """Baseline without training: average similarity between the items."""
    out = []
    for outfit in outfits:
        x = torch.stack([features[i] for i in outfit])
        n = len(x)
        out.append(((x @ x.T).sum() - n) / max(n * (n - 1), 1))
    return torch.stack(out)


def auc(labels: list[int], scores: torch.Tensor) -> float:
    order = scores.argsort()
    rank = torch.empty(len(scores))
    rank[order] = torch.arange(1, len(scores) + 1, dtype=torch.float32)
    positive = torch.tensor(labels, dtype=torch.bool)
    p, n = int(positive.sum()), int((~positive).sum())
    return float((rank[positive].sum(dtype=torch.float64) - p * (p + 1) / 2) / max(p * n, 1))


def load(root: Path, split_name: str):
    if (root / "polyvore_outfits").is_dir():
        root = root / "polyvore_outfits"
    needed = [root / "polyvore_item_metadata.json", root / "images", root / split_name / "train.json"]
    if missing := [str(p) for p in needed if not p.exists()]:
        raise SystemExit(f"Not the expected Polyvore layout. Missing: {missing}")
    meta = json.loads(needed[0].read_text("utf-8"))
    splits = {}
    for split in ("train", "valid", "test"):
        folder = root / split_name
        outfits = json.loads((folder / f"{split}.json").read_text("utf-8"))
        tokens = {f'{o["set_id"]}_{i["index"]}': i["item_id"] for o in outfits for i in o["items"]}
        data = {"outfits": [[i["item_id"] for i in o["items"]][:MAX_ITEMS] for o in outfits]}
        if split != "train":
            lines = (folder / f"compatibility_{split}.txt").read_text().splitlines()
            data["compat"] = [(int(p[0]), [tokens[t] for t in p[1:]][:MAX_ITEMS]) for p in map(str.split, lines) if len(p) > 2]
            data["fitb"] = []
            for q in json.loads((folder / f"fill_in_blank_{split}.json").read_text("utf-8")):
                own = q["question"][0].split("_")[0]  # the right answer comes from the same outfit
                correct = next(i for i, a in enumerate(q["answers"]) if a.split("_")[0] == own)
                data["fitb"].append(([tokens[t] for t in q["question"]][: MAX_ITEMS - 1], [tokens[a] for a in q["answers"]], correct))
        splits[split] = data
    return root, meta, splits


def imagenet_weights() -> Path:
    """Where torchvision keeps the weights once training has downloaded them."""
    return Path(torch.hub.get_dir()) / "checkpoints" / Path(models.ConvNeXt_Tiny_Weights.DEFAULT.url).name


def imagenet(device: str) -> SimpleNamespace:
    """ImageNet ConvNeXt-Tiny with its own final norm, shaped like a Predictor for extract()."""
    net = models.convnext_tiny(weights="DEFAULT")
    norm = nn.LayerNorm(768, eps=1e-6)
    norm.load_state_dict(net.classifier[0].state_dict())
    where = pick_device(device)
    model = nn.ModuleDict({"encoder": net.features, "pool": net.avgpool, "norm": norm}).to(where).eval()
    encoder = SimpleNamespace(model=model, config={"image_size": 224}, device=where)
    encoder.embed = partial(Predictor.embed, encoder)  # same preprocessing as the classifier
    return encoder


def evaluate(data, scorer) -> dict:
    labels = [label for label, _ in data["compat"]]
    answers = scorer([q + [a] for q, options, _ in data["fitb"] for a in options])
    at, right = 0, 0
    for _, options, correct in data["fitb"]:
        right += int(answers[at : at + len(options)].argmax()) == correct
        at += len(options)
    return {"compatibility_auc": auc(labels, scorer([o for _, o in data["compat"]])),
            "fill_in_the_blank": right / max(len(data["fitb"]), 1), "questions": len(data["fitb"])}


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--classifier", type=Path)
    p.add_argument("--encoder", choices=["classifier", "imagenet"], default="classifier")
    p.add_argument("--keep-shared", action="store_true", help="train on items that also appear in valid or test")
    p.add_argument("--split", choices=["disjoint", "nondisjoint"], default="disjoint")
    p.add_argument("--out", type=Path)
    p.add_argument("--cache", type=Path, default=Path.home() / ".dresstune" / "cache" / "polyvore")
    p.add_argument("--run")
    p.add_argument("--epochs", type=int, default=30)
    p.add_argument("--patience", type=int, default=5)
    p.add_argument("--batch-size", type=int, default=128)
    p.add_argument("--lr", type=float, default=1e-4)
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--device", default="auto")
    a = p.parse_args(argv)
    own = a.encoder == "classifier"
    if own and not a.classifier:
        p.error("--classifier is required unless --encoder imagenet")
    out = a.out or Path.home() / ".dresstune" / "models" / "polyvore"  # the app loads the newest run here
    random.seed(42)
    torch.manual_seed(42)

    root, meta, splits = load(a.root, a.split)
    predictor = Predictor(a.classifier, a.device) if own else imagenet(a.device)
    device = predictor.device
    names = sorted({i for s in splits.values() for o in s["outfits"] for i in o}
                   | {i for s in splits.values() for _, o in s.get("compat", []) for i in o}
                   | {i for s in splits.values() for q, opts, _ in s.get("fitb", []) for i in q + opts})
    source = f"{a.classifier.resolve()}|{a.classifier.stat().st_mtime_ns}" if own else "imagenet-convnext-tiny"
    key = hashlib.sha1(f"{source}|{len(names)}|{a.split}".encode()).hexdigest()
    cached = a.cache / f"{key}.pt"
    if cached.is_file():
        features = torch.load(cached, weights_only=True)
    else:
        features = extract(predictor, root / "images", names, a.workers)
        a.cache.mkdir(parents=True, exist_ok=True)
        torch.save(features, cached)
    print(f"{len(features)}/{len(names)} item images available")

    for data in splits.values():  # drop anything whose image is missing
        data["outfits"] = [k for o in data["outfits"] if len(k := [i for i in o if i in features]) > 1]
        if "compat" in data:
            data["compat"] = [(y, o) for y, o in data["compat"] if all(i in features for i in o)]
            data["fitb"] = [q for q in data["fitb"] if all(i in features for i in q[0] + q[1])]
    held = {i for s in ("valid", "test") for o in splits[s]["outfits"] for i in o}
    held |= {i for s in ("valid", "test") for _, o in splits[s]["compat"] for i in o}
    held |= {i for s in ("valid", "test") for q, options, _ in splits[s]["fitb"] for i in q + options}
    train = splits["train"]["outfits"]
    shared = held & {i for o in train for i in o}
    drop = a.split == "disjoint" and not a.keep_shared
    if drop:  # a disjoint split must not teach the model anything about held-out items
        train = [k for o in train if len(k := [i for i in o if i not in shared]) > 1]
    print(f"{len(shared)} training items also in valid/test ({'removed' if drop else 'kept'}); {len(train)} training outfits")
    if not train or not splits["valid"]["compat"] or not splits["test"]["compat"]:
        raise SystemExit("Too few images were found to train and evaluate.")

    pool: dict[str, list[str]] = {}
    for item in {i for o in train for i in o}:
        pool.setdefault(meta.get(item, {}).get("semantic_category", "?"), []).append(item)

    def corrupt(outfit):
        """Negative example: swap one, some or all items for others of the same type."""
        chosen = set(random.sample(range(len(outfit)), random.choice([1, random.randint(1, len(outfit)), len(outfit)])))
        return [random.choice(pool.get(meta.get(x, {}).get("semantic_category", "?"), [x])) if n in chosen else x
                for n, x in enumerate(outfit)]

    width = len(next(iter(features.values())))
    model = SetScorer(width, scale=width**0.5).to(device)
    optim = torch.optim.AdamW(model.parameters(), a.lr, weight_decay=0.05)
    steps = -(-len(train) // a.batch_size)
    schedule = torch.optim.lr_scheduler.OneCycleLR(optim, a.lr * 3, total_steps=a.epochs * steps)
    run = out / (a.run or time.strftime("%Y%m%d-%H%M%S"))
    run.mkdir(parents=True, exist_ok=True)
    best, stale, history = -1.0, 0, []
    for epoch in range(a.epochs):
        model.train()
        random.shuffle(train)
        total = 0.0
        for start in range(0, len(train), a.batch_size):
            batch = train[start : start + a.batch_size]
            x, padding = pack(batch + [corrupt(o) for o in batch], features, device)
            target = torch.cat([torch.ones(len(batch)), torch.zeros(len(batch))]).to(device)
            loss = nn.functional.binary_cross_entropy_with_logits(model(x, padding), target)
            optim.zero_grad()
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optim.step()
            schedule.step()
            total += loss.item()
        valid = evaluate(splits["valid"], lambda o: score(model, o, features, device))
        history.append({"epoch": epoch + 1, "loss": total / steps, **valid})
        print(history[-1], flush=True)
        value = valid["compatibility_auc"] + valid["fill_in_the_blank"]
        if value > best:
            best, stale = value, 0
            negatives = [o for y, o in splits["valid"]["compat"] if y == 0]
            torch.save({"model": model.state_dict(), "width": model.project.in_features, "classifier": a.classifier.parent.name if own else "imagenet", "scale": model.scale,
                        "mismatched": score(model, negatives, features, device).sort().values.tolist()}, run / "best.pt")
        else:
            stale += 1
            if stale >= a.patience:
                break
    model.load_state_dict(torch.load(run / "best.pt", map_location=device, weights_only=True)["model"])
    report = {"split": a.split, "encoder": a.encoder, "train_outfits": len(train), "train_items_also_in_valid_or_test": len(shared),
              "shared_items_removed_from_train": drop, "history": history,
              "best_valid": max(history, key=lambda h: h["compatibility_auc"] + h["fill_in_the_blank"]),
              "test": evaluate(splits["test"], lambda o: score(model, o, features, device)),
              "test_cosine_baseline": evaluate(splits["test"], lambda o: cosine_score(o, features))}
    (run / "metrics.json").write_text(json.dumps(report, indent=2))
    print(json.dumps({k: report[k] for k in ("test", "test_cosine_baseline")}, indent=2), f"\nsaved {run}")
    return run


class Scorer:
    def __init__(self, checkpoint: Path):
        state = torch.load(checkpoint, map_location="cpu", weights_only=True)
        self.classifier, self.mismatched = state["classifier"], state["mismatched"]
        self.model = SetScorer(state["width"], scale=state.get("scale", 1.0))  # older runs were unscaled
        self.model.load_state_dict(state["model"])

    def assess(self, vectors: dict[str, list[float]]) -> dict:
        features = {k: torch.tensor(v) for k, v in vectors.items()}
        ids = list(features)[:MAX_ITEMS]
        value = float(score(self.model, [ids], features, "cpu")[0])
        # which single piece, if left out, raises the score the most
        without = [(float(score(self.model, [[i for i in ids if i != x]], features, "cpu")[0]), x) for x in ids] if len(ids) > 2 else []
        top = max(without, default=(value, None))
        return {"score": value, "beats": bisect.bisect_left(self.mismatched, value) / max(len(self.mismatched), 1),
                "weakest": top[1] if top[0] - value > 0.05 else None}


if __name__ == "__main__":
    main()
