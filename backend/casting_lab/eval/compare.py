"""Comparaison appariée des méthodes : bootstrap par groupe, mêmes tirages pour toutes les méthodes.

Lancer depuis backend/ :
    python -m casting_lab.eval.compare                       # toutes les méthodes de results/
    python -m casting_lab.eval.compare --methods a b c       # une sélection

Principe :
  - à chaque tirage, on rééchantillonne UNE fois les groupes (Val-OK, test OK, test défectueux séparément, comme
    dans evaluate.py) et on applique ce même échantillon à toutes les méthodes ;
  - pour chaque paire (A, B), on calcule la différence B − A sur ce tirage ; l'intervalle des différences dit si
    l'écart est significatif (il exclut 0) ou non concluant (il contient 0) ;
  - comparaisons multiples : correction de Bonferroni, niveau 1 − alpha / nombre de paires pour chaque intervalle ;
  - métrique principale : AUROC. Secondaires : PR-AUC, rappel et taux de fausses alarmes au seuil de la plateforme
    (seuil réestimé sur le Val-OK du tirage, propre à chaque méthode).
Le bootstrap par groupe est préféré au test de DeLong, qui suppose des images indépendantes (faux ici : les images
d'une même pièce sont des augmentations les unes des autres).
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

from .evaluate import effective_groups, ranking_metrics, rates_at, threshold_at_fpr

log = logging.getLogger("compare")
RESULTS_DIR = REPO_ROOT / "results"
METRICS = ("auroc", "pr_auc", "recall", "fpr")
LABELS = {"auroc": "AUROC", "pr_auc": "PR-AUC", "recall": "rappel (TPR)", "fpr": "taux de fausses alarmes (FPR)"}


def load_scores(results_dir: Path, methods: list[str]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Tableaux larges : une ligne par image, une colonne de score par méthode. Vérifie l'appariement."""
    vals, tests = None, None
    for m in methods:
        v = pd.read_csv(results_dir / m / "scores_val_ok.csv").sort_values("path").reset_index(drop=True)
        t = pd.read_csv(results_dir / m / "scores_test.csv").sort_values("path").reset_index(drop=True)
        if vals is None:
            vals, tests = v[["path", "group_id"]].copy(), t[["path", "label", "group_id"]].copy()
        else:
            for name, ref, new, cols in (("Val-OK", vals, v, ["path", "group_id"]),
                                         ("test", tests, t, ["path", "label", "group_id"])):
                if len(ref) != len(new) or not all((ref[c].to_numpy() == new[c].to_numpy()).all() for c in cols):
                    raise ValueError(f"{m} : images, étiquettes ou groupes du {name} différents de {methods[0]} : "
                                     "comparaison appariée impossible")
        vals[m], tests[m] = v.score.to_numpy(np.float64), t.score.to_numpy(np.float64)
    return vals, tests


def _metrics(y: np.ndarray, s: np.ndarray, val: np.ndarray, fpr: float) -> dict:
    r = ranking_metrics(y, s)
    at = rates_at(y, s, threshold_at_fpr(val, fpr))
    return {"auroc": r["auroc"], "pr_auc": r["pr_auc"], "recall": at["recall_tpr"], "fpr": at["fpr"]}


def _group_index(groups: np.ndarray, rows: np.ndarray) -> list[np.ndarray]:
    """Pour chaque groupe présent dans rows : les indices (dans le tableau complet) de ses images."""
    g = groups[rows]
    return [rows[g == k] for k in np.unique(g)]


def paired_bootstrap(vals: pd.DataFrame, tests: pd.DataFrame, methods: list[str], n_boot: int = 1000,
                     seed: int = 2026, fpr: float = 0.05, alpha: float = 0.05) -> dict:
    y = (tests.label == "def").to_numpy()
    val_g = _group_index(vals.group_id.to_numpy(), np.arange(len(vals)))
    ok_g = _group_index(tests.group_id.to_numpy(), np.flatnonzero(~y))
    def_g = _group_index(tests.group_id.to_numpy(), np.flatnonzero(y))

    observed = {m: _metrics(y, tests[m].to_numpy(), vals[m].to_numpy(), fpr) for m in methods}
    draws = {m: {k: np.empty(n_boot) for k in METRICS} for m in methods}
    rng = np.random.default_rng(seed)
    for b in range(n_boot):
        vi = np.concatenate([val_g[i] for i in rng.integers(0, len(val_g), len(val_g))])
        ti = np.concatenate([ok_g[i] for i in rng.integers(0, len(ok_g), len(ok_g))]
                            + [def_g[i] for i in rng.integers(0, len(def_g), len(def_g))])
        for m in methods:
            for k, v in _metrics(y[ti], tests[m].to_numpy()[ti], vals[m].to_numpy()[vi], fpr).items():
                draws[m][k][b] = v

    pairs = list(itertools.combinations(methods, 2))
    level = 1 - alpha / max(1, len(pairs))
    lo, hi = 100 * (1 - level) / 2, 100 * (1 + level) / 2
    out_pairs = []
    for a, bm in pairs:
        entry = {"a": a, "b": bm, "difference": "b - a", "metrics": {}}
        for k in METRICS:
            d = draws[bm][k] - draws[a][k]
            entry["metrics"][k] = {
                "observed": observed[bm][k] - observed[a][k],
                "ci": [float(np.nanpercentile(d, lo)), float(np.nanpercentile(d, hi))],
                "share_b_greater": float(np.mean(d > 0)),
                "share_equal": float(np.mean(d == 0)),
            }
        out_pairs.append(entry)
    return {
        "methods": methods, "observed": observed, "pairs": out_pairs, "n_boot": n_boot, "seed": seed,
        "platform_fpr": fpr, "alpha_global": alpha, "n_pairs": len(pairs), "ci_level_per_pair": level,
        "correction": "Bonferroni",
        "counts": {
            "val_ok_images": int(len(vals)), "val_ok_groups": len(val_g),
            "val_ok_effective_groups": round(effective_groups(vals.group_id), 1),
            "test_ok_images": int((~y).sum()), "test_ok_groups": len(ok_g),
            "test_ok_effective_groups": round(effective_groups(tests.group_id[~y]), 1),
            "test_def_images": int(y.sum()), "test_def_groups": len(def_g),
        },
    }


def verdict(ci: list[float]) -> str:
    if ci[0] > 0:
        return "B meilleur (significatif)"
    if ci[1] < 0:
        return "A meilleur (significatif)"
    return "non concluant"


def _verdict_fpr(ci: list[float]) -> str:
    """Pour le taux de fausses alarmes, plus bas est meilleur."""
    if ci[1] < 0:
        return "B meilleur (significatif)"
    if ci[0] > 0:
        return "A meilleur (significatif)"
    return "non concluant"


def write_report(out: Path, res: dict) -> None:
    out.mkdir(parents=True, exist_ok=True)
    (out / "paired_bootstrap.json").write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    lvl = 100 * res["ci_level_per_pair"]
    c = res["counts"]
    pct = {"recall", "fpr"}

    def f(k, x):
        return f"{100 * x:+.1f} pts" if k in pct else f"{x:+.3f}"

    lines = [
        "# Comparaison appariée des méthodes — test v1",
        "",
        "Calculée par `casting_lab.eval.compare` à partir des `results/*/scores_*.csv`.",
        f"Bootstrap apparié par groupe : {res['n_boot']} tirages (graine {res['seed']}), le même échantillon de groupes "
        "pour toutes les méthodes ; seuils réestimés sur le Val-OK de chaque tirage.",
        f"Comparaisons multiples : correction de Bonferroni sur {res['n_pairs']} paires, intervalles à {lvl:.1f} % "
        f"(niveau global {100 * (1 - res['alpha_global']):.0f} %).",
        "Différence = B − A. Significatif si l'intervalle exclut 0 ; sinon, non concluant (ce qui ne prouve pas "
        "l'égalité des méthodes).",
        "",
        "## Valeurs observées",
        "",
        f"| méthode | AUROC | PR-AUC | rappel @ {100 * res['platform_fpr']:g} % | FPR test @ {100 * res['platform_fpr']:g} % |",
        "|---|---|---|---|---|",
    ]
    for m in res["methods"]:
        o = res["observed"][m]
        lines.append(f"| {m} | {o['auroc']:.3f} | {o['pr_auc']:.3f} | {100 * o['recall']:.1f} % | {100 * o['fpr']:.1f} % |")
    lines += ["", "## Métrique principale : AUROC", "",
              f"| A | B | ΔAUROC (B − A) | IC {lvl:.1f} % | part des tirages où B > A | verdict |",
              "|---|---|---|---|---|---|"]
    for p in res["pairs"]:
        r = p["metrics"]["auroc"]
        lines.append(f"| {p['a']} | {p['b']} | **{f('auroc', r['observed'])}** | "
                     f"{f('auroc', r['ci'][0])} – {f('auroc', r['ci'][1])} | {100 * r['share_b_greater']:.1f} % | "
                     f"{verdict(r['ci'])} |")
    lines += ["", f"## Métriques secondaires (seuil de la plateforme : {100 * res['platform_fpr']:g} % de fausses "
              "alarmes visé sur Val-OK)", "",
              f"| A | B | métrique | différence (B − A) | IC {lvl:.1f} % | verdict |", "|---|---|---|---|---|---|"]
    for p in res["pairs"]:
        for k in ("pr_auc", "recall", "fpr"):
            r = p["metrics"][k]
            v = _verdict_fpr(r["ci"]) if k == "fpr" else verdict(r["ci"])
            lines.append(f"| {p['a']} | {p['b']} | {LABELS[k]} | {f(k, r['observed'])} | "
                         f"{f(k, r['ci'][0])} – {f(k, r['ci'][1])} | {v} |")
    lines += [
        "",
        "Pour le taux de fausses alarmes, une différence négative signifie que B fait moins de fausses alarmes.",
        "",
        "## Effectifs",
        "",
        f"- Val-OK : {c['val_ok_images']} images, {c['val_ok_groups']} groupes ({c['val_ok_effective_groups']} effectifs)",
        f"- Test : {c['test_ok_images']} OK ({c['test_ok_groups']} groupes, {c['test_ok_effective_groups']} effectifs), "
        f"{c['test_def_images']} défectueuses ({c['test_def_groups']} groupes)",
        "",
        "Peu de groupes effectifs côté OK : les intervalles sont larges, en particulier pour les métriques au seuil.",
        "",
    ]
    (out / "report.md").write_text("\n".join(lines), encoding="utf-8")


def discover(results_dir: Path) -> list[str]:
    return sorted(p.name for p in results_dir.iterdir()
                  if (p / "scores_test.csv").exists() and (p / "scores_val_ok.csv").exists())


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--results", type=Path, default=RESULTS_DIR)
    ap.add_argument("--methods", nargs="+", help="défaut : tous les dossiers de results/ qui contiennent des scores")
    ap.add_argument("--out", type=Path, default=None, help="défaut : results/comparison-v1")
    ap.add_argument("--n-boot", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--fpr", type=float, default=0.05, help="taux de fausses alarmes visé du seuil de la plateforme")
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    methods = a.methods or discover(a.results)
    if len(methods) < 2:
        raise SystemExit("Il faut au moins deux méthodes à comparer.")
    vals, tests = load_scores(a.results, methods)
    log.info("méthodes : %s · Val-OK %d · test %d", ", ".join(methods), len(vals), len(tests))
    res = paired_bootstrap(vals, tests, methods, n_boot=a.n_boot, seed=a.seed, fpr=a.fpr)
    out = a.out or a.results / "comparison-v1"
    write_report(out, res)
    for p in res["pairs"]:
        r = p["metrics"]["auroc"]
        log.info("%s − %s : ΔAUROC %+.3f [%+.3f ; %+.3f] · %s", p["b"], p["a"], r["observed"], *r["ci"], verdict(r["ci"]))
    log.info("écrit : %s", out)


if __name__ == "__main__":
    main()
