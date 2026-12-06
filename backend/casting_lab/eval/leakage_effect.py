"""Mesure l'effet de la fuite train/test sur la baseline ResNet18 gelé + Mahalanobis.

Lancer depuis backend/ :
    python -m casting_lab.eval.leakage_effect

Trois variantes, toutes sur la collection 300×300 et avec la même méthode :
  A. split officiel Kaggle (train / test d'origine) ; Val-OK = 15 % des OK du train tirés au hasard ;
  B. split aléatoire PAR IMAGE : mêmes images et mêmes proportions que C, groupes ignorés (fuite par construction) ;
  C. split PAR GROUPE : data/splits/v1 restreint aux images 300×300.
B contre C isole l'effet de la règle de répartition (même réservoir d'images, mêmes tailles).
Les intervalles de confiance utilisent tous le bootstrap par groupe (groupes de la phase 0), pour rester comparables.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import logging
import time
from pathlib import Path

import numpy as np
import pandas as pd

from casting_lab.data.splits import REPO_ROOT, load_image, load_manifest
from casting_lab.eval.evaluate import evaluate
from casting_lab.methods.baseline_maha.features import FEATURES_ID, ResNet18Features
from casting_lab.methods.baseline_maha.gaussian import fit_gaussian, mahalanobis

log = logging.getLogger("leakage_effect")


def all_features(paths: list[str], cache: Path) -> dict[str, np.ndarray]:
    paths = sorted(paths)
    key = hashlib.md5((FEATURES_ID + "|".join(paths)).encode()).hexdigest()[:12]
    f = cache / f"features_{FEATURES_ID}_all300_{key}.npy"
    if f.exists():
        x = np.load(f)
    else:
        x = ResNet18Features().extract((load_image(p) for p in paths), n=len(paths))
        cache.mkdir(parents=True, exist_ok=True)
        np.save(f, x)
    return dict(zip(paths, x))


def variant_official(inv: pd.DataFrame, rng: np.random.Generator) -> dict[str, pd.DataFrame]:
    tr_ok = inv[(inv.official_split == "train") & (inv.label == "ok")]
    val_idx = rng.choice(len(tr_ok), size=round(0.15 * len(tr_ok)), replace=False)
    val = tr_ok.iloc[np.sort(val_idx)]
    return {"train": tr_ok.drop(val.index), "val_ok": val, "test": inv[inv.official_split == "test"]}


def variant_by_group(man300: pd.DataFrame) -> dict[str, pd.DataFrame]:
    return {"train": man300[man300.split == "train_ok"], "val_ok": man300[man300.split == "val_ok"], "test": man300[man300.split == "test"]}


def variant_random_images(man300: pd.DataFrame, by_group: dict[str, pd.DataFrame], rng: np.random.Generator) -> dict[str, pd.DataFrame]:
    """Mêmes images (train + val + test de C) et mêmes effectifs par étiquette, mais tirés image par image."""
    pool = pd.concat([by_group["train"], by_group["val_ok"], by_group["test"]])
    out = {"train": [], "val_ok": [], "test": []}
    for label in ("ok", "def"):
        d = pool[pool.label == label]
        d = d.iloc[rng.permutation(len(d))]
        n_test = int((by_group["test"].label == label).sum())
        out["test"].append(d.iloc[:n_test])
        if label == "ok":
            n_val = len(by_group["val_ok"])
            out["val_ok"].append(d.iloc[n_test : n_test + n_val])
            out["train"].append(d.iloc[n_test + n_val :])
    return {k: pd.concat(v) for k, v in out.items()}


def run_variant(name: str, sets: dict[str, pd.DataFrame], feats: dict[str, np.ndarray], n_boot: int, seed: int) -> dict:
    x_tr = np.stack([feats[p] for p in sets["train"].path])
    g = fit_gaussian(x_tr)
    val, test = sets["val_ok"].copy(), sets["test"].copy()
    val["score"] = mahalanobis(g, np.stack([feats[p] for p in val.path]))
    test["score"] = mahalanobis(g, np.stack([feats[p] for p in test.path]))
    r = evaluate(name, val, test, n_boot=n_boot, seed=seed)
    r["n_train"] = int(len(x_tr))
    # Part des pièces SAINES du test dont le groupe (pièce supposée) est aussi présent à l'entraînement ou en
    # validation. Les défectueuses ne sont jamais vues : l'entraînement ne contient que des pièces saines.
    seen = set(sets["train"].group_id) | set(sets["val_ok"].group_id)
    test_ok = test[test.label == "ok"]
    r["test_ok_seen_in_training_pct"] = round(100 * float(test_ok.group_id.isin(seen).mean()), 1)
    return r


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--inventory", type=Path, default=REPO_ROOT / "data" / "reports" / "phase0" / "inventory.csv")
    ap.add_argument("--splits", default="v1")
    ap.add_argument("--out", type=Path, default=REPO_ROOT / "results" / "leakage-effect")
    ap.add_argument("--cache", type=Path, default=REPO_ROOT / "data" / "cache")
    ap.add_argument("--n-boot", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=2026)
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    t0 = time.perf_counter()

    inv = pd.read_csv(a.inventory, dtype={"collection": str, "split": str}).fillna({"split": ""})
    inv = inv.rename(columns={"split": "official_split"})
    inv300 = inv[(inv.collection == "300") & inv.readable].reset_index(drop=True)
    man = load_manifest(a.splits)
    man300 = man[man.collection == "300"]
    feats = all_features(list(inv300.path), a.cache)
    log.info("caractéristiques prêtes pour %d images (%.0f s)", len(feats), time.perf_counter() - t0)

    rng = np.random.default_rng(a.seed)
    by_group = variant_by_group(man300)
    variants = {
        "A_split_officiel": variant_official(inv300, rng),
        "B_aleatoire_par_image": variant_random_images(man300, by_group, rng),
        "C_par_groupe_v1": by_group,
    }
    results = {name: run_variant(name, sets, feats, a.n_boot, a.seed) for name, sets in variants.items()}
    for name, r in results.items():
        log.info("%s : AUROC %.4f (IC %.3f – %.3f)", name, r["ranking"]["auroc"], *r["ci95_group_bootstrap"]["auroc"])

    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "metrics.json").write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    write_report(a.out, results, a)
    log.info("terminé en %.1f s — %s", time.perf_counter() - t0, a.out / "report.md")


def write_report(out: Path, results: dict, a) -> None:
    def ci(r, k):
        lo, hi = r["ci95_group_bootstrap"][k]
        return f"{lo:.3f} – {hi:.3f}"

    rows = []
    for name, r in results.items():
        c = r["counts"]
        at = r["at_threshold"]["0.05"]
        rows.append(
            f"| {name} | {r['n_train']} | {c['test_ok_images']} / {c['test_def_images']} | "
            f"{r['test_ok_seen_in_training_pct']} % | **{r['ranking']['auroc']:.3f}** | {ci(r, 'auroc')} | "
            f"{r['ranking']['pr_auc']:.3f} | {100 * at['recall_tpr']:.1f} % | {100 * at['fpr']:.1f} % |"
        )
    text = f"""# Effet de la fuite train/test — baseline ResNet18 gelé + Mahalanobis

Généré par `python -m casting_lab.eval.leakage_effect` (graine {a.seed}, {a.n_boot} tirages bootstrap par groupe).
Même méthode, même extracteur, collection 300×300 uniquement ; seule la répartition des images change.

| variante | images d'entraînement | test OK / déf. | pièces saines du test déjà vues à l'entraînement | AUROC | IC 95 % | PR-AUC | rappel à 5 % FPR (Val-OK) | FPR test |
|---|---|---|---|---|---|---|---|---|
{chr(10).join(rows)}

- **A** : split officiel Kaggle ; Val-OK = 15 % des OK du train, tirés au hasard.
- **B** : mêmes images et mêmes effectifs que C, répartis image par image (groupes ignorés).
- **C** : split par groupe `data/splits/{a.splits}`, restreint aux images 300×300.

**Lecture.** B et C partagent le même réservoir d'images et les mêmes tailles d'ensembles : leur écart mesure l'effet
de la seule règle de répartition. Les images défectueuses du test sont les mêmes dans B et C : seule la répartition
des pièces saines change. La colonne « déjà vues » utilise les groupes de la phase 0 (règle permissive), qui peuvent
fusionner à tort des pièces différentes : elle donne un ordre de grandeur, pas une vérité.

« FPR test » est le taux de fausses alarmes obtenu sur le test avec le seuil fixé à 5 % sur Val-OK : un écart à 5 %
montre que Val-OK ne représente pas bien les pièces saines du test.
"""
    (out / "report.md").write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
