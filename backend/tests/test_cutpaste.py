"""Tests CutPaste sur CPU, données synthétiques, réseau non pré-entraîné (aucun téléchargement)."""
import csv
import json
import random

import numpy as np
import pandas as pd
import pytest
from PIL import Image

from casting_lab.methods.baseline_maha.gaussian import fit_gaussian, mahalanobis, save_gaussian
from casting_lab.methods.cutpaste import train as train_mod
from casting_lab.methods.cutpaste.augment import CutPaste, Scar
from casting_lab.methods.cutpaste.detector import CutPasteDetector
from casting_lab.methods.cutpaste.model import CutPasteFeatures, load_model
from casting_lab.methods.cutpaste.train import PretextBatches


def _piece(seed: int, size: int = 256) -> Image.Image:
    rng = np.random.default_rng(seed)
    a = rng.integers(0, 256, (size, size), dtype=np.uint8)
    return Image.fromarray(a, "L")


def _outside_disc(size: int, radius_frac: float = 0.4) -> np.ndarray:
    yy, xx = np.mgrid[:size, :size]
    c = size / 2
    return np.hypot(yy + 0.5 - c, xx + 0.5 - c) > radius_frac * size + 1.5


@pytest.mark.parametrize("aug", [CutPaste(), Scar()])
def test_augmentation_stays_inside_the_piece(aug):
    img = _piece(0)
    outside = _outside_disc(img.width)
    for seed in range(30):
        out = aug(img, random.Random(seed))
        a, b = np.asarray(img), np.asarray(out)
        assert out.size == img.size and out.mode == img.mode
        assert (a != b).any(), "l'image doit être modifiée"
        assert (a[outside] == b[outside]).all(), "rien ne doit changer hors du disque de la pièce"


def test_augmentation_is_reproducible():
    img = _piece(1)
    a = CutPaste()(img, random.Random(7))
    b = CutPaste()(img, random.Random(7))
    assert np.array_equal(np.asarray(a), np.asarray(b))


@pytest.mark.parametrize("variant,batch,n_classes", [("cutpaste", 64, 2), ("scar", 64, 2), ("3way", 96, 3)])
def test_batches_pair_normal_and_synthetic(variant, batch, n_classes):
    data = PretextBatches([_piece(s) for s in range(5)], variant, batch, seed=0)
    x, y = next(iter(data))
    assert data.n_classes == n_classes
    assert x.shape == (batch, 3, 256, 256)
    assert np.bincount(y.numpy()).tolist() == [batch // n_classes] * n_classes


@pytest.fixture
def tiny_dataset(tmp_path):
    raw = tmp_path / "raw"
    rows = []
    for split, label, n in (("train_ok", "ok", 6), ("val_ok", "ok", 4), ("val_def", "def", 4), ("test", "ok", 2)):
        for k in range(n):
            p = f"{split}/{label}_{k}.png"
            (raw / split).mkdir(parents=True, exist_ok=True)
            _piece(len(rows), 300).convert("RGB").save(raw / p)
            rows.append({"path": p, "label": label, "collection": "300", "official_split": "", "group_id": len(rows),
                         "split": split, "reason": ""})
    (tmp_path / "splits" / "v1").mkdir(parents=True)
    pd.DataFrame(rows).to_csv(tmp_path / "splits" / "v1" / "manifest.csv", index=False)
    return raw, tmp_path / "splits"


def test_resume_after_interruption_keeps_log_consistent(tiny_dataset, tmp_path, monkeypatch):
    """Coupure de session (Colab) entre deux checkpoints : le journal ne doit contenir ni doublon ni trou."""
    raw, splits_dir = tiny_dataset
    out = tmp_path / "run"
    common = ["--variant", "cutpaste", "--raw", str(raw), "--splits-dir", str(splits_dir), "--out", str(out),
              "--steps-per-epoch", "1", "--batch", "4", "--monitor-every", "1", "--checkpoint-every", "2",
              "--workers", "0", "--no-pretrained", "--epochs", "4"]
    real_monitor, calls = train_mod.monitor, []

    def crashing_monitor(*args):
        calls.append(1)
        if len(calls) == 4:  # époques 1 à 3 journalisées, checkpoint à l'époque 2, coupure pendant l'époque 4
            raise KeyboardInterrupt("coupure simulée")
        return real_monitor(*args)

    monkeypatch.setattr(train_mod, "monitor", crashing_monitor)
    with pytest.raises(KeyboardInterrupt):
        train_mod.main(common)
    assert [r["epoch"] for r in csv.DictReader(open(out / "training_log.csv", encoding="utf-8"))] == ["1", "2", "3"]
    assert not (out / "weights.pt").exists()

    monkeypatch.setattr(train_mod, "monitor", real_monitor)
    train_mod.main(common)  # reprend à l'époque 2 : la ligne 3 est retirée puis recalculée
    rows = list(csv.DictReader(open(out / "training_log.csv", encoding="utf-8")))
    assert [r["epoch"] for r in rows] == ["1", "2", "3", "4"]
    assert (out / "weights.pt").exists()
    assert not list(out.glob("*.tmp")), "aucun fichier temporaire ne doit rester"


def test_training_smoke_resume_and_detector_contract(tiny_dataset, tmp_path):
    raw, splits_dir = tiny_dataset
    out = tmp_path / "run"
    common = ["--variant", "cutpaste", "--raw", str(raw), "--splits-dir", str(splits_dir), "--out", str(out),
              "--steps-per-epoch", "2", "--batch", "4", "--monitor-every", "1", "--checkpoint-every", "1",
              "--workers", "0", "--no-pretrained"]
    train_mod.main(common + ["--epochs", "2"])
    train_mod.main(common + ["--epochs", "3"])  # reprend depuis le point de sauvegarde de l'époque 2
    rows = list(csv.DictReader(open(out / "training_log.csv", encoding="utf-8")))
    assert [r["epoch"] for r in rows] == ["1", "2", "3"]
    assert all(r["control_auroc_val"] != "" for r in rows)
    cfg = json.loads((out / "run_config.json").read_text(encoding="utf-8"))
    assert cfg["selection_du_modele"] == "aucune : dernière époque" and cfg["n_classes"] == 2

    # Contrat du détecteur : artefact sauvegardé puis rechargé -> mêmes scores, plus haut = plus anormal.
    model = load_model(out / "weights.pt", n_classes=2)
    feats = CutPasteFeatures(model)
    normals = [_piece(s, 300) for s in range(20)]
    g = fit_gaussian(feats(normals))
    art = tmp_path / "artifact"
    art.mkdir()
    (art / "weights.pt").write_bytes((out / "weights.pt").read_bytes())
    save_gaussian(g, art / "gaussian.npz")
    (art / "config.json").write_text(json.dumps({"name": "cutpaste-test", "display_name": "CutPaste (test)", "n_classes": 2}),
                                     encoding="utf-8")
    det = CutPasteDetector.load(art)
    probe = normals[:3]
    s = det.score(probe)
    assert s.shape == (3,)
    np.testing.assert_allclose(s, mahalanobis(g, feats(probe)), rtol=1e-4, atol=1e-4)
    assert det.info.name == "cutpaste-test" and det.info.uses_real_defects is False
