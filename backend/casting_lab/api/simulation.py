"""Routes de la simulation (chaîne d'inspection) : de vraies photos du jeu de test, analysées en direct.

Principe (décision du 12 décembre 2026) : la scène 3D n'est qu'une mise en scène. Ce qui est analysé, c'est une vraie
photo du TEST figé (jamais d'entraînement ni de validation), chargée avec la même convention que l'évaluation
(load_image) : les scores sont donc ceux de results/*/scores_test.csv.

Sécurité : le navigateur ne donne jamais de chemin de fichier, seulement un numéro de ligne du jeu de test.
"""
from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Callable, Literal

import numpy as np
import pandas as pd
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from PIL import Image
from pydantic import BaseModel

from casting_lab.data.splits import RAW_DIR, SPLITS_DIR, load_image, load_manifest, subset

log = logging.getLogger(__name__)
SPLIT_VERSION = "v1"


class _State:
    test: pd.DataFrame | None = None
    raw_dir: Path | None = None
    reason: str | None = "jeu de test non chargé"


STATE = _State()
_rng = np.random.default_rng()


def load_test_set() -> None:
    """Lit le jeu de test figé au démarrage. En cas d'échec, seules les routes de simulation sont indisponibles."""
    raw_dir = Path(os.environ.get("CASTING_RAW", RAW_DIR))
    splits_dir = Path(os.environ.get("CASTING_SPLITS", SPLITS_DIR))
    STATE.test, STATE.raw_dir, STATE.reason = None, raw_dir, None
    try:
        test = subset(load_manifest(SPLIT_VERSION, splits_dir), "test")
    except Exception as err:
        STATE.reason = f"manifeste des splits {SPLIT_VERSION} illisible ({type(err).__name__})"
        log.warning("simulation indisponible : %s", STATE.reason)
        return
    if test.empty:
        STATE.reason = "le jeu de test du manifeste est vide"
        return
    missing = [p for p in test.path[:5] if not (raw_dir / p).is_file()]
    if missing:
        STATE.reason = f"images du dataset absentes de {raw_dir}"
        log.warning("simulation indisponible : %s", STATE.reason)
        return
    STATE.test = test.sort_values("path").reset_index(drop=True)[["path", "label", "group_id", "collection"]]


def sample_ids() -> dict[str, int]:
    """Chemin d'une image du test → son numéro (sample_id). Vide si le jeu de test n'est pas chargé."""
    t = STATE.test
    return {} if t is None else {p: i for i, p in enumerate(t.path)}


def unload() -> None:
    STATE.test, STATE.reason = None, "jeu de test non chargé"


def _test() -> pd.DataFrame:
    if STATE.test is None:
        raise HTTPException(status_code=503, detail=f"Simulation indisponible : {STATE.reason}.")
    return STATE.test


def _row(sample_id: int) -> pd.Series:
    test = _test()
    if not 0 <= sample_id < len(test):
        raise HTTPException(status_code=404, detail=f"Pièce {sample_id} inconnue (0 à {len(test) - 1}).")
    return test.iloc[sample_id]


class StatusOut(BaseModel):
    available: bool
    reason: str | None
    split_version: str
    n_test: int
    n_ok: int
    n_def: int


class SampleOut(BaseModel):
    sample_id: int
    filename: str
    label: str  # vraie étiquette : "ok" ou "def"
    group_id: int
    collection: str


def _sample(i: int, r: pd.Series) -> SampleOut:
    return SampleOut(sample_id=i, filename=Path(r.path).name, label=r.label, group_id=int(r.group_id),
                     collection=str(r.collection))


def build_router(run_methods: Callable[[Image.Image], list], result_model: type[BaseModel]) -> APIRouter:
    """run_methods et le schéma des résultats viennent de main.py (même calcul que /api/inspect)."""
    router = APIRouter(prefix="/api/simulation", tags=["simulation"])

    class SimInspectOut(SampleOut):
        width: int
        height: int
        results: list[result_model]  # type: ignore[valid-type]

    @router.get("/status", response_model=StatusOut)
    def status() -> StatusOut:
        t = STATE.test
        n_def = 0 if t is None else int((t.label == "def").sum())
        return StatusOut(available=t is not None, reason=STATE.reason, split_version=SPLIT_VERSION,
                         n_test=0 if t is None else len(t), n_ok=0 if t is None else len(t) - n_def, n_def=n_def)

    @router.get("/sample", response_model=SampleOut)
    def sample(label: Literal["any", "ok", "def"] = "any") -> SampleOut:
        test = _test()
        idx = np.arange(len(test)) if label == "any" else np.flatnonzero(test.label.to_numpy() == label)
        if len(idx) == 0:
            raise HTTPException(status_code=404, detail=f"Aucune pièce « {label} » dans le jeu de test.")
        i = int(_rng.choice(idx))
        return _sample(i, test.iloc[i])

    @router.get("/image/{sample_id}")
    def image(sample_id: int) -> FileResponse:
        r = _row(sample_id)
        return FileResponse(STATE.raw_dir / r.path)

    @router.post("/inspect/{sample_id}", response_model=SimInspectOut)
    def inspect(sample_id: int) -> SimInspectOut:
        r = _row(sample_id)
        try:
            img = load_image(r.path, STATE.raw_dir)
        except OSError:
            log.exception("image illisible : %s", r.path)
            raise HTTPException(status_code=500, detail="Image du dataset illisible (détail dans le journal de l'API).")
        return SimInspectOut(**_sample(sample_id, r).model_dump(), width=img.width, height=img.height,
                             results=run_methods(img))

    return router
