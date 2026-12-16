"""Intègre une livraison PatchCore : scores sur Val-OK et test v1, évaluation, export pour la plateforme (CPU local).

Lancer depuis backend/ :
    python -m casting_lab.methods.patchcore.export --run ..\\runs\\patchcore\\patchcore-prod

Le dossier --run contient modeles/resnet18.pth et modeles/banque_coreset.pt (livraison du membre 1).
Aucun réentraînement : la banque est utilisée telle quelle. Le seuil livré n'est pas repris ; il est fixé sur Val-OK v1.

Produit :
  artifacts/<nom>/  (non versionné) method.json, config.json, resnet18.pth, bank.pt, val_ok_scores.npy
  results/<nom>/    (versionné)     scores, metrics.json, metrics.md, curves.json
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
import pandas as pd

from casting_lab.data.splits import REPO_ROOT, SPLITS_DIR, load_image, load_manifest, subset
from casting_lab.eval.evaluate import evaluate, write_results
from casting_lab.methods.baseline_maha.fit import measure_latency

from .detector import PatchCoreDetector
from .model import PatchCore

log = logging.getLogger("patchcore.export")
MAIN_FPR = 0.05


def md5(path: Path) -> str:
    return hashlib.md5(path.read_bytes()).hexdigest()


def scores_for(df: pd.DataFrame, model: PatchCore, cache: Path | None, model_id: str) -> np.ndarray:
    """Scores des images de df, mis en cache par (banque, poids, liste d'images) : le calcul est long sur CPU."""
    key = hashlib.md5((model_id + "|".join(df.path)).encode()).hexdigest()[:12]
    f = None if cache is None else cache / f"scores_{model_id}_{key}.npy"
    if f is not None and f.exists():
        log.info("scores lus depuis le cache %s", f.name)
        return np.load(f)
    out = np.empty(len(df))
    t0 = time.perf_counter()
    for i, p in enumerate(df.path):
        out[i] = model.score(load_image(p))
        if (i + 1) % 200 == 0:
            log.info("%d / %d images (%.0f s)", i + 1, len(df), time.perf_counter() - t0)
    if f is not None:
        cache.mkdir(parents=True, exist_ok=True)
        np.save(f, out)
    return out


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", type=Path, required=True, help="dossier de la livraison (contient modeles/)")
    ap.add_argument("--name", default="patchcore", help="nom de la méthode (dossier dans artifacts/ et results/)")
    ap.add_argument("--display-name", default="PatchCore (livraison membre 1)")
    ap.add_argument("--crop", action="store_true", help="recadrer chaque image sur la pièce (banque construite ainsi)")
    ap.add_argument("--provenance", type=Path, default=None, help="fichier JSON décrivant les images de la banque (contrôle de fuite)")
    ap.add_argument("--splits", default="v1")
    ap.add_argument("--cache", type=Path, default=REPO_ROOT / "data" / "cache")
    ap.add_argument("--n-boot", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--artifacts-root", type=Path, default=REPO_ROOT / "artifacts", help="(tests) dossier des artefacts")
    ap.add_argument("--results-root", type=Path, default=REPO_ROOT / "results", help="(tests) dossier des résultats")
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    t0 = time.perf_counter()

    weights, bank = a.run / "modeles" / "resnet18.pth", a.run / "modeles" / "banque_coreset.pt"
    weights_md5, bank_md5 = md5(weights), md5(bank)
    model = PatchCore(weights, bank, crop=a.crop)
    model_id = f"patchcore-{bank_md5[:8]}-{weights_md5[:8]}" + ("-crop" if a.crop else "")

    manifest = load_manifest(a.splits)
    val, test = subset(manifest, "val_ok"), subset(manifest, "test")
    val["score"] = scores_for(val, model, a.cache, model_id)
    test["score"] = scores_for(test, model, a.cache, model_id)
    result = evaluate(a.name, val, test, n_boot=a.n_boot, seed=a.seed, main_fpr=MAIN_FPR)
    threshold = result["thresholds"][f"{MAIN_FPR:g}"]
    provenance = json.loads(a.provenance.read_text(encoding="utf-8")) if a.provenance else None

    artifact = a.artifacts_root / a.name
    artifact.mkdir(parents=True, exist_ok=True)
    config = {
        "name": a.name, "display_name": a.display_name, "bank_md5": bank_md5, "weights_md5": weights_md5,
        "bank_patches": int(model.bank.shape[0]), "crop": a.crop,
        "features": "ResNet-18 ImageNet gelé, layer2 + layer3, 784 patchs × 384 d, 224×224"
                    + (", image recadrée sur la pièce" if a.crop else ""),
        "score": "max des distances patch → plus proche voisin de la banque", "splits": a.splits,
        "manifest_md5": md5(SPLITS_DIR / a.splits / "manifest.csv"),
        "threshold_rule": f"quantile Val-OK à FPR {MAIN_FPR:g} (score >= seuil = défectueuse)",
        "thresholds": result["thresholds"], "delivered_threshold_not_used": 1.6925,
        "bank_provenance": provenance, "python": platform.python_version(),
        "reference": "Roth et al., CVPR 2022 ; livraison et adaptations dans casting_lab/methods/patchcore/__init__.py",
    }
    shutil.copy(weights, artifact / "resnet18.pth")
    shutil.copy(bank, artifact / "bank.pt")
    np.save(artifact / "val_ok_scores.npy", val.score.to_numpy())
    (artifact / "config.json").write_text(json.dumps(config, indent=2, ensure_ascii=False), encoding="utf-8")
    (artifact / "method.json").write_text(json.dumps(
        {"class": "casting_lab.methods.patchcore.detector:PatchCoreDetector", "threshold": threshold}, indent=2),
        encoding="utf-8")

    # Contrat : le détecteur rechargé depuis artifacts/ redonne les mêmes scores.
    loaded = PatchCoreDetector.load(artifact)
    sample = test.head(5)
    max_diff = float(np.max(np.abs(loaded.score([load_image(p) for p in sample.path]) - sample.score.to_numpy())))
    if max_diff > 1e-4:
        raise SystemExit(f"Contrat non respecté : écart de {max_diff} entre scores calculés et rechargés.")

    latency = measure_latency(loaded, list(test.path[:60]))
    write_results(a.results_root / a.name, result, val, test, extra={
        "livraison": str(a.run.name), "recadrage": a.crop, "bank_md5": bank_md5, "weights_md5": weights_md5,
        "bank_patches": int(model.bank.shape[0]), "bank_provenance": provenance,
        "latence_inference": latency, "controle_rechargement_ecart_max": max_diff,
    })
    log.info("%s · AUROC %.4f · PR-AUC %.4f · seuil %.4f · %.1f s", a.name, result["ranking"]["auroc"],
             result["ranking"]["pr_auc"], threshold, time.perf_counter() - t0)


if __name__ == "__main__":
    main()
