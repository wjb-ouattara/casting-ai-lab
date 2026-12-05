import io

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


def test_missing_threshold_gives_no_threshold(make_client):
    with make_client({"c": '{"class": "fake_detectors:Constant"}'}) as c:
        result = _inspect(c).json()["results"][0]
        assert result["decision"] == "no_threshold"
        assert result["threshold"] is None
