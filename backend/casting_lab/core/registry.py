"""Charge les méthodes disponibles sans que la plateforme importe leur code directement.

Chaque dossier artifacts/<nom>/ contient un fichier method.json :
  {"class": "casting_lab.methods.cutpaste.detector:CutPasteDetector", "threshold": 1.23}
Ajouter une méthode = déposer son dossier d'artefact. Aucun autre fichier à modifier.

Fichier optionnel : val_ok_scores.npy (scores des pièces saines de validation, écrits par l'évaluation).
S'il est présent, la plateforme affiche leur distribution et le percentile de chaque score.
"""
from __future__ import annotations

import importlib
import json
import logging
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .interfaces import AnomalyDetector

log = logging.getLogger(__name__)


@dataclass
class LoadedMethod:
    detector: AnomalyDetector
    threshold: float | None  # None tant que l'évaluateur ne l'a pas calculé
    val_ok_scores: np.ndarray | None = None  # None si l'artefact ne fournit pas val_ok_scores.npy


def _import_class(path: str) -> type[AnomalyDetector]:
    module_name, class_name = path.split(":")
    return getattr(importlib.import_module(module_name), class_name)


def load_methods(artifacts_dir: Path) -> dict[str, LoadedMethod]:
    methods: dict[str, LoadedMethod] = {}
    if not artifacts_dir.exists():
        return methods
    for spec_file in sorted(artifacts_dir.glob("*/method.json")):
        try:  # JSON mal formé, clé absente, import ou chargement raté : la méthode est ignorée
            spec = json.loads(spec_file.read_text(encoding="utf-8"))
            cls = _import_class(spec["class"])
            det = cls.load(spec_file.parent)
        except Exception:  # une méthode cassée ne doit pas bloquer les autres
            log.exception("Échec du chargement de %s", spec_file.parent.name)
            continue
        val_ok = None
        val_file = spec_file.parent / "val_ok_scores.npy"
        if val_file.exists():
            try:
                val_ok = np.asarray(np.load(val_file), dtype=np.float64).ravel()
                val_ok = val_ok[np.isfinite(val_ok)]
            except Exception:  # fichier illisible : la méthode reste utilisable, sans distribution
                log.exception("val_ok_scores.npy illisible pour %s", spec_file.parent.name)
                val_ok = None
        methods[det.info.name] = LoadedMethod(det, spec.get("threshold"), val_ok if val_ok is not None and len(val_ok) else None)
        log.info("Méthode chargée : %s", det.info.name)
    return methods
