"""Détecteur PatchCore chargé par la plateforme depuis artifacts/patchcore-<nom>/."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from PIL import Image

from casting_lab.core.interfaces import AnomalyDetector, DetectorInfo

from .model import PatchCore


class PatchCoreDetector(AnomalyDetector):
    def __init__(self, model: PatchCore, config: dict):
        self.model, self.config = model, config

    @classmethod
    def load(cls, directory: Path) -> "PatchCoreDetector":
        directory = Path(directory)
        config = json.loads((directory / "config.json").read_text(encoding="utf-8"))
        model = PatchCore(directory / "resnet18.pth", directory / "bank.pt", crop=bool(config.get("crop", False)))
        return cls(model, config)

    def score(self, images: list[Image.Image]) -> np.ndarray:
        return np.array([self.model.score(im) for im in images], dtype=np.float64)

    def anomaly_map(self, images: list[Image.Image]) -> np.ndarray:
        return np.stack([self.model.anomaly_map(im) for im in images])

    @property
    def info(self) -> DetectorInfo:
        return DetectorInfo(name=self.config["name"], display_name=self.config["display_name"],
                            uses_real_defects=False, n_real_defects=0, has_anomaly_map=True)
