"""Shared encoder with two heads: one category (softmax), many independent attributes (sigmoid)."""
import torch
from torch import nn
from torchvision.models import MobileNet_V3_Large_Weights, mobilenet_v3_large


class GarmentNet(nn.Module):
    def __init__(self, arch: str, categories: int, attributes: int, pretrained: bool = False):
        super().__init__()
        if arch == "small":  # from-scratch baseline
            layers, c = [], 3
            for out in (32, 64, 128, 256):
                layers += [nn.Conv2d(c, out, 3, 2, 1, bias=False), nn.BatchNorm2d(out), nn.ReLU()]
                c = out
            self.encoder, width = nn.Sequential(*layers), c
        elif arch == "mobilenet":
            weights = MobileNet_V3_Large_Weights.DEFAULT if pretrained else None
            self.encoder, width = mobilenet_v3_large(weights=weights).features, 960
        else:
            raise ValueError(f"unknown arch {arch}")
        self.pool = nn.AdaptiveAvgPool2d(1)
        self.drop = nn.Dropout(0.2)
        self.category = nn.Linear(width, categories)
        self.attribute = nn.Linear(width, attributes)

    def forward(self, x: torch.Tensor):
        z = self.drop(self.pool(self.encoder(x)).flatten(1))
        return self.category(z), self.attribute(z)


def pick_device(name: str = "auto") -> torch.device:
    if name != "auto":
        return torch.device(name)
    if torch.cuda.is_available():
        return torch.device("cuda")
    return torch.device("mps" if torch.backends.mps.is_available() else "cpu")
