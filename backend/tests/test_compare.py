"""Comparaison appariée : données synthétiques, aucune image."""
import json

import numpy as np
import pandas as pd
import pytest

from casting_lab.eval import compare


def _write_method(root, name, val_scores, test_scores, val_groups, test_groups, labels):
    d = root / name
    d.mkdir(parents=True)
    pd.DataFrame({"path": [f"val/{i}.png" for i in range(len(val_scores))], "label": "ok", "collection": "300",
                  "group_id": val_groups, "score": val_scores}).to_csv(d / "scores_val_ok.csv", index=False)
    pd.DataFrame({"path": [f"test/{i}.png" for i in range(len(test_scores))], "label": labels, "collection": "300",
                  "group_id": test_groups, "score": test_scores}).to_csv(d / "scores_test.csv", index=False)


@pytest.fixture
def setup(tmp_path):
    """Val-OK : 10 groupes de 3 images ; test : 15 groupes OK et 15 groupes défectueux de 3 images."""
    rng = np.random.default_rng(0)
    val_groups = np.repeat(np.arange(10), 3)
    test_groups = np.repeat(np.arange(100, 130), 3)
    labels = np.where(test_groups < 115, "ok", "def")
    y = labels == "def"
    good_test = rng.normal(0, 1, len(y)) + 4 * y          # sépare bien les deux classes
    weak_test = rng.normal(0, 1, len(y)) + 0.3 * y        # sépare mal
    _write_method(tmp_path, "a_weak", rng.normal(0, 1, 30), weak_test, val_groups, test_groups, labels)
    _write_method(tmp_path, "b_good", rng.normal(0, 1, 30), good_test, val_groups, test_groups, labels)
    _write_method(tmp_path, "c_copy", *[pd.read_csv(tmp_path / "b_good" / f).score.to_numpy()
                                        for f in ("scores_val_ok.csv", "scores_test.csv")],
                  val_groups, test_groups, labels)
    (tmp_path / "leakage-effect").mkdir()  # dossier sans scores : ignoré
    return tmp_path


def _run(root, methods, **kw):
    vals, tests = compare.load_scores(root, methods)
    return compare.paired_bootstrap(vals, tests, methods, n_boot=200, **kw)


def test_identical_methods_give_exactly_zero_difference(setup):
    res = _run(setup, ["b_good", "c_copy"])
    for k, r in res["pairs"][0]["metrics"].items():
        assert r["observed"] == 0 and r["ci"] == [0.0, 0.0] and r["share_equal"] == 1.0, k
    assert compare.verdict(res["pairs"][0]["metrics"]["auroc"]["ci"]) == "non concluant"


def test_clearly_better_method_is_significant(setup):
    res = _run(setup, ["a_weak", "b_good"])
    r = res["pairs"][0]["metrics"]["auroc"]
    assert r["observed"] > 0.2 and r["ci"][0] > 0 and r["share_b_greater"] == 1.0
    assert compare.verdict(r["ci"]) == "B meilleur (significatif)"


def test_bonferroni_level_and_reproducibility(setup):
    methods = compare.discover(setup)
    assert methods == ["a_weak", "b_good", "c_copy"]
    r1, r2 = _run(setup, methods, seed=7), _run(setup, methods, seed=7)
    assert r1["n_pairs"] == 3 and r1["ci_level_per_pair"] == pytest.approx(1 - 0.05 / 3)
    assert json.dumps(r1) == json.dumps(r2)
    r3 = _run(setup, methods, seed=8)
    assert json.dumps(r1["pairs"]) != json.dumps(r3["pairs"])


def test_misaligned_scores_are_refused(setup):
    f = setup / "b_good" / "scores_test.csv"
    df = pd.read_csv(f)
    df.loc[0, "group_id"] = 999
    df.to_csv(f, index=False)
    with pytest.raises(ValueError, match="appariée impossible"):
        compare.load_scores(setup, ["a_weak", "b_good"])


def test_cli_writes_report(setup):
    out = setup / "comparison-test"
    compare.main(["--results", str(setup), "--methods", "a_weak", "b_good", "--out", str(out), "--n-boot", "50"])
    res = json.loads((out / "paired_bootstrap.json").read_text(encoding="utf-8"))
    assert res["methods"] == ["a_weak", "b_good"] and res["counts"]["test_ok_groups"] == 15
    assert "ΔAUROC" in (out / "report.md").read_text(encoding="utf-8")
