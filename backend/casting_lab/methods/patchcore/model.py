"""Calcul PatchCore du membre 1 (runs/patchcore/patchcore-prod/patchcore.py), repris à l'identique en classe."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F
from PIL import Image

GRID = 28  # patchs par côté (sortie de layer2 pour une entrée 224×224)
DIM = 384  # 128 (layer2) + 256 (layer3)
BLUR_SIGMA = 4


class PatchCore:
    def __init__(self, backbone_weights: Path, bank_file: Path | None, device: str = "cpu"):
        """bank_file None : extraction de patchs seulement (construction de la banque, fit.py)."""
        from torchvision import models, transforms

        self.device = device
        self.transform = transforms.Compose([
            transforms.Resize((224, 224)),
            transforms.ToTensor(),
            transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
        ])
        model = models.resnet18()
        # weights_only : un fichier de poids ne doit pas pouvoir exécuter de code au chargement.
        model.load_state_dict(torch.load(backbone_weights, map_location="cpu", weights_only=True))
        self.model = model.eval().requires_grad_(False).to(device)
        self.bank = None
        if bank_file is not None:
            bank = torch.load(bank_file, map_location="cpu", weights_only=True)
            if not isinstance(bank, torch.Tensor) or bank.ndim != 2 or bank.shape[1] != DIM:
                raise ValueError(f"banque inattendue : {getattr(bank, 'shape', type(bank))}, attendu (N, {DIM})")
            self.bank = bank.float().to(device)

    @torch.no_grad()
    def patches(self, images: list[Image.Image]) -> torch.Tensor:
        """(N, 784, 384) : patchs de chaque image (layer2 + layer3 lissés, layer3 ramené en 28×28)."""
        x = torch.stack([self.transform(im.convert("RGB")) for im in images]).to(self.device)
        m = self.model
        x = m.maxpool(m.relu(m.bn1(m.conv1(x))))
        f2 = m.layer2(m.layer1(x))
        f3 = m.layer3(f2)
        f2 = F.avg_pool2d(f2, kernel_size=3, stride=1, padding=1)
        f3 = F.avg_pool2d(f3, kernel_size=3, stride=1, padding=1)
        f3 = F.interpolate(f3, size=(GRID, GRID), mode="bilinear", align_corners=False)
        return torch.cat([f2, f3], dim=1).permute(0, 2, 3, 1).reshape(len(images), -1, DIM)

    @torch.no_grad()
    def patch_distances(self, image: Image.Image) -> torch.Tensor:
        """(28, 28) : distance de chaque patch au plus proche patch sain de la banque."""
        return torch.cdist(self.patches([image])[0], self.bank).min(dim=1).values.reshape(GRID, GRID)

    def score(self, image: Image.Image) -> float:
        return float(self.patch_distances(image).max())

    def anomaly_map(self, image: Image.Image) -> np.ndarray:
        """(H, W) aux dimensions de l'image : distances des patchs interpolées puis lissées."""
        import cv2

        d = self.patch_distances(image)[None, None]
        w, h = image.size
        amap = F.interpolate(d, size=(h, w), mode="bilinear", align_corners=False)[0, 0].cpu().numpy()
        return cv2.GaussianBlur(amap, (0, 0), sigmaX=BLUR_SIGMA)
