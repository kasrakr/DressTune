from pathlib import Path

import torch
from PIL import Image

from .data import to_tensor
from .model import GarmentNet, pick_device


# Fashionpedia gives these categories no attributes, so the attribute head was never trained on them.
NO_ATTRIBUTES = {"glasses", "hat", "headband, head covering, hair accessory", "tie", "glove", "watch", "belt",
                 "leg warmer", "tights, stockings", "sock", "shoe", "bag, wallet", "scarf", "umbrella"}


def usable(category: str, found: list[dict]) -> list[dict]:
    """No attributes for unannotated categories, and only the strongest of contradicting ones."""
    if category in NO_ATTRIBUTES:
        return []
    kept, groups = [], set()
    for item in sorted(found, key=lambda x: -x["confidence"]):
        name = item["name"]
        group = "waist" if name.endswith(" waist") else "fit" if name.endswith("(fit)") else "surface" if name in ("plain (pattern)", "printed") else None
        if group not in groups:
            kept.append(item)
        if group:
            groups.add(group)
    return kept[:10]


class Predictor:
    def __init__(self, checkpoint: Path, device: str = "auto"):
        self.device = pick_device(device)
        state = torch.load(checkpoint, map_location=self.device, weights_only=True)
        self.config, self.labels = state["config"], state["labels"]
        self.thresholds, self.temperature = state["thresholds"], state["temperature"]
        self.model = GarmentNet(self.config["arch"], len(self.labels["categories"]), len(self.labels["attributes"])).to(self.device)
        self.model.load_state_dict(state["model"])
        self.model.eval()

    @torch.inference_mode()
    def predict(self, image: Image.Image) -> dict:
        logits, attrs = self.model(to_tensor(image, self.config["image_size"])[None].to(self.device))
        probs = (logits[0] / self.temperature).softmax(0)
        top = probs.topk(min(3, len(probs)))
        found = [{"name": n, "confidence": float(p)} for n, p, t in
                 zip(self.labels["attributes"], attrs[0].sigmoid().tolist(), self.thresholds) if p >= t]
        return {"categories": [{"name": self.labels["categories"][i], "confidence": p} for p, i in zip(top.values.tolist(), top.indices.tolist())],
                "attributes": usable(self.labels["categories"][int(top.indices[0])], found)}

    def grad_cam(self, image: Image.Image):
        """Coarse map of the areas that raised the top category score. Not proof of the model's reasoning."""
        x = to_tensor(image, self.config["image_size"])[None].to(self.device)
        with torch.enable_grad():
            feature = self.model.encoder(x).detach().requires_grad_(True)
            z = self.model.norm(self.model.pool(feature).flatten(1))
            self.model.category(z)[0].max().backward()
        cam = (feature.grad.mean((2, 3), keepdim=True) * feature).sum(1)[0].relu()
        cam = (cam / cam.max().clamp(min=1e-8)).detach().cpu().numpy()
        side = max(image.size)
        square = Image.fromarray((cam * 255).astype("uint8")).resize((side, side), Image.BILINEAR)
        left, top = (side - image.width) // 2, (side - image.height) // 2
        return square.crop((left, top, left + image.width, top + image.height))  # undo the padding

    @torch.inference_mode()
    def embed(self, image: Image.Image) -> list[float]:
        """Unit-length encoder features, for visual similarity."""
        x = to_tensor(image, self.config["image_size"])[None].to(self.device)
        z = self.model.norm(self.model.pool(self.model.encoder(x)).flatten(1))
        return torch.nn.functional.normalize(z, dim=1)[0].cpu().tolist()
