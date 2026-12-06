"""Détecteur CutPaste chargé par la plateforme depuis artifacts/cutpaste-<variante>/."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from PIL import Image

from casting_lab.core.interfaces import AnomalyDetector, DetectorInfo
from casting_lab.methods.baseline_maha.gaussian import Gaussian, load_gaussian, mahalanobis


class CutPasteDetector(AnomalyDetector):
    def __init__(self, gaussian: Gaussian, config: dict, features):
        self.gaussian, self.config, self.features = gaussian, config, features

    @classmethod
    def load(cls, directory: Path) -> "CutPasteDetector":
        from .model import CutPasteFeatures, load_model

        directory = Path(directory)
        config = json.loads((directory / "config.json").read_text(encoding="utf-8"))
        model = load_model(directory / "weights.pt", n_classes=config["n_classes"])
        return cls(load_gaussian(directory / "gaussian.npz"), config, CutPasteFeatures(model))

    def score(self, images: list[Image.Image]) -> np.ndarray:
        return mahalanobis(self.gaussian, self.features(images))

    @property
    def info(self) -> DetectorInfo:
        return DetectorInfo(name=self.config["name"], display_name=self.config["display_name"],
                            uses_real_defects=False, n_real_defects=0, has_anomaly_map=False)
