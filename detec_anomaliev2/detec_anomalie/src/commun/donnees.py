import os
from pathlib import Path

import pandas as pd
from PIL import Image


# dossiers du projet
RACINE = Path(__file__).resolve().parents[2]
DOSSIER_RAW = RACINE / "data" / "raw"
DOSSIER_SPLITS = RACINE / "data" / "splits"
NOMS_SPLITS = ("train_ok", "val_ok", "pool_def", "val_def", "test")


# lire le split par pièce, sans les images exclues
def lire_split(version="v1"):
    df = pd.read_csv(DOSSIER_SPLITS / version / "manifest.csv", dtype={"collection": str, "official_split": str})
    df = df[df["split"] != "excluded"]
    return df.reset_index(drop=True)


# garder un seul ensemble (train_ok, val_ok, pool_def, val_def ou test)
def sous_ensemble(df, nom):
    if nom not in NOMS_SPLITS:
        raise ValueError("split inconnu : " + nom)
    return df[df["split"] == nom].reset_index(drop=True)


# passer une image en gris, recopié sur 3 canaux
def gris(img):
    return img.convert("L").convert("RGB")


# ouvrir une image du split (chemin relatif à data/raw), en gris sur 3 canaux
def ouvrir_image(chemin):
    img = Image.open(os.path.join(DOSSIER_RAW, chemin))
    return gris(img)

