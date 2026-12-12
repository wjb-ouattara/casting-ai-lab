"""Après l'entraînement : gaussienne sur Train-OK, scores, évaluation et export pour la plateforme (CPU local).

Lancer depuis backend/, après avoir copié la sortie de Colab (weights.pt, training_log.csv, run_config.json) :
    python -m casting_lab.methods.cutpaste.export --run chemin/vers/cutpaste-run

Produit :
  artifacts/cutpaste-<variante>/  (non versionné) method.json, config.json, weights.pt, gaussian.npz, val_ok_scores.npy
  results/cutpaste-<variante>/    (versionné)     scores, metrics.json, metrics.md, training_log.csv, run_config.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import logging
import platform
import shutil
import time
from pathlib import Path

import numpy as np

from casting_lab.data.splits import REPO_ROOT, SPLITS_DIR, load_image, load_manifest, subset
from casting_lab.eval.evaluate import evaluate, write_results
from casting_lab.methods.baseline_maha.fit import features_for, measure_latency
from casting_lab.methods.baseline_maha.gaussian import fit_gaussian, mahalanobis, save_gaussian

from .detector import CutPasteDetector
from .model import CutPasteFeatures, load_model

log = logging.getLogger("cutpaste.export")
MAIN_FPR = 0.05
DISPLAY = {"cutpaste": "CutPaste", "scar": "CutPaste-Scar", "3way": "CutPaste 3-way"}


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", type=Path, required=True, help="dossier contenant weights.pt et run_config.json")
    ap.add_argument("--splits", default="v1")
    ap.add_argument("--cache", type=Path, default=REPO_ROOT / "data" / "cache")
    ap.add_argument("--n-boot", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--artifacts-root", type=Path, default=REPO_ROOT / "artifacts", help="(tests) dossier des artefacts")
    ap.add_argument("--results-root", type=Path, default=REPO_ROOT / "results", help="(tests) dossier des résultats")
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    t0 = time.perf_counter()

    run_config = json.loads((a.run / "run_config.json").read_text(encoding="utf-8"))
    variant, seed = run_config["variant"], run_config["seed"]
    name = f"cutpaste-{variant}"
    weights_md5 = hashlib.md5((a.run / "weights.pt").read_bytes()).hexdigest()
    model = load_model(a.run / "weights.pt", n_classes=run_config["n_classes"])
    extractor = CutPasteFeatures(model)
    feature_id = f"{name}-{weights_md5[:12]}"

    manifest = load_manifest(a.splits)
    train, val, test = subset(manifest, "train_ok"), subset(manifest, "val_ok"), subset(manifest, "test")
    g = fit_gaussian(features_for(train, extractor, a.cache, feature_id))
    val["score"] = mahalanobis(g, features_for(val, extractor, a.cache, feature_id))
    test["score"] = mahalanobis(g, features_for(test, extractor, a.cache, feature_id))
    result = evaluate(name, val, test, n_boot=a.n_boot, seed=a.seed, main_fpr=MAIN_FPR)
    threshold = result["thresholds"][f"{MAIN_FPR:g}"]

    artifact = a.artifacts_root / name
    results_dir = a.results_root / name
    artifact.mkdir(parents=True, exist_ok=True)
    config = {
        "name": name, "display_name": f"{DISPLAY[variant]} (graine {seed})", "variant": variant,
        "n_classes": run_config["n_classes"], "weights_md5": weights_md5, "features": "backbone ResNet-18 entraîné, avgpool 512 d, 256×256",
        "covariance": "Ledoit-Wolf", "shrinkage": g.shrinkage, "n_train": g.n_samples, "splits": a.splits,
        "manifest_md5": hashlib.md5((SPLITS_DIR / a.splits / "manifest.csv").read_bytes()).hexdigest(),
        "threshold_rule": f"quantile Val-OK à FPR {MAIN_FPR:g} (score >= seuil = défectueuse)",
        "thresholds": result["thresholds"], "training": run_config, "python": platform.python_version(),
        "reference": "Li et al., CVPR 2021 ; adaptations dans casting_lab/methods/cutpaste/__init__.py",
    }
    shutil.copy(a.run / "weights.pt", artifact / "weights.pt")
    save_gaussian(g, artifact / "gaussian.npz")
    np.save(artifact / "val_ok_scores.npy", val.score.to_numpy())
    (artifact / "config.json").write_text(json.dumps(config, indent=2, ensure_ascii=False), encoding="utf-8")
    (artifact / "method.json").write_text(json.dumps(
        {"class": "casting_lab.methods.cutpaste.detector:CutPasteDetector", "threshold": threshold}, indent=2), encoding="utf-8")

    # Contrat : le détecteur rechargé depuis artifacts/ redonne les mêmes scores.
    loaded = CutPasteDetector.load(artifact)
    sample = test.head(5)
    max_diff = float(np.max(np.abs(loaded.score([load_image(p) for p in sample.path]) - sample.score.to_numpy())))
    if max_diff > 1e-2:
        raise SystemExit(f"Contrat non respecté : écart de {max_diff} entre scores calculés et rechargés.")

    latency = measure_latency(loaded, list(test.path[:60]))
    write_results(results_dir, result, val, test, extra={
        "variante": variant, "graine_entrainement": seed, "weights_md5": weights_md5, "n_train": g.n_samples,
        "shrinkage_ledoit_wolf": g.shrinkage, "latence_inference": latency, "controle_rechargement_ecart_max": max_diff,
    })
    for f in ("training_log.csv", "run_config.json"):
        if (a.run / f).exists():
            shutil.copy(a.run / f, results_dir / f)
    log.info("%s · AUROC %.4f · PR-AUC %.4f · seuil %.3f · %.1f s", name, result["ranking"]["auroc"],
             result["ranking"]["pr_auc"], threshold, time.perf_counter() - t0)


if __name__ == "__main__":
    main()
