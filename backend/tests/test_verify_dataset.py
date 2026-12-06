"""Tests de la phase 0 sur des images synthétiques (jamais sur le dataset réel)."""
import json
import shutil

import numpy as np
import pandas as pd
import pytest
from PIL import Image

from casting_lab.data.verify_dataset import assign_groups, discover, phash8, run, star_edges

T = Image.Transpose
BG = 200


def _piece(seed: int, size: int = 512) -> Image.Image:
    """« Pièce » synthétique : disque texturé avec des taches sombres propres à chaque graine, sur fond uni."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[:size, :size]
    c = (size - 1) / 2
    r = np.hypot(yy - c, xx - c)
    tex = sum(
        np.asarray(Image.fromarray((rng.random((n, n)) * 255).astype(np.uint8)).resize((size, size), Image.Resampling.BICUBIC), dtype=np.float32) * w
        for n, w in ((8, 0.5), (32, 0.3), (128, 0.2))
    )
    img = np.where(r < 0.4 * size, tex, BG).astype(np.float32)
    for _ in range(40):  # défauts : taches sombres
        y, x = rng.integers(int(0.15 * size), int(0.85 * size), 2)
        img[np.hypot(yy - y, xx - x) < rng.integers(2, 7)] = 20
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).convert("RGB")


def _small(img: Image.Image) -> Image.Image:
    return img.resize((300, 300), Image.Resampling.BILINEAR)


@pytest.fixture
def raw(tmp_path):
    """Arborescence imitant data/raw : originaux 512, augmentations 300 en train et en test."""
    r = tmp_path / "raw"
    o = r / "casting_512x512" / "casting_512x512"
    d = r / "casting_data" / "casting_data"
    for p in (o / "ok_front", o / "def_front", d / "train/ok_front", d / "train/def_front", d / "test/ok_front", d / "test/def_front"):
        p.mkdir(parents=True)
    a, b, c = _piece(1), _piece(2), _piece(3)
    a.save(o / "ok_front/a.jpeg", quality=95)
    b.save(o / "def_front/b.jpeg", quality=95)
    s = 512
    _small(a).save(d / "train/ok_front/a_300.jpeg", quality=95)
    shutil.copy(d / "train/ok_front/a_300.jpeg", d / "test/ok_front/a_copie.jpeg")  # doublon exact, fuite
    _small(a.crop((int(0.06 * s), int(0.06 * s), int(0.94 * s), int(0.94 * s)))).save(d / "train/ok_front/a_zoom.jpeg", quality=90)
    _small(a.transform(a.size, Image.Transform.AFFINE, (1, 0, 15, 0, 1, -10), fillcolor=(BG,) * 3)).save(d / "test/ok_front/a_decal.jpeg", quality=90)
    _small(a.rotate(30, fillcolor=(BG,) * 3)).save(d / "test/ok_front/a_rot30.jpeg", quality=90)
    _small(a.transpose(T.FLIP_LEFT_RIGHT)).save(d / "train/ok_front/a_miroir.jpeg", quality=90)
    _small(a.point(lambda v: min(255, int(v * 1.15)))).save(d / "train/ok_front/a_clair.jpeg", quality=90)
    _small(b.rotate(90)).save(d / "train/def_front/b_512.jpeg", quality=90)  # "512" dans le nom, pas dans le dossier
    _small(c).save(d / "test/def_front/c.jpeg", quality=95)  # pièce sans original 512
    return r


def test_discover_reads_layout(raw):
    recs = {r.path.rsplit("/", 1)[1]: r for r in discover(raw)}
    assert len(recs) == 11
    assert (recs["a_copie.jpeg"].split, recs["a_copie.jpeg"].label, recs["a_copie.jpeg"].collection) == ("test", "ok", "300")
    assert recs["b_512.jpeg"].collection == "300" and recs["b_512.jpeg"].label == "def"
    assert (recs["a.jpeg"].collection, recs["a.jpeg"].split) == ("512", "")


def test_phash_is_invariant_to_rotation_and_mirror():
    img = _piece(5, 128).convert("L")
    h = phash8(img)[0]
    for op in (T.ROTATE_90, T.ROTATE_180, T.FLIP_LEFT_RIGHT, T.TRANSPOSE):
        assert int(np.bitwise_count(h ^ phash8(img.transpose(op))).min()) == 0


def test_grouping_is_transitive():
    groups = assign_groups(5, [(0, 1), (1, 2), (3, 4)])
    assert groups[0] == groups[1] == groups[2]
    assert groups[3] == groups[4] != groups[0]


def test_star_edges_link_each_300_to_its_best_512_only():
    # 0, 1 : originaux 512 distincts ; 2 : image 300 qui ressemble aux deux (plus à 0) ; 3 : 300 sans original.
    df = pd.DataFrame({"collection": ["512", "512", "300", "300"], "readable": True, "md5_pixels": ["a", "b", "c", "d"]})
    verified = pd.DataFrame({"i": [0, 1, 2], "j": [2, 2, 3], "inliers": [80, 40, 50]})
    groups = assign_groups(4, star_edges(df, verified, min_inliers=20))
    assert groups[2] == groups[0]
    assert groups[1] != groups[0], "un 300 ne doit pas fusionner deux originaux 512"
    assert groups[3] != groups[2], "un 300 déjà rattaché à un original n'enchaîne pas d'autres 300"


def test_star_edges_margin_rejects_ambiguous_original():
    # L'image 300 (indice 2) ressemble presque autant aux deux originaux : avec une marge ×1,5, elle n'est rattachée à aucun.
    df = pd.DataFrame({"collection": ["512", "512", "300"], "readable": True, "md5_pixels": ["a", "b", "c"]})
    verified = pd.DataFrame({"i": [0, 1], "j": [2, 2], "inliers": [80, 60]})
    assert len(set(assign_groups(3, star_edges(df, verified, min_inliers=20, ratio=1.0)))) == 2
    assert len(set(assign_groups(3, star_edges(df, verified, min_inliers=20, ratio=1.5)))) == 3


def test_run_groups_augmentations_and_reports_leak(raw, tmp_path):
    out = tmp_path / "out"
    df = run(raw, out, cache=None, k=10, min_inliers=15, embeddings=False, n_null=20)
    g = dict(zip(df.path.str.rsplit("/", n=1).str[1], df.group_id))
    family_a = ["a.jpeg", "a_300.jpeg", "a_copie.jpeg", "a_zoom.jpeg", "a_decal.jpeg", "a_rot30.jpeg", "a_miroir.jpeg", "a_clair.jpeg"]
    assert {f: g[f] for f in family_a} == {f: g["a.jpeg"] for f in family_a}, "chaque augmentation doit rejoindre son original"
    assert g["b_512.jpeg"] == g["b.jpeg"] != g["a.jpeg"]
    assert g["c.jpeg"] not in (g["a.jpeg"], g["b.jpeg"])

    leak = json.loads((out / "leakage.json").read_text(encoding="utf-8"))
    assert leak["exact_md5_train_test"] == 1
    assert leak["test_contaminated_by_label"] == {"ok": 3}  # a_copie, a_decal, a_rot30
    assert leak["mixed_label_groups"] == []
    assert len(leak["sensitivity"]) == 5
    assert "Sensibilité au seuil" in (out / "report.md").read_text(encoding="utf-8")
    for f in ("report.md", "review.html", "inventory.csv", "pairs_verified.csv", "pairs_control.csv"):
        assert (out / f).exists()
    assert bool(df.channels_identical.all())
