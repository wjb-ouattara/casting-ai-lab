import numpy as np
import pandas as pd

from casting_lab.data.make_splits import assign_splits, summarize


def _inventory(seed: int = 0) -> pd.DataFrame:
    """Inventaire synthétique : 60 groupes OK et 80 groupes défectueux de tailles variées, plus 2 groupes mixtes."""
    rng = np.random.default_rng(seed)
    rows, g = [], 0
    for label, n_groups in (("ok", 60), ("def", 80)):
        for _ in range(n_groups):
            for k in range(int(rng.integers(1, 12))):
                rows.append({"path": f"{label}/{g}_{k}.jpeg", "label": label, "collection": "300", "group_id": g, "readable": True})
            g += 1
    for _ in range(2):  # groupes mixtes
        rows += [{"path": f"mix/{g}_a.jpeg", "label": "ok", "collection": "300", "group_id": g, "readable": True},
                 {"path": f"mix/{g}_b.jpeg", "label": "def", "collection": "512", "group_id": g, "readable": True}]
        g += 1
    return pd.DataFrame(rows)


def test_no_group_in_two_splits_and_mixed_excluded():
    m = assign_splits(_inventory(), seed=2026)
    used = m[m.split != "excluded"]
    assert (used.groupby("group_id").split.nunique() == 1).all()
    assert set(m[m.path.str.startswith("mix/")].split) == {"excluded"}
    assert (m.split != "").all()
    assert set(used[used.label == "ok"].split) == {"test", "val_ok", "train_ok"}
    assert set(used[used.label == "def"].split) == {"test", "val_def", "pool_def"}


def test_targets_are_not_exceeded():
    m = assign_splits(_inventory(), seed=2026)
    for label, val in (("ok", "val_ok"), ("def", "val_def")):
        d = m[(m.label == label) & (m.split != "excluded")]
        n = len(d)
        n_test = int((d.split == "test").sum())
        assert 0 < n_test <= 0.20 * n
        frac_val = 0.15 if label == "ok" else 0.10
        assert 0 < (d.split == val).sum() <= frac_val * (n - n_test)


def test_same_seed_same_splits_and_summary_counts():
    inv = _inventory()
    a, b = assign_splits(inv, seed=7), assign_splits(inv, seed=7)
    assert a.split.tolist() == b.split.tolist()
    assert assign_splits(inv, seed=8).split.tolist() != a.split.tolist()
    s = summarize(a, 7, "x")
    assert s["groups_in_several_splits"] == 0
    assert s["excluded_images"] == 4
    assert sum(v["images"] for v in s["splits"].values()) == len(inv) - 4
