"""Accès aux splits figés et chargement d'image commun à toutes les méthodes."""
from __future__ import annotations

from pathlib import Path

import pandas as pd
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[3]
RAW_DIR = REPO_ROOT / "data" / "raw"
SPLITS_DIR = REPO_ROOT / "data" / "splits"
SPLIT_NAMES = ("train_ok", "val_ok", "pool_def", "val_def", "test")


def load_manifest(version: str = "v1", splits_dir: Path = SPLITS_DIR) -> pd.DataFrame:
    """Manifeste complet, sans les images exclues. Colonnes : path, label, collection, group_id, split…"""
    m = pd.read_csv(splits_dir / version / "manifest.csv", dtype={"collection": str, "official_split": str})
    return m[m.split != "excluded"].reset_index(drop=True)


def subset(manifest: pd.DataFrame, split: str) -> pd.DataFrame:
    if split not in SPLIT_NAMES:
        raise ValueError(f"split inconnu : {split}")
    return manifest[manifest.split == split].reset_index(drop=True)


def load_image(path: str | Path, raw_dir: Path = RAW_DIR) -> Image.Image:
    """Convention commune (cadrage) : PIL, niveaux de gris répliqués sur 3 canaux identiques, aucun autre traitement."""
    with Image.open(Path(raw_dir) / path) as im:
        return to_gray3(im)


def to_gray3(img: Image.Image) -> Image.Image:
    return img.convert("L").convert("RGB")
