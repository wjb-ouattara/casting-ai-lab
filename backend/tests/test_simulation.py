"""Routes de simulation : manifeste et images temporaires, détecteur factice (jamais de vraies données)."""
import pandas as pd
import pytest
from PIL import Image


@pytest.fixture
def sim_data(tmp_path, monkeypatch):
    """Manifeste avec des images de test ET d'autres splits, pour vérifier qu'on ne tire que dans le test."""
    raw = tmp_path / "raw"
    rows = []
    for split, label, n in (("test", "ok", 3), ("test", "def", 2), ("train_ok", "ok", 4), ("val_ok", "ok", 2),
                            ("val_def", "def", 2)):
        for k in range(n):
            p = f"{split}/{label}_{k}.png"
            (raw / split).mkdir(parents=True, exist_ok=True)
            Image.new("L", (300, 300), 40 * k).save(raw / p)
            rows.append({"path": p, "label": label, "collection": "300", "official_split": "", "group_id": len(rows),
                         "split": split, "reason": ""})
    rows.append({"path": "test/exclu.png", "label": "ok", "collection": "300", "official_split": "", "group_id": 99,
                 "split": "excluded", "reason": "groupe à étiquettes mixtes"})
    splits = tmp_path / "splits"
    (splits / "v1").mkdir(parents=True)
    pd.DataFrame(rows).to_csv(splits / "v1" / "manifest.csv", index=False)
    monkeypatch.setenv("CASTING_RAW", str(raw))
    monkeypatch.setenv("CASTING_SPLITS", str(splits))
    return raw, splits


def test_unavailable_without_manifest(make_client, tmp_path, monkeypatch):
    monkeypatch.setenv("CASTING_SPLITS", str(tmp_path / "absent"))
    with make_client() as c:
        s = c.get("/api/simulation/status").json()
        assert s["available"] is False and "manifeste" in s["reason"] and s["n_test"] == 0
        r = c.get("/api/simulation/sample")
        assert r.status_code == 503 and "indisponible" in r.json()["detail"]
        assert c.post("/api/simulation/inspect/0").status_code == 503
        assert c.get("/api/health").status_code == 200  # le reste de l'API fonctionne


def test_unavailable_without_images(make_client, sim_data, tmp_path, monkeypatch):
    monkeypatch.setenv("CASTING_RAW", str(tmp_path / "vide"))
    with make_client() as c:
        s = c.get("/api/simulation/status").json()
        assert s["available"] is False and "absentes" in s["reason"]


def test_status_counts_only_test_split(make_client, sim_data):
    with make_client() as c:
        s = c.get("/api/simulation/status").json()
        assert s == {"available": True, "reason": None, "split_version": "v1", "n_test": 5, "n_ok": 3, "n_def": 2}


@pytest.mark.parametrize("label", ["any", "ok", "def"])
def test_samples_come_only_from_test_and_respect_label(make_client, sim_data, label):
    with make_client() as c:
        for _ in range(40):
            s = c.get("/api/simulation/sample", params={"label": label}).json()
            assert 0 <= s["sample_id"] < 5
            assert s["filename"] != "exclu.png"
            if label != "any":
                assert s["label"] == label
            img = c.get(f"/api/simulation/image/{s['sample_id']}")
            assert img.status_code == 200 and img.headers["content-type"] == "image/png"


def test_invalid_label_and_id_are_refused(make_client, sim_data):
    with make_client() as c:
        assert c.get("/api/simulation/sample", params={"label": "train"}).status_code == 422
        for bad in (5, -1):
            assert c.get(f"/api/simulation/image/{bad}").status_code == 404
            assert c.post(f"/api/simulation/inspect/{bad}").status_code == 404
        assert c.get("/api/simulation/image/..%2Fsecret").status_code in (404, 422)


def test_image_route_returns_the_test_file(make_client, sim_data):
    raw, _ = sim_data
    with make_client() as c:
        s = c.get("/api/simulation/sample", params={"label": "def"}).json()
        body = c.get(f"/api/simulation/image/{s['sample_id']}").content
        assert body == (raw / "test" / s["filename"]).read_bytes()


def test_inspect_returns_truth_and_real_decisions(make_client, sim_data):
    with make_client({"c": '{"class": "fake_detectors:Constant", "threshold": 2.0}'}) as c:
        s = c.get("/api/simulation/sample", params={"label": "ok"}).json()
        r = c.post(f"/api/simulation/inspect/{s['sample_id']}")
        assert r.status_code == 200
        body = r.json()
        assert body["label"] == "ok" and body["sample_id"] == s["sample_id"] and (body["width"], body["height"]) == (300, 300)
        [res] = body["results"]
        assert res["method"] == "constant" and res["score"] == 3.0 and res["decision"] == "defective"
