"""PatchCore : contrat de la plateforme, sans les vrais poids (ResNet-18 aléatoire, petite banque)."""
import json

import numpy as np
import pytest
import torch
from PIL import Image

from casting_lab.methods.patchcore.detector import PatchCoreDetector
from casting_lab.methods.patchcore.fit import exact_patches, greedy_coreset
from casting_lab.methods.patchcore.model import DIM, GRID, PatchCore


@pytest.fixture(scope="module")
def weights(tmp_path_factory):
    from torchvision import models

    torch.manual_seed(0)
    f = tmp_path_factory.mktemp("w") / "resnet18.pth"
    torch.save(models.resnet18().state_dict(), f)
    return f


def _img(seed, size=(300, 300)):
    rng = np.random.default_rng(seed)
    return Image.fromarray(rng.integers(0, 255, size[::-1], dtype=np.uint8)).convert("RGB")


def _artifact(tmp_path, weights, bank):
    d = tmp_path / "patchcore-test"
    d.mkdir()
    (d / "resnet18.pth").write_bytes(weights.read_bytes())
    torch.save(bank, d / "bank.pt")
    (d / "config.json").write_text(json.dumps({"name": "patchcore-test", "display_name": "PatchCore test"}), encoding="utf-8")
    return d


def test_detector_scores_and_maps(tmp_path, weights):
    bare = PatchCore(weights, None)
    bank = bare.patches([_img(1)])[0][::7].clone()  # patchs d'une image « saine »
    det = PatchCoreDetector.load(_artifact(tmp_path, weights, bank))
    assert det.info.has_anomaly_map is True and det.info.uses_real_defects is False

    imgs = [_img(1), _img(2, (512, 400))]
    s = det.score(imgs)
    assert s.shape == (2,) and np.all(np.isfinite(s))
    d = det.model.patch_distances(imgs[1])
    assert d.shape == (GRID, GRID) and s[1] == pytest.approx(float(d.max()))
    maps = [det.model.anomaly_map(im) for im in imgs]
    assert maps[0].shape == (300, 300) and maps[1].shape == (400, 512)  # (H, W) de l'image d'origine


def test_image_whose_patches_are_in_the_bank_has_zero_distance_there(weights):
    m = PatchCore(weights, None)
    p = m.patches([_img(3)])[0]
    m.bank = p.clone()
    # Pas exactement 0 : torch.cdist calcule ||a||² + ||b||² − 2ab, avec une erreur d'arrondi d'environ 1e-2.
    assert float(m.patch_distances(_img(3)).max()) < 0.05
    assert float(m.patch_distances(_img(4)).max()) > 0.05 * 10  # une autre image en est loin


def test_malformed_bank_is_refused(tmp_path, weights):
    f = tmp_path / "bank.pt"
    torch.save(torch.zeros(10, DIM + 1), f)
    with pytest.raises(ValueError, match="banque inattendue"):
        PatchCore(weights, f)


def test_greedy_coreset_covers_separated_clusters():
    x = torch.cat([torch.randn(50, 4) * 0.1 + c for c in (0.0, 10.0, 20.0, 30.0)])
    chosen = greedy_coreset(x, 4, seed=1)
    assert sorted(int(i) // 50 for i in chosen) == [0, 1, 2, 3]
    assert len(set(chosen.tolist())) == 4


def test_exact_patches_recover_chosen_rows(weights, monkeypatch):
    import casting_lab.methods.patchcore.fit as fit

    imgs = {"a": _img(4), "b": _img(5)}
    monkeypatch.setattr(fit, "load_image", lambda p: imgs[p])
    m = PatchCore(weights, None)
    full = m.patches([imgs["a"], imgs["b"]]).reshape(-1, DIM)
    chosen = np.array([3, GRID * GRID + 10, 700])
    bank = exact_patches(m, ["a", "b"], chosen, batch=1)
    assert torch.allclose(bank, full[chosen], atol=1e-5)
