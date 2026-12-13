import io
import json

import numpy as np
from PIL import Image


def _png() -> bytes:
    buf = io.BytesIO()
    Image.new("L", (300, 300), 128).save(buf, format="PNG")
    return buf.getvalue()


def _inspect(c, data: bytes = None, name="x.png", mime="image/png"):
    return c.post("/api/inspect", files={"file": (name, _png() if data is None else data, mime)})


def test_health(make_client):
    with make_client() as c:
        assert c.get("/api/health").json() == {"status": "ok", "methods_loaded": 0}


def test_inspect_without_methods_returns_empty_results(make_client):
    with make_client() as c:
        r = _inspect(c)
        assert r.status_code == 200
        body = r.json()
        assert (body["width"], body["height"]) == (300, 300)
        assert body["results"] == []


def test_inspect_rejects_non_image(make_client):
    with make_client() as c:
        assert _inspect(c, b"pas une image", "x.txt", "text/plain").status_code == 400


def test_inspect_rejects_truncated_image(make_client):
    with make_client() as c:
        assert _inspect(c, _png()[:200]).status_code == 400


def test_malformed_method_json_does_not_block_other_methods(make_client):
    specs = {
        "a_malformed": '{"class": ',
        "b_missing_class": '{"threshold": 1.0}',
        "c_bad_import": '{"class": "module_inexistant:Rien"}',
        "d_good": '{"class": "fake_detectors:Constant", "threshold": 2.0}',
    }
    with make_client(specs) as c:
        assert c.get("/api/health").json()["methods_loaded"] == 1
        assert [m["name"] for m in c.get("/api/methods").json()] == ["constant"]


def test_failing_method_is_isolated(make_client):
    specs = {
        "broken": '{"class": "fake_detectors:Broken", "threshold": 1.0}',
        "constant": '{"class": "fake_detectors:Constant", "threshold": 2.0}',
        "nan": '{"class": "fake_detectors:NaNScore", "threshold": 1.0}',
    }
    with make_client(specs) as c:
        r = _inspect(c)
        assert r.status_code == 200
        results = {x["method"]: x for x in r.json()["results"]}
        assert results["broken"]["decision"] == "error"
        assert results["broken"]["score"] is None
        assert results["broken"]["error"]
        assert results["nan"]["decision"] == "error"
        assert results["constant"]["decision"] == "defective"  # 3.0 >= 2.0
        assert results["constant"]["error"] is None


def test_score_below_threshold_is_ok(make_client):
    with make_client({"c": '{"class": "fake_detectors:Constant", "threshold": 5.0}'}) as c:
        assert _inspect(c).json()["results"][0]["decision"] == "ok"  # 3.0 < 5.0


def test_val_ok_distribution_and_percentile(make_client, tmp_path):
    c = make_client({"c": '{"class": "fake_detectors:Constant", "threshold": 2.0}'})
    np.save(tmp_path / "c" / "val_ok_scores.npy", np.arange(10, dtype=float))  # 0, 1, …, 9
    with c:
        hist = c.get("/api/methods").json()[0]["val_ok"]
        assert hist["n"] == 10 and sum(hist["counts"]) == 10
        assert len(hist["bin_edges"]) == len(hist["counts"]) + 1
        assert hist["bin_edges"][0] == 0.0 and hist["bin_edges"][-1] == 9.0
        result = _inspect(c).json()["results"][0]
        assert result["val_ok_percentile"] == 30.0  # score 3.0 : 0, 1 et 2 sont en dessous


def test_without_val_ok_file_distribution_is_absent(make_client):
    with make_client({"c": '{"class": "fake_detectors:Constant", "threshold": 2.0}'}) as c:
        assert c.get("/api/methods").json()[0]["val_ok"] is None
        assert _inspect(c).json()["results"][0]["val_ok_percentile"] is None


def test_unreadable_val_ok_file_keeps_method(make_client, tmp_path):
    c = make_client({"c": '{"class": "fake_detectors:Constant", "threshold": 2.0}'})
    (tmp_path / "c" / "val_ok_scores.npy").write_bytes(b"pas un tableau numpy")
    with c:
        methods = c.get("/api/methods").json()
        assert len(methods) == 1 and methods[0]["val_ok"] is None


def test_results_summaries_are_read_from_results_dir(make_client, tmp_path, monkeypatch):
    res = tmp_path / "results"
    (res / "m1").mkdir(parents=True)
    (res / "m1" / "metrics.json").write_text(json.dumps({
        "method": "m1", "main_fpr": 0.05, "ranking": {"auroc": 0.8, "pr_auc": 0.7, "prevalence": 0.5},
        "ci95_group_bootstrap": {"auroc": [0.6, 0.9]}, "counts": {"test_ok_images": 3, "test_def_images": 4},
        "latence_inference": {"median_ms": 27.0}}), encoding="utf-8")
    (res / "autre").mkdir()
    (res / "autre" / "metrics.json").write_text('{"A": {}}', encoding="utf-8")  # pas un résultat de méthode
    (res / "casse").mkdir()
    (res / "casse" / "metrics.json").write_text("{pas du json", encoding="utf-8")
    monkeypatch.setenv("CASTING_RESULTS", str(res))
    with make_client() as c:
        body = c.get("/api/results").json()
    assert body == [{"method": "m1", "auroc": 0.8, "auroc_ci95": [0.6, 0.9], "pr_auc": 0.7, "prevalence": 0.5,
                     "test_images": 7, "latency_median_ms": 27.0, "main_fpr": 0.05, "accuracy_at_main_fpr": None}]


def test_accuracy_is_computed_from_threshold_counts(make_client, tmp_path, monkeypatch):
    res = tmp_path / "results" / "m1"
    res.mkdir(parents=True)
    (res / "metrics.json").write_text(json.dumps({
        "method": "m1", "main_fpr": 0.05, "ranking": {"auroc": 0.8, "pr_auc": 0.7, "prevalence": 0.5},
        "at_threshold": {"0.05": {"tp": 3, "fp": 1, "tn": 5, "fn": 1}}}), encoding="utf-8")
    monkeypatch.setenv("CASTING_RESULTS", str(tmp_path / "results"))
    with make_client() as c:
        assert c.get("/api/results").json()[0]["accuracy_at_main_fpr"] == 0.8  # (3 + 5) / 10


def test_system_reports_real_memory(make_client):
    with make_client() as c:
        body = c.get("/api/system").json()
    assert body["methods_loaded"] == 0
    assert 10 < body["memory_mb"] < 100_000  # Windows et Linux sont gérés : la mesure ne doit pas être absente


def test_missing_threshold_gives_no_threshold(make_client):
    with make_client({"c": '{"class": "fake_detectors:Constant"}'}) as c:
        result = _inspect(c).json()["results"][0]
        assert result["decision"] == "no_threshold"
        assert result["threshold"] is None


def _method_result(root, name, curves=True):
    d = root / name
    d.mkdir(parents=True)
    (d / "metrics.json").write_text(json.dumps({"method": name, "ranking": {"auroc": 0.9}}), encoding="utf-8")
    (d / "scores_test.csv").write_text("path,label,group_id,score\n", encoding="utf-8")
    if curves:
        (d / "curves.json").write_text('{"roc": {"fpr": [0, 1], "tpr": [0, 1]}}', encoding="utf-8")


def test_result_detail_returns_stored_files(make_client, tmp_path, monkeypatch):
    res = tmp_path / "results"
    _method_result(res, "m1")
    _method_result(res, "m2", curves=False)
    (res / "autre").mkdir()
    (res / "autre" / "metrics.json").write_text('{"A": {}}', encoding="utf-8")
    monkeypatch.setenv("CASTING_RESULTS", str(res))
    with make_client() as c:
        body = c.get("/api/results/m1").json()
        assert body["metrics"]["ranking"]["auroc"] == 0.9
        assert body["curves"]["roc"]["tpr"] == [0, 1]
        assert c.get("/api/results/m2").json()["curves"] is None  # pas encore de courbes : signalé, pas inventé
        assert c.get("/api/results/autre").status_code == 404  # pas une évaluation de méthode
        assert c.get("/api/results/inconnue").status_code == 404
        assert c.get("/api/results/..%2F..%2Fsecret").status_code == 404


def test_comparison_flags_stale_results(make_client, tmp_path, monkeypatch):
    res = tmp_path / "results"
    monkeypatch.setenv("CASTING_RESULTS", str(res))
    _method_result(res, "m1")
    _method_result(res, "m2")
    comp = res / "comparison-v1"
    comp.mkdir()
    f = comp / "paired_bootstrap.json"
    f.write_text(json.dumps({"methods": ["m1", "m2"], "pairs": []}), encoding="utf-8")
    import os
    for m in ("m1", "m2"):  # scores plus anciens que la comparaison
        os.utime(res / m / "scores_test.csv", (f.stat().st_mtime - 60,) * 2)
    with make_client() as c:
        body = c.get("/api/comparison").json()
        assert body["stale"] is False and body["stale_reasons"] == [] and body["methods"] == ["m1", "m2"]
        _method_result(res, "m3")  # nouvelle méthode évaluée après la comparaison
        os.utime(res / "m1" / "scores_test.csv", (f.stat().st_mtime + 60,) * 2)  # scores de m1 réécrits
        body = c.get("/api/comparison").json()
        assert body["stale"] is True
        assert any("m3" in r for r in body["stale_reasons"]) and any("m1" in r for r in body["stale_reasons"])


def test_comparison_absent_is_404(make_client, tmp_path, monkeypatch):
    monkeypatch.setenv("CASTING_RESULTS", str(tmp_path / "vide"))
    with make_client() as c:
        assert c.get("/api/comparison").status_code == 404
