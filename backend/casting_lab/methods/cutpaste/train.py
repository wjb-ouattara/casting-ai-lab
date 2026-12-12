"""Entraînement de la tâche prétexte CutPaste (GPU conseillé : Google Colab, notebooks/cutpaste_colab.ipynb).

Exemple (Colab, sortie sur Google Drive pour survivre aux coupures de session) :
    python -m casting_lab.methods.cutpaste.train --variant cutpaste \
        --raw /content/raw --out /content/drive/MyDrive/casting-ai-lab/runs/cutpaste-cutpaste-s2026

Reprise : si --out contient checkpoint.pt, l'entraînement repart de cette époque. Le checkpoint est écrit de façon
atomique (fichier temporaire puis renommage) et les lignes du journal postérieures au checkpoint sont retirées.
Limite connue : l'état du générateur aléatoire des augmentations n'est pas restauré (il repart de la graine).

Règles (décision du 6 décembre 2026) :
  - données : Train-OK du split v1 uniquement ;
  - nombre d'époques fixé à l'avance ; le modèle final est TOUJOURS celui de la dernière époque ;
  - toutes les N époques, un contrôle anti-raccourci (AUROC Val-DEF contre Val-OK avec une gaussienne ajustée sur
    Train-OK) est écrit dans training_log.csv. Il ne sert à aucune décision d'entraînement.
Sorties : weights.pt (dernière époque), training_log.csv, run_config.json, checkpoint.pt (reprise).
"""
from __future__ import annotations

import argparse
import csv
import json
import logging
import os
import platform
import random
import time
from pathlib import Path

import numpy as np
import torch
from torch import nn
from torch.utils.data import DataLoader, IterableDataset

from casting_lab.data.splits import REPO_ROOT, SPLITS_DIR, load_image, load_manifest, subset, to_gray3

from .augment import VARIANTS, random_dihedral
from .model import IMG_SIZE, CutPasteFeatures, CutPasteNet, preprocess

log = logging.getLogger("cutpaste.train")


def load_split_images(manifest, split: str, raw: Path, size: int = IMG_SIZE):
    df = subset(manifest, split)
    return df, [load_image(p, raw).convert("L").resize((size, size)) for p in df.path]


class PretextBatches(IterableDataset):
    """Flux infini de lots : n_img images normales + leurs versions modifiées (une par classe d'anomalie)."""

    def __init__(self, images, variant: str, batch_size: int, seed: int):
        self.images, self.augs, self.seed = images, VARIANTS[variant], seed
        self.n_classes = 1 + len(self.augs)
        self.n_img = max(1, batch_size // self.n_classes)
        self.prep = preprocess()

    def __iter__(self):
        info = torch.utils.data.get_worker_info()
        rng = random.Random(self.seed * 1000 + (info.id if info else 0))
        while True:
            xs, ys = [], []
            for _ in range(self.n_img):
                base = random_dihedral(rng.choice(self.images), rng)
                xs.append(self.prep(to_gray3(base)))
                ys.append(0)
                for k, aug in enumerate(self.augs, start=1):
                    xs.append(self.prep(to_gray3(aug(base, rng))))
                    ys.append(k)
            yield torch.stack(xs), torch.tensor(ys)


def monitor(model: CutPasteNet, device: str, train_imgs, val_ok_imgs, val_def_imgs) -> float:
    """Contrôle anti-raccourci : AUROC de Val-DEF contre Val-OK. N'influence pas l'entraînement."""
    from sklearn.metrics import roc_auc_score

    from casting_lab.methods.baseline_maha.gaussian import fit_gaussian, mahalanobis

    feats = CutPasteFeatures(model, device=device)
    g = fit_gaussian(feats.extract(iter(train_imgs), len(train_imgs)))
    s_ok = mahalanobis(g, feats.extract(iter(val_ok_imgs), len(val_ok_imgs)))
    s_def = mahalanobis(g, feats.extract(iter(val_def_imgs), len(val_def_imgs)))
    model.train()
    return float(roc_auc_score(np.r_[np.zeros(len(s_ok)), np.ones(len(s_def))], np.r_[s_ok, s_def]))


def save_atomic(obj, path: Path) -> None:
    """Écrit d'abord un fichier temporaire, puis le renomme : une coupure ne laisse jamais de fichier à moitié écrit."""
    tmp = path.with_name(path.name + ".tmp")
    torch.save(obj, tmp)
    os.replace(tmp, path)


def open_log(path: Path, start_epoch: int):
    """Journal d'entraînement ; à la reprise, retire les lignes des époques postérieures au checkpoint."""
    header = ["epoch", "loss", "pretext_accuracy", "lr", "control_auroc_val", "seconds"]
    kept = []
    if start_epoch > 0 and path.exists():
        with open(path, newline="", encoding="utf-8") as f:
            kept = [r for r in csv.reader(f)][1:]
        kept = [r for r in kept if r and int(r[0]) <= start_epoch]
    f = open(path, "w", newline="", encoding="utf-8")
    writer = csv.writer(f)
    writer.writerow(header)
    writer.writerows(kept)
    f.flush()
    return f, writer


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--variant", choices=sorted(VARIANTS), default="cutpaste")
    ap.add_argument("--raw", type=Path, default=REPO_ROOT / "data" / "raw")
    ap.add_argument("--splits", default="v1")
    ap.add_argument("--splits-dir", type=Path, default=SPLITS_DIR)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--epochs", type=int, default=256)
    ap.add_argument("--steps-per-epoch", type=int, default=256)
    ap.add_argument("--batch", type=int, default=None, help="défaut : 64 (96 en 3-way), comme l'article")
    ap.add_argument("--lr", type=float, default=0.03)
    ap.add_argument("--momentum", type=float, default=0.9)
    ap.add_argument("--weight-decay", type=float, default=3e-5)
    ap.add_argument("--monitor-every", type=int, default=16, help="époques entre deux contrôles anti-raccourci (0 = jamais)")
    ap.add_argument("--checkpoint-every", type=int, default=8)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--no-pretrained", action="store_true", help="pour les tests uniquement")
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")

    random.seed(a.seed)
    np.random.seed(a.seed)
    torch.manual_seed(a.seed)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    batch = a.batch or (96 if a.variant == "3way" else 64)
    a.out.mkdir(parents=True, exist_ok=True)

    manifest = load_manifest(a.splits, a.splits_dir)
    _, train_imgs = load_split_images(manifest, "train_ok", a.raw)
    val_ok_imgs = val_def_imgs = None
    if a.monitor_every:
        _, val_ok_imgs = load_split_images(manifest, "val_ok", a.raw)
        _, val_def_imgs = load_split_images(manifest, "val_def", a.raw)
    log.info("Train-OK : %d images · appareil : %s · variante : %s · lot : %d", len(train_imgs), device, a.variant, batch)

    data = PretextBatches(train_imgs, a.variant, batch, a.seed)
    model = CutPasteNet(n_classes=data.n_classes, pretrained=not a.no_pretrained).to(device)
    opt = torch.optim.SGD(model.parameters(), lr=a.lr, momentum=a.momentum, weight_decay=a.weight_decay)
    total = a.epochs * a.steps_per_epoch
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=total)
    scaler = torch.amp.GradScaler("cuda", enabled=device == "cuda")
    start_epoch = 0
    ckpt = a.out / "checkpoint.pt"
    if ckpt.exists():
        state = torch.load(ckpt, map_location=device, weights_only=False)
        model.load_state_dict(state["model"]), opt.load_state_dict(state["opt"]), sched.load_state_dict(state["sched"])
        start_epoch = state["epoch"]
        log.info("reprise à l'époque %d", start_epoch)

    run_config = {**{k: str(v) if isinstance(v, Path) else v for k, v in vars(a).items()}, "batch": batch,
                  "n_classes": data.n_classes, "images_per_batch": data.n_img, "device": device,
                  "gpu": torch.cuda.get_device_name(0) if device == "cuda" else None,
                  "torch": torch.__version__, "python": platform.python_version(), "n_train": len(train_imgs),
                  "selection_du_modele": "aucune : dernière époque", "img_size": IMG_SIZE}
    (a.out / "run_config.json").write_text(json.dumps(run_config, indent=2, ensure_ascii=False), encoding="utf-8")

    log_file, writer = open_log(a.out / "training_log.csv", start_epoch)

    loader = iter(DataLoader(data, batch_size=None, num_workers=a.workers if device == "cuda" else 0,
                             pin_memory=device == "cuda", persistent_workers=device == "cuda" and a.workers > 0))
    loss_fn = nn.CrossEntropyLoss()
    model.train()
    for epoch in range(start_epoch + 1, a.epochs + 1):
        t0, losses, correct, seen = time.perf_counter(), [], 0, 0
        for _ in range(a.steps_per_epoch):
            x, y = next(loader)
            x, y = x.to(device, non_blocking=True), y.to(device, non_blocking=True)
            with torch.autocast(device_type=device, dtype=torch.float16, enabled=device == "cuda"):
                _, logits = model(x)
                loss = loss_fn(logits, y)
            opt.zero_grad(set_to_none=True)
            scaler.scale(loss).backward()
            scaler.step(opt)
            scaler.update()
            sched.step()
            losses.append(loss.item())
            correct += int((logits.argmax(1) == y).sum())
            seen += len(y)
        control = ""
        if a.monitor_every and (epoch % a.monitor_every == 0 or epoch == a.epochs):
            control = round(monitor(model, device, train_imgs, val_ok_imgs, val_def_imgs), 4)
        writer.writerow([epoch, round(float(np.mean(losses)), 5), round(correct / seen, 4), sched.get_last_lr()[0], control,
                         round(time.perf_counter() - t0, 1)])
        log_file.flush()
        log.info("époque %d/%d · perte %.4f · précision prétexte %.3f%s", epoch, a.epochs, np.mean(losses), correct / seen,
                 f" · contrôle AUROC Val {control}" if control != "" else "")
        if epoch % a.checkpoint_every == 0 or epoch == a.epochs:
            save_atomic({"model": model.state_dict(), "opt": opt.state_dict(), "sched": sched.state_dict(), "epoch": epoch},
                        ckpt)
    log_file.close()
    save_atomic(model.state_dict(), a.out / "weights.pt")
    log.info("terminé : %s", a.out / "weights.pt")


if __name__ == "__main__":
    main()
