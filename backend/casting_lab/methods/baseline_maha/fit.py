"""Ajuste la baseline sur Train-OK, l'évalue et l'exporte.

Lancer depuis backend/ :
    python -m casting_lab.methods.baseline_maha.fit

Produit :
  artifacts/baseline-resnet18-maha/  (non versionné) method.json, config.json, gaussian.npz, val_ok_scores.npy
  results/baseline-resnet18-maha/    (versionné)     scores_val_ok.csv, scores_test.csv, metrics.json, metrics.md
"""
from __future__ import annotations

import argparse
import hashlib
import json
import logging
import platform
import time
from pathlib import Path

import numpy as np
import pandas as pd

from casting_lab.data.splits import REPO_ROOT, SPLITS_DIR, load_image, load_manifest, subset
from casting_lab.eval.evaluate import evaluate, write_results

from .detector import BaselineMahaDetector
from .features import FEATURES_ID, ResNet18Features
from .gaussian import fit_gaussian, mahalanobis, save_gaussian

log = logging.getLogger("baseline_maha")
NAME = "baseline-resnet18-maha"
DISPLAY_NAME = "Baseline · ResNet18 gelé + Mahalanobis"
MAIN_FPR = 0.05  # seuil inscrit dans method.json (décision du 6 décembre 2026)


def features_for(df: pd.DataFrame, extractor, cache: Path | None, feature_id: str = FEATURES_ID) -> np.ndarray:
    """Caractéristiques des images de df, mises en cache par (extracteur, liste d'images)."""
    key = hashlib.md5((feature_id + "|".join(df.path)).encode()).hexdigest()[:12]
    f = None if cache is None else cache / f"features_{feature_id}_{key}.npy"
    if f is not None and f.exists():
        log.info("caractéristiques lues depuis le cache %s", f.name)
        return np.load(f)
    x = extractor.extract((load_image(p) for p in df.path), n=len(df))
    if f is not None:
        cache.mkdir(parents=True, exist_ok=True)
        np.save(f, x)
    return x


def measure_latency(detector: BaselineMahaDetector, paths: list[str], warmup: int = 10) -> dict:
    """Protocole du cadrage : CPU, lot de 1, 10 images d'échauffement ; prétraitement inclus (lecture disque exclue)."""
    images = [load_image(p) for p in paths]
    for im in images[:warmup]:
        detector.score([im])
    times = []
    for im in images[warmup:]:
        t = time.perf_counter()
        detector.score([im])
        times.append((time.perf_counter() - t) * 1000)
    return {"median_ms": round(float(np.median(times)), 1), "p90_ms": round(float(np.percentile(times, 90)), 1),
            "n_images": len(times), "batch": 1, "warmup": warmup, "device": "cpu", "cpu": platform.processor()}


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--splits", default="v1")
    ap.add_argument("--artifact", type=Path, default=REPO_ROOT / "artifacts" / NAME)
    ap.add_argument("--results", type=Path, default=REPO_ROOT / "results" / NAME)
    ap.add_argument("--cache", type=Path, default=REPO_ROOT / "data" / "cache")
    ap.add_argument("--n-boot", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=2026)
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    t0 = time.perf_counter()

    manifest = load_manifest(a.splits)
    train, val, test = subset(manifest, "train_ok"), subset(manifest, "val_ok"), subset(manifest, "test")
    log.info("Train-OK %d · Val-OK %d · Test %d images", len(train), len(val), len(test))

    extractor = ResNet18Features()
    g = fit_gaussian(features_for(train, extractor, a.cache))
    log.info("gaussienne ajustée : %d échantillons, shrinkage Ledoit-Wolf = %.4f", g.n_samples, g.shrinkage)
    val["score"] = mahalanobis(g, features_for(val, extractor, a.cache))
    test["score"] = mahalanobis(g, features_for(test, extractor, a.cache))

    result = evaluate(NAME, val, test, n_boot=a.n_boot, seed=a.seed, main_fpr=MAIN_FPR)
    threshold = result["thresholds"][f"{MAIN_FPR:g}"]

    manifest_md5 = hashlib.md5((SPLITS_DIR / a.splits / "manifest.csv").read_bytes()).hexdigest()
    config = {
        "name": NAME, "display_name": DISPLAY_NAME, "features": FEATURES_ID,
        "preprocessing": "PIL, gris répliqué sur 3 canaux, redimensionné 224×224, normalisation ImageNet",
        "covariance": "Ledoit-Wolf (sklearn.covariance.LedoitWolf)", "shrinkage": g.shrinkage, "n_train": g.n_samples,
        "splits": a.splits, "manifest_md5": manifest_md5,
        "threshold_rule": f"quantile Val-OK à FPR {MAIN_FPR:g} (score >= seuil = défectueuse)",
        "thresholds": result["thresholds"],
        "versions": {"python": platform.python_version(), "numpy": np.__version__},
        "reference": "Rippel, Mertens, Merhof, ICPR 2020 (adaptation : ResNet18, avgpool seule)",
    }
    import sklearn
    import torch
    import torchvision

    config["versions"].update(torch=torch.__version__, torchvision=torchvision.__version__, sklearn=sklearn.__version__)

    a.artifact.mkdir(parents=True, exist_ok=True)
    save_gaussian(g, a.artifact / "gaussian.npz")
    np.save(a.artifact / "val_ok_scores.npy", val.score.to_numpy())
    (a.artifact / "config.json").write_text(json.dumps(config, indent=2, ensure_ascii=False), encoding="utf-8")
    (a.artifact / "method.json").write_text(json.dumps({
        "class": "casting_lab.methods.baseline_maha.detector:BaselineMahaDetector", "threshold": threshold,
    }, indent=2), encoding="utf-8")

    # Contrat : le détecteur rechargé depuis artifacts/ redonne les scores calculés ici.
    loaded = BaselineMahaDetector.load(a.artifact)
    loaded.features = extractor
    sample = test.head(5)
    again = loaded.score([load_image(p) for p in sample.path])
    max_diff = float(np.max(np.abs(again - sample.score.to_numpy())))
    if max_diff > 1e-2:
        raise SystemExit(f"Contrat non respecté : écart de {max_diff} entre scores calculés et rechargés.")

    latency = measure_latency(loaded, list(test.path[:60]))
    write_results(a.results, result, val, test, extra={
        "n_train": g.n_samples, "shrinkage_ledoit_wolf": g.shrinkage, "latence_inference": latency,
        "controle_rechargement_ecart_max": max_diff, "splits": a.splits, "manifest_md5": manifest_md5,
        "duree_totale_s": round(time.perf_counter() - t0, 1),
    })
    log.info("AUROC %.4f · PR-AUC %.4f · seuil (FPR %g) %.3f · latence médiane %.1f ms",
             result["ranking"]["auroc"], result["ranking"]["pr_auc"], MAIN_FPR, threshold, latency["median_ms"])
    log.info("terminé en %.1f s — %s", time.perf_counter() - t0, a.results / "metrics.md")


if __name__ == "__main__":
    main()
