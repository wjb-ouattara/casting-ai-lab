"""Courbes pour la plateforme (module B) : ROC et histogrammes de scores, calculés à partir des scores stockés.

Lancer depuis backend/ (aucun réentraînement : on relit results/<méthode>/scores_*.csv) :
    python -m casting_lab.eval.curves                    # toutes les méthodes de results/
    python -m casting_lab.eval.curves --methods a b      # une sélection

Écrit results/<méthode>/curves.json. L'API ne fait que relire ce fichier : aucun calcul côté plateforme.
  - roc : points (FPR, TPR) sur le test, via sklearn.metrics.roc_curve (points intermédiaires colinéaires retirés) ;
  - histograms : mêmes intervalles pour Val-OK, test OK et test défectueux, sur toute l'étendue des scores
    (aucun score n'est écarté) ; les seuils viennent de metrics.json, donc de Val-OK uniquement.
    Échelle : logarithmique si tous les scores sont > 0 et que max / min > LOG_RATIO (distances de Mahalanobis,
    qui couvrent plusieurs ordres de grandeur), linéaire sinon (ex. probabilités entre 0 et 1). Le champ
    « scale » le dit, pour que le graphique l'affiche sur l'axe.
"""
from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path

import numpy as np
import pandas as pd

from casting_lab.data.splits import REPO_ROOT

log = logging.getLogger("curves")
RESULTS_DIR = REPO_ROOT / "results"
N_BINS = 40
LOG_RATIO = 20  # au-delà de ce rapport max / min (scores tous > 0), intervalles en échelle log


def roc_points(y: np.ndarray, s: np.ndarray) -> dict:
    from sklearn.metrics import roc_curve

    fpr, tpr, _ = roc_curve(y, s, drop_intermediate=True)
    return {"fpr": [round(float(x), 6) for x in fpr], "tpr": [round(float(x), 6) for x in tpr]}


def histograms(val_ok: np.ndarray, test_ok: np.ndarray, test_def: np.ndarray, n_bins: int = N_BINS) -> dict:
    allv = np.concatenate([val_ok, test_ok, test_def])
    lo, hi = float(allv.min()), float(allv.max())
    scale = "log" if lo > 0 and hi / lo > LOG_RATIO else "linear"
    if scale == "log":
        edges = np.geomspace(lo, hi, n_bins + 1)
        edges[0], edges[-1] = lo, hi  # bornes exactes : le min et le max restent dans les intervalles
    else:
        if hi <= lo:  # scores tous égaux : un seul intervalle
            hi = lo + 1.0
        edges = np.linspace(lo, hi, n_bins + 1)

    def count(v: np.ndarray) -> list[int]:
        return [int(c) for c in np.histogram(v, bins=edges)[0]]

    return {"scale": scale, "edges": [round(float(e), 6) for e in edges], "val_ok": count(val_ok),
            "test_ok": count(test_ok), "test_def": count(test_def)}


def compute_curves(val_ok: pd.DataFrame, test: pd.DataFrame, n_bins: int = N_BINS) -> dict:
    """val_ok : colonne score. test : colonnes label ('ok'/'def'), score. Un score élevé = plus anormal."""
    y = (test.label == "def").to_numpy()
    s = test.score.to_numpy(dtype=np.float64)
    return {
        "roc": roc_points(y, s),
        "histograms": histograms(val_ok.score.to_numpy(np.float64), s[~y], s[y], n_bins=n_bins),
    }


def write_curves(out: Path, val_ok: pd.DataFrame, test: pd.DataFrame) -> None:
    (out / "curves.json").write_text(json.dumps(compute_curves(val_ok, test)), encoding="utf-8")


def discover(results_dir: Path) -> list[str]:
    return sorted(p.name for p in results_dir.iterdir()
                  if (p / "scores_test.csv").exists() and (p / "scores_val_ok.csv").exists())


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--results", type=Path, default=RESULTS_DIR)
    ap.add_argument("--methods", nargs="+", help="défaut : tous les dossiers de results/ qui contiennent des scores")
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    for m in a.methods or discover(a.results):
        d = a.results / m
        write_curves(d, pd.read_csv(d / "scores_val_ok.csv"), pd.read_csv(d / "scores_test.csv"))
        log.info("écrit : %s", d / "curves.json")


if __name__ == "__main__":
    main()
