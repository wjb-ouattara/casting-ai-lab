"""Détecteur chargé par la plateforme (registry) depuis artifacts/baseline-resnet18-maha/."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from PIL import Image

from casting_lab.core.interfaces import AnomalyDetector, DetectorInfo

from .gaussian import Gaussian, load_gaussian, mahalanobis


def _default_features():
    from .features import ResNet18Features

    return ResNet18Features()


class BaselineMahaDetector(AnomalyDetector):
    # Remplaçable dans les tests pour éviter de télécharger les poids ImageNet.
    feature_factory = staticmethod(_default_features)

    def __init__(self, gaussian: Gaussian, config: dict, features=None):
        self.gaussian = gaussian
        self.config = config
        self.features = features if features is not None else self.feature_factory()

    @classmethod
    def load(cls, directory: Path) -> "BaselineMahaDetector":
        directory = Path(directory)
        config = json.loads((directory / "config.json").read_text(encoding="utf-8"))
        return cls(load_gaussian(directory / "gaussian.npz"), config)

    def score(self, images: list[Image.Image]) -> np.ndarray:
        return mahalanobis(self.gaussian, self.features(images))

    @property
    def info(self) -> DetectorInfo:
        return DetectorInfo(
            name=self.config["name"],
            display_name=self.config["display_name"],
            uses_real_defects=False,
            n_real_defects=0,
            has_anomaly_map=False,
        )
