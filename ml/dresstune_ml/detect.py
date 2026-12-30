"""Instance segmentation (Mask R-CNN) for the 27 main Fashionpedia categories.
python -m dresstune_ml.detect --root <Fashionpedia> [--smoke]"""
import argparse, json, random, time
from pathlib import Path

import numpy as np
import torch
from PIL import Image
from pycocotools import mask as rle
from pycocotools.coco import COCO
from pycocotools.cocoeval import COCOeval
from torch.utils.data import DataLoader, Dataset
from torchvision.models.detection import maskrcnn_resnet50_fpn
from torchvision.models.detection.faster_rcnn import FastRCNNPredictor
from torchvision.models.detection.mask_rcnn import MaskRCNNPredictor
from torchvision.ops import nms
from torchvision.transforms.functional import to_tensor

from . import data
from .model import pick_device
from .train import schedule


def build(classes: int, size: int, pretrained: bool):
    model = maskrcnn_resnet50_fpn(weights="DEFAULT" if pretrained else None, weights_backbone=None,
                                  min_size=size, max_size=int(size * 1.4))
    model.roi_heads.box_predictor = FastRCNNPredictor(model.roi_heads.box_predictor.cls_score.in_features, classes + 1)
    model.roi_heads.mask_predictor = MaskRCNNPredictor(model.roi_heads.mask_predictor.conv5_mask.in_channels, 256, classes + 1)
    return model


def decode(segmentation, height: int, width: int) -> np.ndarray:
    """Polygons, uncompressed RLE and compressed RLE all become one binary mask."""
    if isinstance(segmentation, list):
        r = rle.merge(rle.frPyObjects(segmentation, height, width))
    else:
        r = rle.frPyObjects(segmentation, height, width) if isinstance(segmentation["counts"], list) else segmentation
    return rle.decode(r)


class Instances(Dataset):
    def __init__(self, items, size, augment=False):
        self.items, self.limit, self.augment = items, int(size * 1.4), augment

    def __len__(self):
        return len(self.items)

    def __getitem__(self, i):
        path, anns = self.items[i]
        with Image.open(path) as im:
            im = im.convert("RGB")
        w, h = im.size
        scale = min(1.0, self.limit / max(w, h))
        nw, nh = round(w * scale), round(h * scale)
        masks, boxes, labels = [], [], []
        for a in anns:
            m = np.asarray(Image.fromarray(decode(a["segmentation"], h, w)).resize((nw, nh), Image.NEAREST))
            ys, xs = np.nonzero(m)
            if len(xs) and xs.max() > xs.min() and ys.max() > ys.min():
                masks.append(m); labels.append(a["category_id"] + 1)
                boxes.append([xs.min(), ys.min(), xs.max() + 1, ys.max() + 1])
        image = to_tensor(im.resize((nw, nh), Image.BILINEAR))
        masks = torch.from_numpy(np.stack(masks)) if masks else torch.zeros((0, nh, nw), dtype=torch.uint8)
        boxes = torch.tensor(boxes, dtype=torch.float32).reshape(-1, 4)
        if self.augment and random.random() < 0.5:
            image, masks = image.flip(-1), masks.flip(-1)
            boxes[:, [0, 2]] = nw - boxes[:, [2, 0]]
        return image, {"boxes": boxes, "labels": torch.tensor(labels, dtype=torch.int64), "masks": masks}


def collate(batch):
    return tuple(zip(*batch))


def items_for(root, split, limit):
    raw = data.read_split(root, split)
    by_image = {}
    for a in raw["annotations"]:
        if a["category_id"] < 27:
            by_image.setdefault(a["image_id"], []).append(a)
    items = []
    for row in sorted(raw["images"], key=lambda r: r["file_name"]):
        path = data.image_path(root, split, row["file_name"])
        if path and row["id"] in by_image:
            items.append((path, by_image[row["id"]]))
    random.Random(0).shuffle(items)
    return items[:limit or None], {c["id"]: c["name"] for c in raw["categories"] if c["id"] < 27}


@torch.no_grad()
def evaluate(model, loader, device, classes):
    """COCO box and mask AP on the official validation images."""
    model.eval()
    truth = {"images": [], "annotations": [], "categories": [{"id": i + 1, "name": n} for i, n in enumerate(classes)]}
    found = []
    encode = lambda m: rle.encode(np.asfortranarray(m.astype(np.uint8)))
    for images, targets in loader:
        for image, t, o in zip(images, targets, model([i.to(device) for i in images])):
            n = len(truth["images"]) + 1
            truth["images"].append({"id": n, "height": image.shape[1], "width": image.shape[2]})
            for box, label, m in zip(t["boxes"].tolist(), t["labels"].tolist(), t["masks"].numpy()):
                truth["annotations"].append({"id": len(truth["annotations"]) + 1, "image_id": n, "category_id": label, "iscrowd": 0,
                                             "bbox": [box[0], box[1], box[2] - box[0], box[3] - box[1]], "area": float(m.sum()), "segmentation": encode(m)})
            for box, label, score, m in zip(o["boxes"].tolist(), o["labels"].tolist(), o["scores"].tolist(), o["masks"][:, 0].cpu().numpy()):
                found.append({"image_id": n, "category_id": label, "score": score, "segmentation": encode(m > 0.5),
                              "bbox": [box[0], box[1], box[2] - box[0], box[3] - box[1]]})
    if not found:
        return {"box_ap": 0.0, "mask_ap": 0.0}
    gt = COCO(); gt.dataset = truth; gt.createIndex()
    out = {}
    for key, kind, field in (("box", "bbox", "segmentation"), ("mask", "segm", "bbox")):
        dt = gt.loadRes([{k: v for k, v in f.items() if k != field} for f in found])
        ev = COCOeval(gt, dt, kind); ev.evaluate(); ev.accumulate(); ev.summarize()
        out |= {f"{key}_ap": float(ev.stats[0]), f"{key}_ap50": float(ev.stats[1])}
        precision = ev.eval["precision"][:, :, :, 0, -1]
        out[f"{key}_ap_per_class"] = {n: float(v[v > -1].mean()) for i, n in enumerate(classes)
                                      if i < precision.shape[2] and (v := precision[:, :, i]).max() > -1}
    return out


class Detector:
    def __init__(self, checkpoint: Path, device: str = "auto"):
        self.device = pick_device(device)
        state = torch.load(checkpoint, map_location=self.device, weights_only=True)
        self.names, self.size = state["names"], state["size"]
        self.model = build(len(self.names), self.size, False)
        self.model.load_state_dict(state["model"])
        self.model.to(self.device).eval()

    @torch.inference_mode()
    def predict(self, image: Image.Image, minimum: float = 0.5):
        o = self.model([to_tensor(image).to(self.device)])[0]
        keep = nms(o["boxes"], o["scores"], 0.7)  # across classes, so one garment is not listed twice
        keep = [i for i in keep.tolist() if o["scores"][i] >= minimum][:15]
        return [{"category": self.names[int(o["labels"][i]) - 1], "score": float(o["scores"][i]),
                 "box": o["boxes"][i].tolist(), "mask": (o["masks"][i, 0] > 0.5).cpu().numpy()} for i in keep]


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--out", type=Path, default=Path.home() / ".dresstune" / "models" / "detector")
    p.add_argument("--run")
    p.add_argument("--resume", type=Path)
    p.add_argument("--device", default="auto")
    p.add_argument("--image-size", type=int, default=640)
    p.add_argument("--batch-size", type=int, default=2)
    p.add_argument("--workers", type=int, default=2)
    p.add_argument("--epochs", type=int, default=8)
    p.add_argument("--lr", type=float, default=0.005)
    p.add_argument("--limit", type=int, default=0, help="max training images, 0 = all")
    p.add_argument("--pretrained", action=argparse.BooleanOptionalAction, default=True)
    p.add_argument("--smoke", action="store_true")
    a = p.parse_args(argv)
    if a.smoke:
        a.image_size, a.epochs, a.workers, a.limit, a.pretrained = 256, 1, 0, a.limit or 4, False
    torch.manual_seed(42); random.seed(42)
    device = pick_device(a.device)
    run = a.resume.parent if a.resume else a.out / (a.run or time.strftime("%Y%m%d-%H%M%S") + ("-smoke" if a.smoke else ""))
    run.mkdir(parents=True, exist_ok=True)
    print(f"device: {device}, run: {run}")
    train, names = items_for(a.root, "train", a.limit)
    val, _ = items_for(a.root, "val", 4 if a.smoke else 0)
    held = {data.dhash(path) for path, _ in val}
    train = [t for t in train if data.dhash(t[0]) not in held]
    classes = [names.get(i, f"unused-{i}") for i in range(max(names) + 1)]

    loader = DataLoader(Instances(train, a.image_size, True), a.batch_size, shuffle=True, num_workers=a.workers,
                        collate_fn=collate, persistent_workers=a.workers > 0)
    model = build(len(classes), a.image_size, a.pretrained).to(device)
    optim = torch.optim.SGD([q for q in model.parameters() if q.requires_grad], a.lr, momentum=0.9, weight_decay=1e-4)
    total = a.epochs * len(loader)
    sched = torch.optim.lr_scheduler.LambdaLR(optim, lambda s: schedule(s, min(500, max(1, total // 4)), total))
    amp = device.type == "cuda"
    scaler = torch.amp.GradScaler("cuda", enabled=amp)
    start = 0
    if a.resume:
        s = torch.load(a.resume, map_location=device, weights_only=True)
        model.load_state_dict(s["model"]); optim.load_state_dict(s["optimizer"]); sched.load_state_dict(s["scheduler"])
        start = s["epoch"]

    def save(epoch):
        torch.save({"model": model.state_dict(), "optimizer": optim.state_dict(), "scheduler": sched.state_dict(),
                    "epoch": epoch, "names": classes, "size": a.image_size}, run / "tmp.pt")
        (run / "tmp.pt").replace(run / "last.pt")

    for epoch in range(start, a.epochs):
        model.train()
        for step, (images, targets) in enumerate(loader):
            images = [i.to(device) for i in images]
            targets = [{k: v.to(device) for k, v in t.items()} for t in targets]
            with torch.autocast(device.type, enabled=amp):
                loss = sum(model(images, targets).values())
            if not torch.isfinite(loss):
                raise SystemExit("Loss became invalid. Retry with a lower --lr.")
            optim.zero_grad(); scaler.scale(loss).backward(); scaler.unscale_(optim)
            torch.nn.utils.clip_grad_norm_(model.parameters(), 5)
            scaler.step(optim); scaler.update(); sched.step()
            if step % 100 == 0:
                print(f"epoch {epoch + 1} step {step}/{len(loader)} loss {loss.item():.3f}", flush=True)
            if step and step % 1000 == 0:
                save(epoch)
        save(epoch + 1)

    scores = evaluate(model, DataLoader(Instances(val, a.image_size), 1, num_workers=a.workers, collate_fn=collate), device, classes)
    (run / "metrics.json").write_text(json.dumps({"smoke": a.smoke, "train_images": len(train), "val_images": len(val), **scores}, indent=2))
    (run / "last.pt").replace(run / "best.pt") if a.smoke else torch.save(torch.load(run / "last.pt", weights_only=True), run / "best.pt")
    print(f"saved {run}: box AP {scores['box_ap']:.3f}, mask AP {scores['mask_ap']:.3f}")
    return run


if __name__ == "__main__":
    main()
