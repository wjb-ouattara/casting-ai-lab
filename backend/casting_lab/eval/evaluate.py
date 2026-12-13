"""Évaluateur commun à toutes les méthodes.

Règles (cadrage) :
  - le seuil est fixé uniquement sur les pièces saines de validation (Val-OK), au quantile qui donne le taux
    de fausses alarmes visé ; décision « défectueuse » si score >= seuil ;
  - métriques principales sans seuil : AUROC et PR-AUC (avec la proportion de défauts du test) ;
  - intervalles de confiance à 95 % par bootstrap PAR GROUPE : à chaque tirage, on rééchantillonne les groupes
    de Val-OK (le seuil est réestimé) et ceux du test (OK et défectueux séparément, pour garder les deux classes).
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from .curves import write_curves

FPRS = (0.01, 0.05)


def threshold_at_fpr(val_ok_scores: np.ndarray, fpr: float) -> float:
    """Plus petite valeur observée telle qu'environ une proportion fpr des scores Val-OK soit >= seuil."""
    return float(np.quantile(np.asarray(val_ok_scores, dtype=np.float64), 1.0 - fpr, method="higher"))


def ranking_metrics(y: np.ndarray, s: np.ndarray) -> dict:
    from sklearn.metrics import average_precision_score, roc_auc_score

    return {"auroc": float(roc_auc_score(y, s)), "pr_auc": float(average_precision_score(y, s)), "prevalence": float(np.mean(y))}


def rates_at(y: np.ndarray, s: np.ndarray, thr: float) -> dict:
    pred = s >= thr
    tp, fp = int((pred & y).sum()), int((pred & ~y).sum())
    fn, tn = int((~pred & y).sum()), int((~pred & ~y).sum())
    tpr = tp / (tp + fn) if tp + fn else float("nan")
    fpr = fp / (fp + tn) if fp + tn else float("nan")
    precision = tp / (tp + fp) if tp + fp else float("nan")
    f1 = 2 * precision * tpr / (precision + tpr) if tp else 0.0
    return {"tp": tp, "fp": fp, "tn": tn, "fn": fn, "recall_tpr": tpr, "fpr": fpr, "precision": precision, "f1": f1}


def effective_groups(groups: pd.Series) -> float:
    sizes = groups.value_counts()
    return float(sizes.sum() ** 2 / (sizes**2).sum())


def _by_group(df: pd.DataFrame) -> list[np.ndarray]:
    return [g.score.to_numpy(dtype=np.float64) for _, g in df.groupby("group_id")]


def group_bootstrap(val_ok: pd.DataFrame, test: pd.DataFrame, n_boot: int = 1000, seed: int = 2026, fprs=FPRS) -> dict:
    rng = np.random.default_rng(seed)
    val_g = _by_group(val_ok)
    ok_g = _by_group(test[test.label == "ok"])
    def_g = _by_group(test[test.label == "def"])
    draws: dict[str, list[float]] = {}

    def add(k: str, v: float) -> None:
        draws.setdefault(k, []).append(v)

    for _ in range(n_boot):
        val = np.concatenate([val_g[i] for i in rng.integers(0, len(val_g), len(val_g))])
        ok = np.concatenate([ok_g[i] for i in rng.integers(0, len(ok_g), len(ok_g))])
        de = np.concatenate([def_g[i] for i in rng.integers(0, len(def_g), len(def_g))])
        y = np.concatenate([np.zeros(len(ok), bool), np.ones(len(de), bool)])
        s = np.concatenate([ok, de])
        for k, v in ranking_metrics(y, s).items():
            if k != "prevalence":
                add(k, v)
        for f in fprs:
            r = rates_at(y, s, threshold_at_fpr(val, f))
            add(f"recall_tpr@{f:g}", r["recall_tpr"])
            add(f"fpr@{f:g}", r["fpr"])
    return {k: [float(np.nanpercentile(v, 2.5)), float(np.nanpercentile(v, 97.5))] for k, v in draws.items()}


def evaluate(method: str, val_ok: pd.DataFrame, test: pd.DataFrame, n_boot: int = 1000, seed: int = 2026,
             main_fpr: float = 0.05) -> dict:
    """val_ok : colonnes group_id, score. test : colonnes label ('ok'/'def'), group_id, score."""
    y = (test.label == "def").to_numpy()
    s = test.score.to_numpy(dtype=np.float64)
    thresholds = {f"{f:g}": threshold_at_fpr(val_ok.score, f) for f in FPRS}
    at = {}
    for f in FPRS:
        thr = thresholds[f"{f:g}"]
        r = rates_at(y, s, thr)
        r["val_ok_fpr"] = float((val_ok.score.to_numpy() >= thr).mean())
        at[f"{f:g}"] = r
    return {
        "method": method,
        "main_fpr": main_fpr,
        "thresholds": thresholds,
        "ranking": ranking_metrics(y, s),
        "at_threshold": at,
        "ci95_group_bootstrap": group_bootstrap(val_ok, test, n_boot=n_boot, seed=seed),
        "n_boot": n_boot,
        "seed": seed,
        "counts": {
            "val_ok_images": int(len(val_ok)), "val_ok_groups": int(val_ok.group_id.nunique()),
            "val_ok_effective_groups": round(effective_groups(val_ok.group_id), 1),
            "test_ok_images": int((~y).sum()), "test_def_images": int(y.sum()),
            "test_ok_groups": int(test[test.label == "ok"].group_id.nunique()),
            "test_def_groups": int(test[test.label == "def"].group_id.nunique()),
            "test_ok_effective_groups": round(effective_groups(test[test.label == "ok"].group_id), 1),
        },
    }


def _fmt(x: float, pct: bool = False) -> str:
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "—"
    return f"{100 * x:.1f} %" if pct else f"{x:.3f}"


def write_results(out: Path, result: dict, val_ok: pd.DataFrame, test: pd.DataFrame, extra: dict | None = None) -> None:
    out.mkdir(parents=True, exist_ok=True)
    cols = ["path", "label", "collection", "group_id", "score"]
    val_ok[cols].to_csv(out / "scores_val_ok.csv", index=False, float_format="%.6f")
    test[cols].to_csv(out / "scores_test.csv", index=False, float_format="%.6f")
    full = {**result, **(extra or {})}
    (out / "metrics.json").write_text(json.dumps(full, indent=2, ensure_ascii=False), encoding="utf-8")
    write_curves(out, val_ok, test)

    ci = result["ci95_group_bootstrap"]
    rk = result["ranking"]
    c = result["counts"]
    lines = [
        f"# Résultats — {result['method']}",
        "",
        "Calculés par `casting_lab.eval.evaluate` sur le test figé `data/splits/v1` ; seuils fixés sur Val-OK uniquement.",
        f"Intervalles de confiance à 95 % : bootstrap par groupe ({result['n_boot']} tirages, graine {result['seed']}), "
        "seuil réestimé à chaque tirage.",
        "",
        "| métrique | valeur | IC 95 % |",
        "|---|---|---|",
        f"| AUROC | **{_fmt(rk['auroc'])}** | {_fmt(ci['auroc'][0])} – {_fmt(ci['auroc'][1])} |",
        f"| PR-AUC | **{_fmt(rk['pr_auc'])}** | {_fmt(ci['pr_auc'][0])} – {_fmt(ci['pr_auc'][1])} |",
        f"| proportion de défauts dans le test | {_fmt(rk['prevalence'], True)} | (PR-AUC d'un score aléatoire) |",
        "",
        "| FPR visé sur Val-OK | seuil | FPR obtenu sur Val-OK | FPR sur le test | rappel (TPR) sur le test | précision | F1 |",
        "|---|---|---|---|---|---|---|",
    ]
    for f, r in result["at_threshold"].items():
        lines.append(
            f"| {100 * float(f):g} %{' (seuil de la plateforme)' if float(f) == result['main_fpr'] else ''} | "
            f"{result['thresholds'][f]:.3f} | {_fmt(r['val_ok_fpr'], True)} | "
            f"{_fmt(r['fpr'], True)} [{_fmt(ci[f'fpr@{f}'][0], True)} – {_fmt(ci[f'fpr@{f}'][1], True)}] | "
            f"{_fmt(r['recall_tpr'], True)} [{_fmt(ci[f'recall_tpr@{f}'][0], True)} – {_fmt(ci[f'recall_tpr@{f}'][1], True)}] | "
            f"{_fmt(r['precision'], True)} | {_fmt(r['f1'])} |"
        )
    lines += [
        "",
        "## Effectifs",
        "",
        f"- Val-OK : {c['val_ok_images']} images, {c['val_ok_groups']} groupes ({c['val_ok_effective_groups']} effectifs)",
        f"- Test : {c['test_ok_images']} OK ({c['test_ok_groups']} groupes, {c['test_ok_effective_groups']} effectifs), "
        f"{c['test_def_images']} défectueuses ({c['test_def_groups']} groupes)",
        "",
        "Peu de groupes effectifs côté OK : les intervalles de confiance sont la lecture honnête de ces chiffres.",
        "",
    ]
    if extra:
        lines += ["## Détails", "", "```json", json.dumps(extra, indent=2, ensure_ascii=False), "```", ""]
    (out / "metrics.md").write_text("\n".join(lines), encoding="utf-8")
