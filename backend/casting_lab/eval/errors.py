"""Analyse d'erreurs croisée (module D) : faux positifs, faux négatifs et désaccords entre méthodes.

Lancer depuis backend/ (aucun réentraînement : on relit results/<méthode>/scores_*.csv et metrics.json) :
    python -m casting_lab.eval.errors                    # toutes les méthodes de results/
    python -m casting_lab.eval.errors --methods a b      # une sélection

Écrit results/errors-v1/errors.json et report.md. L'API ne fait que relire errors.json.

Principe :
  - les seuils sont ceux de metrics.json, donc fixés sur Val-OK uniquement (jamais sur le test) ; décision
    « défectueuse » si score >= seuil, comme dans evaluate.py ;
  - une erreur se compte en images ET en pièces (groupes) : les images d'une même pièce sont des augmentations les
    unes des autres, donc 10 images fausses peuvent n'être qu'une seule pièce mal jugée ;
  - profils d'accord : pour chaque image, l'ensemble des méthodes qui se trompent. Un défaut manqué par toutes les
    méthodes n'est pas le même problème qu'un défaut manqué par une seule ;
  - les scores bruts ne sont pas comparables d'une méthode à l'autre (distances de Mahalanobis d'échelles
    différentes). Pour les mettre côte à côte, chaque score est aussi exprimé en rang parmi les scores Val-OK de sa
    méthode : la part des pièces saines de validation qui ont un score strictement inférieur.
"""
from __future__ import annotations

import argparse
import itertools
import json
import logging
from pathlib import Path

import numpy as np
import pandas as pd

from casting_lab.data.splits import REPO_ROOT

from .compare import discover, load_scores

log = logging.getLogger("errors")
RESULTS_DIR = REPO_ROOT / "results"
OUT_NAME = "errors-v1"


def load_thresholds(results_dir: Path, methods: list[str]) -> tuple[dict[str, dict[str, float]], float]:
    """Seuils de chaque méthode (metrics.json). Les mêmes taux de fausses alarmes visés doivent exister partout."""
    thresholds, main = {}, None
    for m in methods:
        metrics = json.loads((results_dir / m / "metrics.json").read_text(encoding="utf-8"))
        thresholds[m] = {k: float(v) for k, v in metrics["thresholds"].items()}
        main = metrics.get("main_fpr", main)
    common = set.intersection(*(set(t) for t in thresholds.values()))
    if not common:
        raise ValueError("aucun taux de fausses alarmes visé commun à toutes les méthodes (metrics.json)")
    return {m: {k: t[k] for k in sorted(common, key=float, reverse=True)} for m, t in thresholds.items()}, main


def val_ok_rank(val: np.ndarray, s: np.ndarray) -> np.ndarray:
    """Part des scores Val-OK strictement inférieurs à chaque score (0 = très normal, 1 = au-delà de toute la validation)."""
    v = np.sort(np.asarray(val, dtype=np.float64))
    return np.searchsorted(v, s, side="left") / len(v)


def _count(df: pd.DataFrame) -> dict:
    return {"images": int(len(df)), "groups": int(df.group_id.nunique())}


def _n(k: int, word: str) -> str:
    return f"{k} {word}{'s' if k > 1 else ''}"


def analyse(vals: pd.DataFrame, tests: pd.DataFrame, methods: list[str], thresholds: dict[str, dict[str, float]],
            main_fpr: float | None = None) -> dict:
    """vals, tests : tableaux larges de compare.load_scores (une colonne de score par méthode)."""
    y = (tests.label == "def").to_numpy()
    fprs = list(next(iter(thresholds.values())))
    wrong = {f: {m: (tests[m].to_numpy() >= thresholds[m][f]) != y for m in methods} for f in fprs}

    by_threshold = {}
    for f in fprs:
        w = wrong[f]
        per_method = {}
        for m in methods:
            fp, fn = tests[w[m] & ~y], tests[w[m] & y]
            per_method[m] = {"fp": _count(fp), "fn": _count(fn), "errors": _count(tests[w[m]])}

        # Profils : pour chaque vraie classe, combien d'images (et de pièces) sont mal jugées par exactement cet
        # ensemble de méthodes. Tous les sous-ensembles sont listés, même vides, pour que l'absence se lise.
        n_wrong = np.sum([w[m] for m in methods], axis=0)
        patterns = []
        for label, mask in (("ok", ~y), ("def", y)):
            for r in range(len(methods) + 1):
                for subset in itertools.combinations(methods, r):
                    sel = mask.copy()
                    for m in methods:
                        sel &= w[m] if m in subset else ~w[m]
                    patterns.append({"label": label, "wrong": list(subset), **_count(tests[sel])})

        by_threshold[f] = {
            "per_method": per_method,
            "patterns": patterns,
            "all_wrong": {"ok": _count(tests[(n_wrong == len(methods)) & ~y]),
                          "def": _count(tests[(n_wrong == len(methods)) & y])},
            "disagreement": _count(tests[(n_wrong > 0) & (n_wrong < len(methods))]),
            "all_right": _count(tests[n_wrong == 0]),
        }

    # Cas : les images mal jugées par au moins une méthode, à au moins un seuil. Les autres ne sont que comptées.
    any_wrong = np.any([wrong[f][m] for f in fprs for m in methods], axis=0)
    ranks = {m: val_ok_rank(vals[m].to_numpy(), tests[m].to_numpy()) for m in methods}
    cases = []
    for i in np.flatnonzero(any_wrong):
        r = tests.iloc[i]
        cases.append({
            "path": r.path,
            "label": r.label,
            "group_id": int(r.group_id),
            "collection": str(r.get("collection", "")),
            "scores": {m: round(float(tests[m].iat[i]), 6) for m in methods},
            "val_ok_rank": {m: round(float(ranks[m][i]), 4) for m in methods},
            "wrong": {f: [m for m in methods if wrong[f][m][i]] for f in fprs},
        })
    cases.sort(key=lambda c: (c["label"], c["path"]))

    return {
        "methods": methods,
        "main_fpr": main_fpr,
        "fprs": fprs,
        "thresholds": thresholds,
        "decision_rule": "défectueuse si score >= seuil ; seuils fixés sur Val-OK (metrics.json)",
        "counts": {
            "test_ok": _count(tests[~y]),
            "test_def": _count(tests[y]),
        },
        "by_threshold": by_threshold,
        "cases": cases,
    }


def write_report(out: Path, res: dict) -> None:
    out.mkdir(parents=True, exist_ok=True)
    (out / "errors.json").write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
    c = res["counts"]
    lines = [
        "# Analyse d'erreurs croisée — test v1",
        "",
        "Calculée par `casting_lab.eval.errors` à partir des `results/*/scores_*.csv` et des seuils de `metrics.json`",
        "(fixés sur Val-OK uniquement). Décision « défectueuse » si score >= seuil.",
        f"Test : {c['test_ok']['images']} images OK ({c['test_ok']['groups']} pièces), "
        f"{c['test_def']['images']} défectueuses ({c['test_def']['groups']} pièces).",
        "Une erreur se compte en images et en pièces : les images d'une même pièce sont des augmentations.",
        "",
    ]
    for f in res["fprs"]:
        b = res["by_threshold"][f]
        main = " (seuil de la plateforme)" if res["main_fpr"] is not None and float(f) == res["main_fpr"] else ""
        lines += [f"## Seuil visant {100 * float(f):g} % de fausses alarmes sur Val-OK{main}", "",
                  "| méthode | faux positifs (images / pièces) | faux négatifs (images / pièces) |", "|---|---|---|"]
        for m in res["methods"]:
            p = b["per_method"][m]
            lines.append(f"| {m} | {p['fp']['images']} / {p['fp']['groups']} | {p['fn']['images']} / {p['fn']['groups']} |")
        aw = b["all_wrong"]
        lines += [
            "",
            f"- Bien jugées par toutes les méthodes : {_n(b['all_right']['images'], 'image')}.",
            f"- Désaccord (au moins une méthode se trompe, pas toutes) : {_n(b['disagreement']['images'], 'image')} "
            f"({_n(b['disagreement']['groups'], 'pièce')}).",
            f"- Fausses alarmes de toutes les méthodes : {_n(aw['ok']['images'], 'image')} "
            f"({_n(aw['ok']['groups'], 'pièce')}).",
            f"- Défauts manqués par toutes les méthodes : {_n(aw['def']['images'], 'image')} "
            f"({_n(aw['def']['groups'], 'pièce')}).",
            "",
            "| vraie classe | méthodes qui se trompent | images | pièces |",
            "|---|---|---|---|",
        ]
        for p in b["patterns"]:
            if p["wrong"] and p["images"]:
                lines.append(f"| {p['label']} | {', '.join(p['wrong'])} | {p['images']} | {p['groups']} |")
        lines.append("")
    (out / "report.md").write_text("\n".join(lines), encoding="utf-8")


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--results", type=Path, default=RESULTS_DIR)
    ap.add_argument("--methods", nargs="+", help="défaut : tous les dossiers de results/ qui contiennent des scores")
    ap.add_argument("--out", type=Path, default=None, help=f"défaut : results/{OUT_NAME}")
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    methods = a.methods or discover(a.results)
    if not methods:
        raise SystemExit("Aucune méthode évaluée dans results/.")
    vals, tests = load_scores(a.results, methods)
    first = pd.read_csv(a.results / methods[0] / "scores_test.csv").sort_values("path").reset_index(drop=True)
    if "collection" in first:
        tests["collection"] = first.collection.astype(str).to_numpy()
    thresholds, main_fpr = load_thresholds(a.results, methods)
    res = analyse(vals, tests, methods, thresholds, main_fpr)
    out = a.out or a.results / OUT_NAME
    write_report(out, res)
    for f in res["fprs"]:
        for m in methods:
            p = res["by_threshold"][f]["per_method"][m]
            log.info("@%s %s : %d FP (%s), %d FN (%s)", f, m, p["fp"]["images"], _n(p["fp"]["groups"], "pièce"),
                     p["fn"]["images"], _n(p["fn"]["groups"], "pièce"))
    log.info("%d cas d'erreur · écrit : %s", len(res["cases"]), out)


if __name__ == "__main__":
    main()
