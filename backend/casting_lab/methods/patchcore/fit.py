"""Construit une banque PatchCore sur Train-OK v1 uniquement, avec la recette de la livraison du membre 1.

Lancer depuis backend/ :
    python -m casting_lab.methods.patchcore.fit --weights ..\\runs\\patchcore\\patchcore-prod\\modeles\\resnet18.pth

Pourquoi : la banque livrée a été construite sans le découpage v1 et contient des patchs exacts d'images du test v1
(contrôle du 14 décembre 2026) ; ses scores sur ce test seraient optimistes. Les poids du ResNet-18 livrés sont les
poids ImageNet officiels (vérifié : écart nul), ils sont repris tels quels.

Recette (Roth et al., 2022, et livraison) : patchs layer2 + layer3 (model.py), puis coreset glouton k-centre :
  - projection aléatoire gaussienne 384 → 128 dimensions pour le choix du coreset (comme l'implémentation d'origine) ;
  - à chaque pas, on ajoute le patch le plus éloigné de ceux déjà choisis ;
  - taille : 1 % des patchs de Train-OK (la banque livrée en a 18 032, soit environ 1 % de ~2 300 images × 784) ;
  - les patchs choisis sont ensuite recalculés en pleine précision (384 d) : la banque n'est pas la projection.

Produit runs/patchcore/patchcore-v1/ (non versionné) : modeles/resnet18.pth, modeles/banque_coreset.pt,
build_config.json. L'intégrer ensuite avec :
    python -m casting_lab.methods.patchcore.export --run ..\\runs\\patchcore\\patchcore-v1 --name patchcore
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
import torch

from casting_lab.data.splits import REPO_ROOT, SPLITS_DIR, load_image, load_manifest, subset

from .model import DIM, GRID, PatchCore

log = logging.getLogger("patchcore.fit")
N_PATCH = GRID * GRID


def project(model: PatchCore, paths: list[str], proj: torch.Tensor, batch: int) -> torch.Tensor:
    """Patchs projetés de toutes les images, (N_images × 784, 128), en float32."""
    out = torch.empty(len(paths) * N_PATCH, proj.shape[1])
    t0 = time.perf_counter()
    for s in range(0, len(paths), batch):
        p = model.patches([load_image(x) for x in paths[s:s + batch]]).reshape(-1, DIM)
        out[s * N_PATCH: s * N_PATCH + len(p)] = p @ proj
        if (s // batch) % 10 == 0:
            log.info("extraction %d / %d images (%.0f s)", min(s + batch, len(paths)), len(paths), time.perf_counter() - t0)
    return out


def greedy_coreset(x: torch.Tensor, k: int, seed: int) -> np.ndarray:
    """k-centre glouton : indices de k points tels que chaque point soit proche d'un point choisi."""
    g = torch.Generator().manual_seed(seed)
    n = x.shape[0]
    chosen = np.empty(k, dtype=np.int64)
    chosen[0] = int(torch.randint(n, (1,), generator=g))
    sq = (x * x).sum(1)
    min_d = torch.full((n,), float("inf"))
    t0 = time.perf_counter()
    for i in range(1, k):
        last = x[chosen[i - 1]]
        d = sq - 2 * (x @ last) + last.dot(last)  # distance au carré au dernier point choisi
        torch.minimum(min_d, d, out=min_d)
        chosen[i] = int(torch.argmax(min_d))
        if i % 2000 == 0:
            log.info("coreset %d / %d (%.0f s)", i, k, time.perf_counter() - t0)
    return chosen


def exact_patches(model: PatchCore, paths: list[str], chosen: np.ndarray, batch: int) -> torch.Tensor:
    """Recalcule en 384 d les patchs choisis (image = indice // 784, position = indice % 784)."""
    img, pos = chosen // N_PATCH, chosen % N_PATCH
    bank = torch.empty(len(chosen), DIM)
    needed = np.unique(img)
    for s in range(0, len(needed), batch):
        ids = needed[s:s + batch]
        p = model.patches([load_image(paths[i]) for i in ids])
        for j, i in enumerate(ids):
            rows = np.flatnonzero(img == i)
            bank[rows] = p[j, pos[rows]]
    return bank


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--weights", type=Path, required=True, help="poids ImageNet du ResNet-18 (resnet18.pth livré)")
    ap.add_argument("--out", type=Path, default=REPO_ROOT / "runs" / "patchcore" / "patchcore-v1")
    ap.add_argument("--splits", default="v1")
    ap.add_argument("--ratio", type=float, default=0.01, help="taille du coreset (part des patchs de Train-OK)")
    ap.add_argument("--proj-dim", type=int, default=128)
    ap.add_argument("--batch", type=int, default=32)
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--crop", action="store_true", help="recadrer chaque image sur la pièce avant l'extraction")
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    t0 = time.perf_counter()

    train = subset(load_manifest(a.splits), "train_ok")
    paths = list(train.path)
    model = PatchCore(a.weights, None, crop=a.crop)
    proj = torch.randn(DIM, a.proj_dim, generator=torch.Generator().manual_seed(a.seed)) / np.sqrt(a.proj_dim)
    x = project(model, paths, proj, a.batch)
    k = int(round(a.ratio * x.shape[0]))
    log.info("Train-OK : %d images, %d patchs ; coreset de %d patchs", len(paths), x.shape[0], k)
    chosen = greedy_coreset(x, k, a.seed)
    del x
    bank = exact_patches(model, paths, chosen, a.batch)

    models_dir = a.out / "modeles"
    models_dir.mkdir(parents=True, exist_ok=True)
    torch.save(bank.contiguous(), models_dir / "banque_coreset.pt")
    shutil.copy(a.weights, models_dir / "resnet18.pth")
    config = {
        "built_on": f"train_ok ({a.splits})", "n_images": len(paths), "n_patches_total": len(paths) * N_PATCH,
        "crop": a.crop, "coreset_ratio": a.ratio, "coreset_size": k, "projection_dim": a.proj_dim, "seed": a.seed,
        "n_source_images_in_bank": int(len(np.unique(chosen // N_PATCH))),
        "manifest_md5": hashlib.md5((SPLITS_DIR / a.splits / "manifest.csv").read_bytes()).hexdigest(),
        "weights_md5": hashlib.md5(a.weights.read_bytes()).hexdigest(),
        "recipe": "livraison du membre 1 (patchcore-prod), banque reconstruite sans fuite",
        "duration_s": round(time.perf_counter() - t0, 1), "torch": torch.__version__, "python": platform.python_version(),
    }
    (a.out / "build_config.json").write_text(json.dumps(config, indent=2, ensure_ascii=False), encoding="utf-8")
    log.info("banque %s écrite dans %s (%.0f s)", tuple(bank.shape), a.out, time.perf_counter() - t0)


if __name__ == "__main__":
    main()
