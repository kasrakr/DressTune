"""python -m dresstune_ml.train --root <Fashionpedia> [--smoke]"""
import argparse, json, random, time
from collections import Counter
from pathlib import Path

import numpy as np
import torch
from torch import nn
from torch.utils.data import DataLoader

from . import data, metrics
from .model import GarmentNet, pick_device


def parse(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--out", type=Path, default=Path.home() / ".dresstune" / "models" / "fashionpedia")
    p.add_argument("--run", default=None)
    p.add_argument("--arch", choices=["small", "mobilenet"], default="mobilenet")
    p.add_argument("--pretrained", action=argparse.BooleanOptionalAction, default=True)
    p.add_argument("--image-size", type=int, default=224)
    p.add_argument("--batch-size", type=int, default=32)
    p.add_argument("--workers", type=int, default=2)
    p.add_argument("--optimizer", choices=["adamw", "sgd"], default="adamw")
    p.add_argument("--lr", type=float, default=3e-4)
    p.add_argument("--epochs", type=int, default=15)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--device", default="auto")
    p.add_argument("--limit", type=int, default=0, help="max images per split, 0 = all")
    p.add_argument("--all-categories", action="store_true", help="include garment parts and decorations")
    p.add_argument("--resume", type=Path)
    p.add_argument("--smoke", action="store_true")
    a = p.parse_args(argv)
    if a.smoke:  # proves the pipeline runs; the model it makes is not useful
        a.arch, a.pretrained, a.image_size, a.batch_size, a.epochs, a.limit, a.workers = "small", False, 64, 8, 1, a.limit or 32, 0
    return a


@torch.no_grad()
def predict(model, loader, device):
    model.eval()
    out = [[], [], [], [], []]
    for x, c, t, known in loader:
        logits, attrs = model(x.to(device))
        for bucket, value in zip(out, (logits.cpu(), c, attrs.sigmoid().cpu(), t, known)):
            bucket.append(value)
    return [torch.cat(b) for b in out]


def temperature(logits, truth):
    """Single-parameter calibration, picked on dev by negative log-likelihood."""
    grid = np.geomspace(0.25, 8, 60)
    return float(min(grid, key=lambda t: nn.functional.cross_entropy(logits / t, truth).item()))


def main(argv=None):
    a = parse(argv)
    random.seed(a.seed); np.random.seed(a.seed); torch.manual_seed(a.seed)
    device = pick_device(a.device)
    run = a.resume.parent if a.resume else a.out / (a.run or time.strftime("%Y%m%d-%H%M%S") + ("-smoke" if a.smoke else ""))
    run.mkdir(parents=True, exist_ok=True)
    print(f"device: {device}, run: {run}")

    raw = data.read_split(a.root, "train")
    main_only = not a.all_categories
    names = {c["id"]: c["name"] for c in raw["categories"]}
    attr_names = {x["id"]: x["name"] for x in raw["attributes"]}
    pool = data.build_records(a.root, "train", raw, main_only, a.limit)
    test = data.build_records(a.root, "val", data.read_split(a.root, "val"), main_only, a.limit)  # official val = final test
    held = {r["hash"] for r in test}
    leaked = sum(r["hash"] in held for r in pool)
    pool = [r for r in pool if r["hash"] not in held]
    fraction = 0.3 if a.smoke else 0.1
    train = [r for r in pool if not data.is_dev(r["hash"], fraction)]
    dev = [r for r in pool if data.is_dev(r["hash"], fraction)]
    if not (train and dev and test):
        raise SystemExit(f"Not enough data: train={len(train)} dev={len(dev)} test={len(test)}")

    categories = sorted({r["category"] for r in train})
    counts = Counter(i for r in train for i in r["attributes"])
    attributes = sorted(counts)  # attributes never seen in training are not predicted
    dev = [r for r in dev if r["category"] in categories]
    test = [r for r in test if r["category"] in categories]

    def loader(records, shuffle=False):
        ds = data.Crops(records, categories, attributes, a.image_size, augment=shuffle)
        return DataLoader(ds, a.batch_size, shuffle=shuffle, num_workers=a.workers, pin_memory=device.type == "cuda")

    loaders = loader(train, True), loader(dev), loader(test)
    freq = Counter(r["category"] for r in train)
    weight = torch.tensor([freq[c] ** -0.5 for c in categories], dtype=torch.float32)
    weight = (weight / weight.mean()).to(device)
    annotated = max(sum(bool(r["attributes"]) for r in train), 1)
    positive = torch.tensor([min((annotated - counts[i]) / counts[i], 20) for i in attributes], dtype=torch.float32).clamp(min=1).to(device)

    model = GarmentNet(a.arch, len(categories), len(attributes), a.pretrained).to(device)
    optim = (torch.optim.AdamW(model.parameters(), a.lr) if a.optimizer == "adamw"
             else torch.optim.SGD(model.parameters(), a.lr, momentum=0.9))
    amp = device.type == "cuda"
    scaler = torch.amp.GradScaler("cuda", enabled=amp)
    start, best, history = 0, -1.0, []
    labels = {"categories": [names[c] for c in categories], "attributes": [attr_names[i] for i in attributes],
              "category_ids": categories, "attribute_ids": attributes}
    if a.resume:
        state = torch.load(a.resume, map_location=device, weights_only=True)
        if state["labels"] != labels:
            raise SystemExit("The data does not match this checkpoint. Use the same --root and --limit.")
        model.load_state_dict(state["model"]); optim.load_state_dict(state["optimizer"]); scaler.load_state_dict(state["scaler"])
        start, best, history = state["epoch"], state["best"], state["history"]
    config = {k: str(v) if isinstance(v, Path) else v for k, v in vars(a).items()}
    (run / "config.json").write_text(json.dumps(config | {"device": str(device)}, indent=2))

    for epoch in range(start, a.epochs):
        torch.manual_seed(a.seed + epoch)
        model.train()
        total = 0.0
        for step, (x, c, t, known) in enumerate(loaders[0]):
            x, c, t, known = x.to(device), c.to(device), t.to(device), known.to(device).float()
            with torch.autocast(device.type, enabled=amp):
                logits, attrs = model(x)
                loss = nn.functional.cross_entropy(logits, c, weight=weight)
                if attributes and known.sum() > 0:
                    per = nn.functional.binary_cross_entropy_with_logits(attrs, t, pos_weight=positive, reduction="none").mean(1)
                    loss = loss + (per * known).sum() / known.sum()
            optim.zero_grad(); scaler.scale(loss).backward(); scaler.step(optim); scaler.update()
            total += loss.item()
            if step % 100 == 0:
                print(f"epoch {epoch + 1} step {step}/{len(loaders[0])} loss {loss.item():.3f}", flush=True)

        logits, c, probs, t, known = predict(model, loaders[1], device)
        score = metrics.category_report(c.numpy(), logits.argmax(1).numpy(), labels["categories"])["macro_f1"]
        mask = known.numpy() > 0
        thresholds = metrics.best_thresholds(t.numpy()[mask], probs.numpy()[mask])
        score += metrics.attribute_report(t.numpy()[mask], probs.numpy()[mask], thresholds, labels["attributes"])["macro_f1"]
        history.append({"epoch": epoch + 1, "train_loss": total / len(loaders[0]), "dev_score": score / 2})
        improved = score / 2 > best
        best = max(best, score / 2)
        state = {"model": model.state_dict(), "optimizer": optim.state_dict(), "scaler": scaler.state_dict(), "epoch": epoch + 1,
                 "best": best, "history": history, "labels": labels, "config": config,
                 "thresholds": thresholds.tolist(), "temperature": temperature(logits, c)}
        torch.save(state, run / "last.pt")
        if improved:
            torch.save(state, run / "best.pt")
        print(history[-1])

    state = torch.load(run / "best.pt", map_location=device, weights_only=True)
    model.load_state_dict(state["model"])
    logits, c, probs, t, known = predict(model, loaders[2], device)
    mask = known.numpy() > 0
    majority = categories.index(freq.most_common(1)[0][0])
    report = {
        "smoke": a.smoke, "samples": {"train": len(train), "dev": len(dev), "test": len(test), "dropped_as_duplicates": leaked},
        "history": history, "temperature": state["temperature"],
        "category": metrics.category_report(c.numpy(), logits.argmax(1).numpy(), labels["categories"]),
        "majority_baseline": {k: v for k, v in metrics.category_report(c.numpy(), np.full(len(c), majority), labels["categories"]).items()
                              if k in ("accuracy", "macro_f1")},
        "attribute": metrics.attribute_report(t.numpy()[mask], probs.numpy()[mask], np.array(state["thresholds"]), labels["attributes"]),
    }
    (run / "metrics.json").write_text(json.dumps(report, indent=2))
    print(f"saved {run}")
    return run


if __name__ == "__main__":
    main()
