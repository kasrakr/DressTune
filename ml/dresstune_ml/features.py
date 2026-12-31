"""Frozen-encoder features for a folder of images."""
from pathlib import Path

import torch
from PIL import Image
from torch import nn
from torch.utils.data import DataLoader, Dataset

from .data import to_tensor


class Images(Dataset):
    def __init__(self, folder: Path, names: list[str], size: int):
        self.folder, self.names, self.size = folder, names, size

    def __len__(self):
        return len(self.names)

    def __getitem__(self, i):
        try:
            with Image.open(self.folder / f"{self.names[i]}.jpg") as im:
                return to_tensor(im, self.size), True
        except OSError:
            return torch.zeros(3, self.size, self.size), False


@torch.inference_mode()
def extract(predictor, folder: Path, names: list[str], workers: int) -> dict[str, torch.Tensor]:
    out, at, m = {}, 0, predictor.model
    for x, ok in DataLoader(Images(folder, names, predictor.config["image_size"]), 64, num_workers=workers):
        z = nn.functional.normalize(m.norm(m.pool(m.encoder(x.to(predictor.device))).flatten(1)), dim=1).cpu()
        for vector, good in zip(z, ok):
            if good:
                out[names[at]] = vector
            at += 1
        print(f"encoded {at}/{len(names)}", end="\r", flush=True)
    print()
    return out
