"""Analyse d'erreurs (module D) : données synthétiques, aucune image."""
import json
import os

import numpy as np
import pandas as pd
import pytest

from casting_lab.eval.errors import analyse, load_thresholds, main, val_ok_rank

# Test : 4 images OK (pièces 1, 1, 2, 3) puis 3 défectueuses (pièces 10, 10, 11).
TEST = pd.DataFrame({
    "path": [f"t{i}.jpeg" for i in range(7)],
    "label": ["ok"] * 4 + ["def"] * 3,
    "group_id": [1, 1, 2, 3, 10, 10, 11],
    "collection": ["300"] * 7,
    # a : fausse alarme sur les deux images de la pièce 1, manque la pièce 11.
    "a": [5.0, 6.0, 1.0, 1.0, 9.0, 9.0, 2.0],
    # b : fausse alarme sur la pièce 2, manque la pièce 11 et une image de la pièce 10.
    "b": [1.0, 1.0, 7.0, 1.0, 9.0, 1.0, 1.0],
})
VALS = pd.DataFrame({"path": ["v0", "v1", "v2", "v3"], "group_id": [5, 5, 6, 6],
                     "a": [0.0, 1.0, 2.0, 3.0], "b": [0.0, 1.0, 2.0, 3.0]})
THR = {"a": {"0.05": 4.0}, "b": {"0.05": 4.0}}


def _res():
    return analyse(VALS, TEST, ["a", "b"], THR, main_fpr=0.05)


def test_false_positives_and_negatives_count_images_and_pieces():
    pm = _res()["by_threshold"]["0.05"]["per_method"]
    assert pm["a"]["fp"] == {"images": 2, "groups": 1}  # deux images, une seule pièce
    assert pm["a"]["fn"] == {"images": 1, "groups": 1}
    assert pm["b"]["fp"] == {"images": 1, "groups": 1}
    assert pm["b"]["fn"] == {"images": 2, "groups": 2}
    assert pm["a"]["errors"] == {"images": 3, "groups": 2}


def test_score_equal_to_threshold_is_defective():
    t = TEST.assign(a=[4.0, 1, 1, 1, 9, 9, 9])  # score = seuil sur une image OK : fausse alarme
    res = analyse(VALS, t, ["a", "b"], THR)
    assert res["by_threshold"]["0.05"]["per_method"]["a"]["fp"]["images"] == 1


def test_patterns_partition_each_class():
    b = _res()["by_threshold"]["0.05"]
    pats = b["patterns"]
    assert len(pats) == 2 * 4  # 2 classes × tous les sous-ensembles de {a, b}
    for label, n in (("ok", 4), ("def", 3)):
        assert sum(p["images"] for p in pats if p["label"] == label) == n
    both_def = next(p for p in pats if p["label"] == "def" and p["wrong"] == ["a", "b"])
    assert both_def == {"label": "def", "wrong": ["a", "b"], "images": 1, "groups": 1}  # pièce 11, manquée par tous
    assert b["all_wrong"]["def"] == {"images": 1, "groups": 1}
    assert b["all_wrong"]["ok"] == {"images": 0, "groups": 0}
    assert b["all_right"]["images"] == 2  # t3 et t4
    assert b["disagreement"]["images"] == 4  # t0, t1, t2, t5


def test_cases_list_only_misjudged_images_with_comparable_ranks():
    cases = _res()["cases"]
    assert sorted(c["path"] for c in cases) == ["t0.jpeg", "t1.jpeg", "t2.jpeg", "t5.jpeg", "t6.jpeg"]
    t6 = next(c for c in cases if c["path"] == "t6.jpeg")
    assert t6["wrong"]["0.05"] == ["a", "b"]
    assert t6["scores"] == {"a": 2.0, "b": 1.0}
    assert t6["val_ok_rank"] == {"a": 0.5, "b": 0.25}  # part des Val-OK strictement en dessous


def test_val_ok_rank_bounds():
    assert list(val_ok_rank(np.array([1.0, 2.0, 3.0, 4.0]), np.array([0.0, 2.5, 4.0, 9.0]))) == [0.0, 0.5, 0.75, 1.0]


def _write_method(root, name, scores_test, thresholds):
    d = root / name
    d.mkdir(parents=True)
    TEST[["path", "label", "collection", "group_id"]].assign(score=scores_test).to_csv(d / "scores_test.csv", index=False)
    VALS[["path", "group_id"]].assign(label="ok", score=VALS["a"]).to_csv(d / "scores_val_ok.csv", index=False)
    (d / "metrics.json").write_text(json.dumps({"method": name, "main_fpr": 0.05, "thresholds": thresholds,
                                                "ranking": {"auroc": 0.5}}), encoding="utf-8")


def test_thresholds_keep_only_common_targets(tmp_path):
    _write_method(tmp_path, "a", TEST.a, {"0.05": 4.0, "0.01": 8.0})
    _write_method(tmp_path, "b", TEST.b, {"0.05": 4.0})
    thr, main_fpr = load_thresholds(tmp_path, ["a", "b"])
    assert thr == {"a": {"0.05": 4.0}, "b": {"0.05": 4.0}} and main_fpr == 0.05


def test_main_writes_json_and_report(tmp_path):
    _write_method(tmp_path, "a", TEST.a, {"0.05": 4.0, "0.01": 8.0})
    _write_method(tmp_path, "b", TEST.b, {"0.05": 4.0, "0.01": 8.0})
    main(["--results", str(tmp_path)])
    res = json.loads((tmp_path / "errors-v1" / "errors.json").read_text(encoding="utf-8"))
    assert res["methods"] == ["a", "b"] and res["fprs"] == ["0.05", "0.01"]
    assert res["by_threshold"]["0.05"]["per_method"]["a"]["fp"]["images"] == 2
    assert res["cases"][0]["collection"] == "300"
    report = (tmp_path / "errors-v1" / "report.md").read_text(encoding="utf-8")
    assert "Défauts manqués par toutes les méthodes : 1 image (1 pièce)" in report


def test_mismatched_test_sets_are_refused(tmp_path):
    _write_method(tmp_path, "a", TEST.a, {"0.05": 4.0})
    _write_method(tmp_path, "b", TEST.b, {"0.05": 4.0})
    csv = tmp_path / "b" / "scores_test.csv"
    pd.read_csv(csv).iloc[:-1].to_csv(csv, index=False)  # une image en moins
    with pytest.raises(ValueError, match="appariée"):
        main(["--results", str(tmp_path)])


# --- Route d'API ---------------------------------------------------------------------------------------------------

def test_errors_route_returns_analysis_and_flags_stale(make_client, tmp_path, monkeypatch):
    res = tmp_path / "results"
    _write_method(res, "a", TEST.a, {"0.05": 4.0})
    _write_method(res, "b", TEST.b, {"0.05": 4.0})
    main(["--results", str(res)])
    f = res / "errors-v1" / "errors.json"
    for m in ("a", "b"):
        for n in ("scores_test.csv", "metrics.json"):
            os.utime(res / m / n, (f.stat().st_mtime - 60,) * 2)
    monkeypatch.setenv("CASTING_RESULTS", str(res))
    monkeypatch.setenv("CASTING_SPLITS", str(tmp_path / "pas-de-splits"))  # dataset indisponible
    with make_client() as c:
        body = c.get("/api/errors").json()
        assert body["stale"] is False and body["methods"] == ["a", "b"]
        assert body["images_available"] is False
        assert all(case["sample_id"] is None for case in body["cases"])
        os.utime(res / "a" / "metrics.json", (f.stat().st_mtime + 60,) * 2)  # seuils de a réécrits
        body = c.get("/api/errors").json()
        assert body["stale"] is True and any("a" in r for r in body["stale_reasons"])


def test_errors_route_absent_is_404(make_client, tmp_path, monkeypatch):
    monkeypatch.setenv("CASTING_RESULTS", str(tmp_path / "vide"))
    with make_client() as c:
        assert c.get("/api/errors").status_code == 404
