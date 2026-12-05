"""Détecteurs factices, uniquement pour tester la plateforme (jamais affichés comme des résultats)."""
from pathlib import Path

import numpy as np

from casting_lab.core.interfaces import AnomalyDetector, DetectorInfo


class _Fake(AnomalyDetector):
    NAME = "fake"

    @classmethod
    def load(cls, directory: Path) -> "AnomalyDetector":
        return cls()

    @property
    def info(self) -> DetectorInfo:
        return DetectorInfo(self.NAME, self.NAME, uses_real_defects=False, n_real_defects=0, has_anomaly_map=False)


class Constant(_Fake):
    NAME = "constant"

    def score(self, images):
        return np.full(len(images), 3.0)


class Broken(_Fake):
    NAME = "broken"

    def score(self, images):
        raise RuntimeError("panne simulée")


class NaNScore(_Fake):
    NAME = "nan"

    def score(self, images):
        return np.full(len(images), np.nan)
