"""Tests de la baseline et de l'évaluateur, sur données synthétiques (aucun téléchargement de poids)."""
import json

import numpy as np
import pandas as pd
import pytest
from PIL import Image

from casting_lab.eval.evaluate import evaluate, group_bootstrap, rates_at, threshold_at_fpr
from casting_lab.methods.baseline_maha.detector import BaselineMahaDetector
from casting_lab.methods.baseline_maha.gaussian import fit_gaussian, load_gaussian, mahalanobis, save_gaussian


# --------------------------------------------------------------------------- gaussienne

def test_mahalanobis_matches_known_gaussian():
    rng = np.random.default_rng(0)
    x = rng.normal(size=(20_000, 4))
    g = fit_gaussian(x)
    assert mahalanobis(g, np.zeros((1, 4)))[0] < 0.1  # la moyenne est au centre
    d2 = mahalanobis(g, rng.normal(size=(20_000, 4))) ** 2
    assert abs(d2.mean() - 4) < 0.15  # d² suit un khi-deux à 4 degrés de liberté : moyenne 4
    assert mahalanobis(g, np.array([[10.0, 0, 0, 0]]))[0] > 9


def test_mahalanobis_accounts_for_correlation():
    # Deux variables très corrélées : s'écarter « contre » la corrélation est plus anormal qu'avec elle.
    rng = np.random.default_rng(1)
    a = rng.normal(size=5000)
    x = np.c_[a, a + 0.1 * rng.normal(size=5000)]
    g = fit_gaussian(x)
    along, against = mahalanobis(g, np.array([[1.0, 1.0], [1.0, -1.0]]))
    assert against > 5 * along


def test_gaussian_save_load_roundtrip(tmp_path):
    g = fit_gaussian(np.random.default_rng(2).normal(size=(500, 3)))
    save_gaussian(g, tmp_path / "g.npz")
    h = load_gaussian(tmp_path / "g.npz")
    x = np.random.default_rng(3).normal(size=(10, 3))
    np.testing.assert_allclose(mahalanobis(g, x), mahalanobis(h, x))
    assert h.n_samples == 500 and 0 <= h.shrinkage <= 1


# --------------------------------------------------------------------------- détecteur (contrat)

class FakeFeatures:
    """Caractéristiques jouets : moyenne et écart-type des pixels, puis bruit fixe pour avoir 3 dimensions."""

    def __call__(self, images):
        out = []
        for im in images:
            a = np.asarray(im.convert("L"), dtype=np.float64) / 255
            out.append([a.mean(), a.std(), a[: a.shape[0] // 2].mean()])
        return np.array(out)


def _img(level: float, noise: float, seed: int) -> Image.Image:
    rng = np.random.default_rng(seed)
    a = np.clip(level + noise * rng.normal(size=(32, 32)), 0, 1)
    return Image.fromarray((a * 255).astype(np.uint8)).convert("RGB")


def test_detector_contract(tmp_path, monkeypatch):
    monkeypatch.setattr(BaselineMahaDetector, "feature_factory", staticmethod(FakeFeatures))
    normals = [_img(0.5, 0.05, s) for s in range(200)]
    g = fit_gaussian(FakeFeatures()(normals))
    save_gaussian(g, tmp_path / "gaussian.npz")
    config = {"name": "baseline-test", "display_name": "Baseline (test)"}
    (tmp_path / "config.json").write_text(json.dumps(config), encoding="utf-8")

    det = BaselineMahaDetector.load(tmp_path)
    probe = [_img(0.5, 0.05, 999), _img(0.9, 0.3, 1000)]  # une image normale, une évidemment anormale
    s = det.score(probe)
    assert s.shape == (2,) and s.dtype.kind == "f"
    assert s[1] > s[0], "plus haut = plus anormal"
    np.testing.assert_allclose(BaselineMahaDetector.load(tmp_path).score(probe), s)  # rechargement = mêmes scores
    assert det.info.name == "baseline-test" and det.info.uses_real_defects is False and det.info.has_anomaly_map is False


# --------------------------------------------------------------------------- évaluateur

def test_threshold_gives_target_fpr_on_val():
    val = np.arange(100, dtype=float)
    thr = threshold_at_fpr(val, 0.05)
    assert thr == 95.0 and (val >= thr).mean() == pytest.approx(0.05)


def test_rates_at_threshold():
    y = np.array([False, False, True, True])
    r = rates_at(y, np.array([0.1, 0.6, 0.4, 0.9]), 0.5)
    assert (r["tp"], r["fp"], r["tn"], r["fn"]) == (1, 1, 1, 1)
    assert r["recall_tpr"] == 0.5 and r["fpr"] == 0.5


def _frames(separation: float, seed: int = 0):
    rng = np.random.default_rng(seed)
    val = pd.DataFrame({"group_id": np.repeat(np.arange(20), 10), "score": rng.normal(size=200)})
    ok = pd.DataFrame({"label": "ok", "group_id": np.repeat(np.arange(100, 130), 5), "score": rng.normal(size=150)})
    de = pd.DataFrame({"label": "def", "group_id": np.repeat(np.arange(200, 240), 5), "score": rng.normal(size=200) + separation})
    return val, pd.concat([ok, de], ignore_index=True)


def test_evaluate_perfect_separation_and_ci():
    val, test = _frames(separation=50)
    r = evaluate("m", val, test, n_boot=200, seed=1)
    assert r["ranking"]["auroc"] == 1.0
    lo, hi = r["ci95_group_bootstrap"]["auroc"]
    assert lo == pytest.approx(1.0) and hi == pytest.approx(1.0)
    assert r["at_threshold"]["0.05"]["recall_tpr"] == 1.0
    assert r["counts"]["test_ok_groups"] == 30


def test_group_bootstrap_is_deterministic_and_brackets_estimate():
    val, test = _frames(separation=1.0)
    a = group_bootstrap(val, test, n_boot=300, seed=5)
    assert a == group_bootstrap(val, test, n_boot=300, seed=5)
    point = evaluate("m", val, test, n_boot=10, seed=5)["ranking"]["auroc"]
    assert a["auroc"][0] <= point <= a["auroc"][1]
    assert 0.6 < point < 0.95
