"""Gaussienne multivariée (covariance Ledoit-Wolf) et distance de Mahalanobis."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np


@dataclass
class Gaussian:
    mean: np.ndarray  # (d,)
    precision: np.ndarray  # (d, d) = inverse de la covariance « rétrécie »
    shrinkage: float  # coefficient de Ledoit-Wolf, entre 0 et 1
    n_samples: int


def fit_gaussian(x: np.ndarray) -> Gaussian:
    """Moyenne + covariance Ledoit-Wolf : Σ = (1 − α)·S + α·μ_tr·I, α estimé à partir des données."""
    from sklearn.covariance import LedoitWolf

    x = np.asarray(x, dtype=np.float64)
    lw = LedoitWolf(assume_centered=False).fit(x)
    return Gaussian(mean=lw.location_, precision=lw.precision_, shrinkage=float(lw.shrinkage_), n_samples=len(x))


def mahalanobis(g: Gaussian, x: np.ndarray) -> np.ndarray:
    """√((x − μ)ᵀ Σ⁻¹ (x − μ)) pour chaque ligne. Plus haut = plus anormal."""
    d = np.asarray(x, dtype=np.float64) - g.mean
    sq = np.einsum("ij,jk,ik->i", d, g.precision, d)
    return np.sqrt(np.clip(sq, 0.0, None))


def save_gaussian(g: Gaussian, path: Path) -> None:
    np.savez(path, mean=g.mean, precision=g.precision, shrinkage=g.shrinkage, n_samples=g.n_samples)


def load_gaussian(path: Path) -> Gaussian:
    z = np.load(path)
    return Gaussian(mean=z["mean"], precision=z["precision"], shrinkage=float(z["shrinkage"]), n_samples=int(z["n_samples"]))
