"""Charge les méthodes disponibles sans que la plateforme importe leur code directement.

Chaque dossier artifacts/<nom>/ contient un fichier method.json :
  {"class": "casting_lab.methods.cutpaste.detector:CutPasteDetector", "threshold": 1.23}
Ajouter une méthode = déposer son dossier d'artefact. Aucun autre fichier à modifier.
"""
from __future__ import annotations

import importlib
import json
import logging
from dataclasses import dataclass
from pathlib import Path

from .interfaces import AnomalyDetector

log = logging.getLogger(__name__)


@dataclass
class LoadedMethod:
    detector: AnomalyDetector
    threshold: float | None  # None tant que l'évaluateur ne l'a pas calculé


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
        methods[det.info.name] = LoadedMethod(det, spec.get("threshold"))
        log.info("Méthode chargée : %s", det.info.name)
    return methods
