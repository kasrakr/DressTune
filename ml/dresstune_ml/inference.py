from pathlib import Path

import torch
from PIL import Image

from .data import to_tensor
from .model import GarmentNet, pick_device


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
                "attributes": sorted(found, key=lambda x: -x["confidence"])[:10]}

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
