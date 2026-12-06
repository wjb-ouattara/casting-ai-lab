"""Extracteur de caractéristiques : ResNet18 ImageNet gelé, sortie de l'avgpool (512 dimensions)."""
from __future__ import annotations

import logging

import numpy as np
from PIL import Image

from casting_lab.data.splits import to_gray3

log = logging.getLogger(__name__)
FEATURES_ID = "resnet18-IMAGENET1K_V1-avgpool-224"


class ResNet18Features:
    """Appelable : liste d'images PIL -> tableau (N, 512) float32. Prétraitement interne, CPU."""

    dim = 512

    def __init__(self):
        import torch
        from torchvision import transforms
        from torchvision.models import ResNet18_Weights, resnet18

        self.torch = torch
        model = resnet18(weights=ResNet18_Weights.IMAGENET1K_V1)
        model.fc = torch.nn.Identity()  # on garde la sortie de l'avgpool
        self.model = model.eval()
        self.prep = transforms.Compose([
            transforms.Resize((224, 224)),
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
        ])

    def __call__(self, images: list[Image.Image]) -> np.ndarray:
        x = self.torch.stack([self.prep(to_gray3(im)) for im in images])
        with self.torch.inference_mode():
            return self.model(x).numpy().astype(np.float32)

    def extract(self, images_iter, n: int, batch: int = 64) -> np.ndarray:
        """Caractéristiques de n images fournies par un itérateur, par lots."""
        out, buf = [], []
        for k, im in enumerate(images_iter, 1):
            buf.append(im)
            if len(buf) == batch or k == n:
                out.append(self(buf))
                buf = []
                if len(out) % 10 == 0:
                    log.info("caractéristiques : %d / %d", k, n)
        return np.concatenate(out) if out else np.zeros((0, self.dim), np.float32)
