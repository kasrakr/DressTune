"""One sample per annotated garment: its box crop, one category, a multi-hot attribute vector."""
import hashlib, json, os
from pathlib import Path

import numpy as np
import torch
from PIL import Image
from torch.utils.data import Dataset
from torchvision.transforms import ColorJitter

MEAN, STD = (0.485, 0.456, 0.406), (0.229, 0.224, 0.225)


def to_tensor(image: Image.Image, size: int) -> torch.Tensor:
    """Pad to a square so garment proportions survive, then normalise."""
    image = image.convert("RGB")
    side = max(image.size)
    square = Image.new("RGB", (side, side), (124, 116, 104))
    square.paste(image, ((side - image.width) // 2, (side - image.height) // 2))
    a = np.asarray(square.resize((size, size), Image.BILINEAR), dtype=np.float32) / 255
    return torch.from_numpy(((a - MEAN) / STD).astype(np.float32)).permute(2, 0, 1)


def read_split(root: Path, split: str) -> dict:
    name = f"instances_attributes_{split}2020.json"
    path = next((p for p in (root / name, root / "annotations" / name) if p.is_file()), None)
    if not path:
        raise FileNotFoundError(f"{name} not found under {root}")
    return json.loads(path.read_bytes())


def image_path(root: Path, split: str, name: str) -> Path | None:
    base = root.resolve()
    for folder in (["train"] if split == "train" else ["test", "val"]):
        p = (base / folder / name).resolve()
        if p.is_relative_to(base) and p.is_file():
            return p
    return None


def dhash(path: Path) -> str:
    with Image.open(path) as im:
        a = np.asarray(im.convert("L").resize((9, 8)), dtype=np.int16)
    return np.packbits(a[:, 1:] > a[:, :-1]).tobytes().hex()


def build_records(root: Path, split: str, data: dict, main_only: bool, limit: int) -> list[dict]:
    """Records grouped by image, each tagged with a perceptual hash used for leakage control."""
    by_image: dict[int, list] = {}
    for a in data["annotations"]:
        if not main_only or a["category_id"] < 27:  # ids 27+ are garment parts and decorations
            by_image.setdefault(a["image_id"], []).append(a)
    images = []
    for row in sorted(data["images"], key=lambda r: hashlib.sha256(r["file_name"].encode()).hexdigest()):
        path = image_path(root, split, row["file_name"])
        if path and row["id"] in by_image:
            images.append((path, by_image[row["id"]]))
        if limit and len(images) >= limit:
            break
    records = []
    for n, (path, anns) in enumerate(images):
        if n % 2000 == 0:
            print(f"hashing {split} images {n}/{len(images)}", flush=True)
        try:
            key = dhash(path)
        except OSError:
            continue
        records += [{"path": path, "hash": key, "bbox": a["bbox"], "category": a["category_id"],
                     "attributes": a.get("attribute_ids", [])} for a in anns if a["bbox"][2] > 1 and a["bbox"][3] > 1]
    return records


def is_dev(key: str, fraction: float = 0.1) -> bool:
    """Same-looking images hash alike, so they always land on the same side."""
    return int(hashlib.sha256(key.encode()).hexdigest()[:8], 16) / 0xFFFFFFFF < fraction


class Crops(Dataset):
    def __init__(self, records, categories: list[int], attributes: list[int], size: int, augment: bool = False, cache: Path | None = None):
        self.records, self.size, self.augment = records, size, augment
        self.side = round(size * 1.25)  # leaves room for the random scale crop
        self.cache = cache / str(self.side) if cache else None
        if self.cache:
            self.cache.mkdir(parents=True, exist_ok=True)
        self.jitter = ColorJitter(0.15, 0.15, 0.1)  # no hue shift: colour matters for some labels
        self.category = {c: i for i, c in enumerate(categories)}
        self.attribute = {a: i for i, a in enumerate(attributes)}

    def __len__(self):
        return len(self.records)

    def crop(self, r):
        """Built on first use, then read from disk instead of decoding the full photo."""
        file = None
        if self.cache:
            stat = r["path"].stat()
            key = f'{r["path"].resolve()}|{stat.st_size}|{stat.st_mtime_ns}|{r["bbox"]}'
            file = self.cache / (hashlib.sha1(key.encode()).hexdigest() + ".jpg")
            if file.is_file():
                with Image.open(file) as im:
                    return im.convert("RGB")
        x, y, w, h = r["bbox"]
        with Image.open(r["path"]) as im:
            crop = im.convert("RGB").crop((x, y, x + w, y + h))
        crop.thumbnail((self.side, self.side), Image.BILINEAR)
        if file:
            tmp = file.with_suffix(f".{os.getpid()}.tmp")
            crop.save(tmp, "JPEG", quality=95)
            os.replace(tmp, file)
        return crop

    def __getitem__(self, i):
        r = self.records[i]
        crop = self.crop(r)
        if self.augment:
            w, h = crop.size
            f = 0.88 + 0.12 * torch.rand(1).item()
            cw, ch = max(1, int(w * f)), max(1, int(h * f))
            left, top = int(torch.rand(1).item() * (w - cw + 1)), int(torch.rand(1).item() * (h - ch + 1))
            crop = self.jitter(crop.crop((left, top, left + cw, top + ch)))
            if torch.rand(1).item() < 0.5:
                crop = crop.transpose(Image.FLIP_LEFT_RIGHT)
        target = torch.zeros(len(self.attribute))
        for a in r["attributes"]:
            if a in self.attribute:
                target[self.attribute[a]] = 1
        # an empty attribute list means "not annotated", not "has none": mask it out of the loss
        return to_tensor(crop, self.size), self.category[r["category"]], target, float(bool(r["attributes"]))
