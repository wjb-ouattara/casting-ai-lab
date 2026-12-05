"""Contrat commun que chaque méthode (CutPaste, PatchCore, ResNet18) doit respecter.

Règles :
- score() renvoie un float par image ; plus haut = plus anormal.
- Le seuil n'appartient pas à la méthode : il est calculé par l'évaluateur
  (quantile des scores de pièces saines, à un taux de fausses alarmes cible)
  et enregistré dans artifacts/<méthode>/<version>/threshold.json.
- anomaly_map() renvoie None si la méthode ne sait pas localiser (ResNet18).
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image


@dataclass(frozen=True)
class DetectorInfo:
    name: str                # ex. "cutpaste-3way"
    display_name: str        # ex. "CutPaste (3-way)"
    uses_real_defects: bool  # False pour CutPaste et PatchCore
    n_real_defects: int      # 0, ou k pour ResNet18
    has_anomaly_map: bool


class AnomalyDetector(ABC):
    @abstractmethod
    def score(self, images: list[Image.Image]) -> np.ndarray:
        """Un score float par image (forme (N,)). Le prétraitement se fait ici."""

    def anomaly_map(self, images: list[Image.Image]) -> np.ndarray | None:
        """(N, H, W) aux dimensions d'origine, ou None si non disponible."""
        return None

    @classmethod
    @abstractmethod
    def load(cls, directory: Path) -> "AnomalyDetector":
        """Charge poids + config depuis un dossier d'artefact."""

    @property
    @abstractmethod
    def info(self) -> DetectorInfo: ...
