"""Courbes du module B : données synthétiques, aucune image."""
import json

import numpy as np
import pandas as pd

from casting_lab.eval import curves


def _frames():
    val = pd.DataFrame({"score": [0.0, 1.0, 2.0, 3.0]})
    test = pd.DataFrame({"label": ["ok", "ok", "def", "def", "def"], "score": [0.5, 1.5, 2.5, 3.5, 10.0]})
    return val, test


def test_roc_of_perfect_separation_reaches_top_left():
    val, test = _frames()
    roc = curves.compute_curves(val, test)["roc"]
    assert roc["fpr"][0] == 0.0 and roc["tpr"][0] == 0.0
    assert roc["fpr"][-1] == 1.0 and roc["tpr"][-1] == 1.0
    assert any(f == 0.0 and t == 1.0 for f, t in zip(roc["fpr"], roc["tpr"]))  # tous les défauts avant toute fausse alarme


def test_histograms_share_bins_and_keep_every_score():
    val, test = _frames()
    h = curves.compute_curves(val, test, n_bins=5)["histograms"]
    assert h["scale"] == "linear"  # un score vaut 0 : pas d'échelle log
    assert len(h["edges"]) == 6
    assert h["edges"][0] == 0.0 and h["edges"][-1] == 10.0  # toute l'étendue, valeur extrême comprise
    assert sum(h["val_ok"]) == 4 and sum(h["test_ok"]) == 2 and sum(h["test_def"]) == 3
    assert h["test_def"][-1] == 1  # le score 10.0 tombe dans le dernier intervalle (borne incluse)


def test_constant_scores_do_not_crash():
    val = pd.DataFrame({"score": [1.0, 1.0]})
    test = pd.DataFrame({"label": ["ok", "def"], "score": [1.0, 1.0]})
    h = curves.compute_curves(val, test)["histograms"]
    assert sum(h["val_ok"]) == 2 and sum(h["test_ok"]) + sum(h["test_def"]) == 2


def test_cli_writes_curves_for_methods_with_scores(tmp_path):
    val, test = _frames()
    d = tmp_path / "m1"
    d.mkdir()
    val.assign(path="v", group_id=0).to_csv(d / "scores_val_ok.csv", index=False)
    test.assign(path="t", group_id=0).to_csv(d / "scores_test.csv", index=False)
    (tmp_path / "leakage-effect").mkdir()  # sans scores : ignoré
    curves.main(["--results", str(tmp_path)])
    data = json.loads((d / "curves.json").read_text(encoding="utf-8"))
    assert set(data) == {"roc", "histograms"}
    assert not (tmp_path / "leakage-effect" / "curves.json").exists()
    assert np.isclose(sum(data["histograms"]["test_def"]), 3)


def test_wide_positive_scores_use_log_bins():
    val = pd.DataFrame({"score": [10.0, 12.0, 15.0]})
    test = pd.DataFrame({"label": ["ok", "def", "def"], "score": [20.0, 80.0, 10000.0]})
    h = curves.compute_curves(val, test, n_bins=3)["histograms"]
    assert h["scale"] == "log"
    assert np.allclose(h["edges"], [10.0, 100.0, 1000.0, 10000.0])
    assert h["val_ok"] == [3, 0, 0] and h["test_ok"] == [1, 0, 0] and h["test_def"] == [1, 0, 1]


def test_narrow_positive_scores_stay_linear():
    val = pd.DataFrame({"score": [0.2, 0.3]})
    test = pd.DataFrame({"label": ["ok", "def"], "score": [0.25, 0.9]})
    assert curves.compute_curves(val, test)["histograms"]["scale"] == "linear"  # rapport 4,5 < 20
