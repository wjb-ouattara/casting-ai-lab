import numpy as np
import pandas as pd

from casting_lab.eval.leakage_effect import variant_by_group, variant_random_images


def test_random_variant_uses_same_images_and_sizes_as_group_variant():
    rng = np.random.default_rng(0)
    rows = []
    for split, label, n in (("train_ok", "ok", 60), ("val_ok", "ok", 12), ("test", "ok", 20), ("test", "def", 30), ("pool_def", "def", 50)):
        rows += [{"path": f"{split}/{label}/{k}", "label": label, "split": split, "group_id": int(rng.integers(0, 40))} for k in range(n)]
    man = pd.DataFrame(rows)
    c = variant_by_group(man)
    b = variant_random_images(man, c, np.random.default_rng(1))
    for k in ("train", "val_ok", "test"):
        assert len(b[k]) == len(c[k])
        assert b[k].label.value_counts().to_dict() == c[k].label.value_counts().to_dict()
    pool_c = set(pd.concat(c.values()).path)
    pool_b = set(pd.concat(b.values()).path)
    assert pool_b == pool_c
    assert len(set(b["train"].path) & set(b["test"].path)) == 0  # pas d'image en double, seulement des pièces
