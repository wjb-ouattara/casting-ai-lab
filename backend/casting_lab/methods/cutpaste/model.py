"""Réseau CutPaste : ResNet-18 + tête MLP + classifieur, et extracteur de caractéristiques pour la plateforme."""
from __future__ import annotations

import numpy as np
import torch
from PIL import Image
from torch import nn
from torchvision import transforms
from torchvision.models import ResNet18_Weights, resnet18

from casting_lab.data.splits import to_gray3

IMG_SIZE = 256  # vérifié dans l'article : « We train a model on 256x256 image »
MEAN, STD = [0.485, 0.456, 0.406], [0.229, 0.224, 0.225]


def preprocess(size: int = IMG_SIZE) -> transforms.Compose:
    return transforms.Compose([transforms.Resize((size, size)), transforms.ToTensor(), transforms.Normalize(MEAN, STD)])


class CutPasteNet(nn.Module):
    """ResNet-18 (avgpool, 512 d) -> tête MLP (dimensions non précisées par l'article : notre choix) -> classifieur."""

    def __init__(self, n_classes: int, pretrained: bool = True, head_dims=(512, 128)):
        super().__init__()
        backbone = resnet18(weights=ResNet18_Weights.IMAGENET1K_V1 if pretrained else None)
        backbone.fc = nn.Identity()
        self.backbone = backbone
        layers, d = [], 512
        for h in head_dims:
            layers += [nn.Linear(d, h), nn.BatchNorm1d(h), nn.ReLU(inplace=True)]
            d = h
        self.head = nn.Sequential(*layers)
        self.classifier = nn.Linear(d, n_classes)

    def forward(self, x: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
        feats = self.backbone(x)  # représentation utilisée pour la gaussienne
        return feats, self.classifier(self.head(feats))


class CutPasteFeatures:
    """Appelable : liste d'images PIL -> (N, 512) float32, avec le backbone entraîné. CPU par défaut."""

    dim = 512

    def __init__(self, model: CutPasteNet, device: str = "cpu", size: int = IMG_SIZE):
        self.model = model.to(device).eval()
        self.device = device
        self.prep = preprocess(size)

    def __call__(self, images: list[Image.Image]) -> np.ndarray:
        x = torch.stack([self.prep(to_gray3(im)) for im in images]).to(self.device)
        with torch.inference_mode():
            return self.model.backbone(x).cpu().numpy().astype(np.float32)

    def extract(self, images_iter, n: int, batch: int = 64) -> np.ndarray:
        out, buf = [], []
        for k, im in enumerate(images_iter, 1):
            buf.append(im)
            if len(buf) == batch or k == n:
                out.append(self(buf))
                buf = []
        return np.concatenate(out) if out else np.zeros((0, self.dim), np.float32)


def load_model(weights_path, n_classes: int, device: str = "cpu") -> CutPasteNet:
    model = CutPasteNet(n_classes=n_classes, pretrained=False)
    model.load_state_dict(torch.load(weights_path, map_location=device, weights_only=True))
    return model.to(device).eval()
