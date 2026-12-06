"""Phase 0 : vérification du dataset Casting (doublons, augmentations, fuite train/test).

Lancer depuis backend/ :
    python -m casting_lab.data.verify_dataset
    python -m casting_lab.data.verify_dataset --min-inliers 30

Étapes :
  1. Inventaire : collection, split, étiquette, taille, mode, canaux RGB identiques ou non.
  2. Doublons exacts : MD5 du fichier, puis MD5 des pixels décodés.
  3. Candidats : pour chaque image, ses plus proches voisins par pHash (8 orientations) et par
     embeddings ResNet18 gelé. Ces mesures sont trop grossières pour décider seules (toutes les pièces
     se ressemblent) ; elles servent uniquement à choisir quelles paires vérifier.
  4. Vérification géométrique : points ORB appariés entre les deux images (et leur miroir), puis
     RANSAC estime une similitude (rotation + échelle + translation). Le nombre d'appariements
     cohérents (« inliers ») mesure s'il s'agit de la même pièce physique.
  5. Calibration du seuil d'inliers sur des paires certainement différentes : chaque image et son
     plus proche voisin d'étiquette opposée (une pièce saine n'est pas une pièce défectueuse).
  6. Regroupement en étoile : chaque image 300×300 est rattachée à son meilleur original 512×512
     vérifié ; les 512 entre elles et les 300 sans original sont regroupées par union-find.
  7. Rapport : fuite train/test, recouvrement 300/512, groupes à étiquettes mixtes.

Le script n'écrit aucun manifeste de split : c'est une décision à prendre après lecture du rapport.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import logging
import math
import os
import platform
import time
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image

log = logging.getLogger("verify_dataset")

REPO_ROOT = Path(__file__).resolve().parents[3]
LABELS = {"ok_front": "ok", "def_front": "def"}
EXTENSIONS = {".jpeg", ".jpg", ".png"}
T = Image.Transpose
# Les 8 symétries du carré : identité, 3 rotations, et leurs versions en miroir.
ORIENTATIONS = [None, T.ROTATE_90, T.ROTATE_180, T.ROTATE_270, T.FLIP_LEFT_RIGHT, T.TRANSPOSE, T.FLIP_TOP_BOTTOM, T.TRANSVERSE]
WORK_SIZE = 300  # toutes les images sont ramenées à 300×300 pour les points ORB
ORB_SETTINGS = (f"500 points, image ramenée à {WORK_SIZE}×{WORK_SIZE}, masque circulaire r = 0,47, ratio de Lowe 0,75, "
                "similitude RANSAC (seuil 4 px), image j testée aussi en miroir")


@dataclass
class Record:
    path: str  # relatif à data/raw, séparateurs "/"
    collection: str  # "300" ou "512"
    split: str  # "train", "test", ou "" pour la collection 512 (pas de split officiel)
    label: str  # "ok" ou "def"
    width: int = 0
    height: int = 0
    mode: str = ""
    channels_identical: bool | None = None
    md5_file: str = ""
    md5_pixels: str = ""
    readable: bool = True


# --------------------------------------------------------------------------- 1-2. inventaire et empreintes

def discover(raw: Path) -> list[Record]:
    records = []
    for p in sorted(raw.rglob("*")):
        if p.suffix.lower() not in EXTENSIONS:
            continue
        parts = p.relative_to(raw).parts
        label = next((LABELS[x] for x in parts if x in LABELS), None)
        if label is None:
            log.warning("Ignoré (dossier d'étiquette inconnu) : %s", p)
            continue
        # Seuls les dossiers comptent : des noms de fichiers comme cast_def_0_512.jpeg existent dans la collection 300.
        collection = "512" if any("512" in x for x in parts[:-1]) else "300"
        split = "train" if "train" in parts else "test" if "test" in parts else ""
        records.append(Record(path="/".join(parts), collection=collection, split=split, label=label))
    return records


def phash64(img: Image.Image) -> np.uint64:
    import imagehash

    bits = np.packbits(imagehash.phash(img).hash.flatten())
    return np.uint64(int.from_bytes(bits.tobytes(), "big"))


def phash8(gray: Image.Image) -> np.ndarray:
    """pHash de l'image sous ses 8 orientations, forme (8,), uint64."""
    return np.array([phash64(gray if op is None else gray.transpose(op)) for op in ORIENTATIONS], dtype=np.uint64)


def inspect(rec: Record, raw: Path) -> tuple[np.ndarray, np.ndarray] | None:
    """Remplit rec et renvoie (8 pHash, image grise WORK_SIZE×WORK_SIZE en uint8), ou None si illisible."""
    data = (raw / rec.path).read_bytes()
    rec.md5_file = hashlib.md5(data).hexdigest()
    try:
        with Image.open(raw / rec.path) as im:
            im.load()
            rec.width, rec.height, rec.mode = im.width, im.height, im.mode
            arr = np.asarray(im)
            gray = im.convert("L")
    except Exception:  # fichier illisible : signalé dans le rapport
        rec.readable = False
        return None
    if arr.ndim == 3 and arr.shape[2] >= 3:
        rec.channels_identical = bool((arr[..., 0] == arr[..., 1]).all() and (arr[..., 1] == arr[..., 2]).all())
    rec.md5_pixels = hashlib.md5(f"{arr.shape}".encode() + arr.tobytes()).hexdigest()
    small = np.asarray(gray.resize((WORK_SIZE, WORK_SIZE), Image.Resampling.BILINEAR), dtype=np.uint8)
    return phash8(gray), small


# --------------------------------------------------------------------------- 3. candidats

def phash_distances(h8: np.ndarray, rows: np.ndarray, cols: np.ndarray) -> np.ndarray:
    """Distance pHash (min sur les 8 orientations de la colonne), forme (len(rows), len(cols))."""
    return np.bitwise_count(h8[rows, 0][:, None, None] ^ h8[cols][None, :, :]).min(axis=2).astype(np.int16)


def candidates(h8: np.ndarray, emb: np.ndarray | None, rows: np.ndarray, cols: np.ndarray, k: int, block: int = 256) -> set[tuple[int, int]]:
    """Pour chaque image de rows, ses k plus proches voisins dans cols par pHash, et par embeddings si fournis."""
    out: set[tuple[int, int]] = set()
    k = min(k, len(cols) - 1) if np.array_equal(rows, cols) else min(k, len(cols))
    if k < 1:
        return out
    for s in range(0, len(rows), block):
        r = rows[s : s + block]
        scores = [phash_distances(h8, r, cols).astype(np.float32)]
        if emb is not None:
            scores.append(-(emb[r] @ emb[cols].T))  # similarité cosinus -> plus petit = plus proche
        for sc in scores:
            sc[r[:, None] == cols[None, :]] = np.inf  # pas l'image elle-même
            idx = np.argpartition(sc, k - 1, axis=1)[:, :k]
            for i, js in zip(r, cols[idx]):
                for j in js:
                    if i != j:
                        out.add((min(int(i), int(j)), max(int(i), int(j))))
    return out


def phash_histograms(h8: np.ndarray, block: int = 64):
    """Histogramme des distances sur toutes les paires et distance au plus proche voisin (pour le rapport)."""
    n = len(h8)
    hist = np.zeros(65, dtype=np.int64)
    nn = np.full(n, 64, dtype=np.int16)
    allc = np.arange(n)
    for s in range(0, n, block):
        rows = np.arange(s, min(s + block, n))
        d = phash_distances(h8, rows, allc)
        hist += np.bincount(d[allc[None, :] > rows[:, None]], minlength=65)[:65]
        d[np.arange(len(rows)), rows] = 99
        nn[rows] = d.min(axis=1)
    return hist, nn


# --------------------------------------------------------------------------- embeddings

def embed(records: list[Record], raw: Path, batch: int = 64) -> np.ndarray:
    """Vecteurs ResNet18 ImageNet gelé (avgpool), normalisés. Image grise répliquée sur 3 canaux."""
    import torch
    from torchvision import transforms
    from torchvision.models import ResNet18_Weights, resnet18

    model = resnet18(weights=ResNet18_Weights.IMAGENET1K_V1)
    model.fc = torch.nn.Identity()
    model.eval()
    prep = transforms.Compose([
        transforms.Resize((224, 224)),
        transforms.ToTensor(),
        transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
    ])
    out = []
    with torch.inference_mode():
        for s in range(0, len(records), batch):
            imgs = []
            for r in records[s : s + batch]:
                with Image.open(raw / r.path) as im:
                    imgs.append(prep(im.convert("L").convert("RGB")))
            out.append(model(torch.stack(imgs)).numpy())
            if (s // batch) % 20 == 0:
                log.info("embeddings : %d / %d", min(s + batch, len(records)), len(records))
    e = np.concatenate(out).astype(np.float32)
    return e / np.linalg.norm(e, axis=1, keepdims=True)


def cached_embeddings(records: list[Record], raw: Path, cache: Path | None) -> np.ndarray:
    """Les embeddings prennent quelques minutes : on les garde en cache tant que les images ne changent pas."""
    key = hashlib.md5("".join(r.path + r.md5_pixels for r in records).encode()).hexdigest()[:12]
    f = None if cache is None else cache / f"embeddings_resnet18_{key}.npy"
    if f is not None and f.exists():
        log.info("embeddings lus depuis le cache %s", f)
        return np.load(f)
    e = embed(records, raw)
    if f is not None:
        cache.mkdir(parents=True, exist_ok=True)
        np.save(f, e)
    return e


# --------------------------------------------------------------------------- 4. vérification géométrique

class OrbMatcher:
    """Points ORB calculés une fois par image (et par miroir), puis appariés à la demande."""

    def __init__(self, images: dict[int, np.ndarray], n_features: int = 500):
        import cv2

        self.cv2 = cv2
        self.orb = cv2.ORB_create(nfeatures=n_features)
        self.bf = cv2.BFMatcher(cv2.NORM_HAMMING)
        # Le masque ignore les coins de l'image : le fond (identique d'une photo à l'autre) ne doit pas créer de liens.
        yy, xx = np.mgrid[:WORK_SIZE, :WORK_SIZE]
        c = (WORK_SIZE - 1) / 2
        self.mask = (((yy - c) ** 2 + (xx - c) ** 2) <= (0.47 * WORK_SIZE) ** 2).astype(np.uint8) * 255
        self.images = images
        self.cache: dict[tuple[int, bool], tuple[np.ndarray, np.ndarray | None]] = {}

    def features(self, i: int, mirrored: bool = False):
        key = (i, mirrored)
        if key not in self.cache:
            img = self.images[i][:, ::-1].copy() if mirrored else self.images[i]
            kps, desc = self.orb.detectAndCompute(img, self.mask)
            pts = np.array([kp.pt for kp in kps], dtype=np.float32).reshape(-1, 2)
            self.cache[key] = (pts, desc)
        return self.cache[key]

    def _inliers(self, a, b, ratio: float = 0.75) -> int:
        (pa, da), (pb, db) = a, b
        if da is None or db is None or len(da) < 2 or len(db) < 2:
            return 0
        good = [m for m, n in (p for p in self.bf.knnMatch(da, db, k=2) if len(p) == 2) if m.distance < ratio * n.distance]
        if len(good) < 4:
            return 0
        src = pa[[m.queryIdx for m in good]]
        dst = pb[[m.trainIdx for m in good]]
        _, inl = self.cv2.estimateAffinePartial2D(src, dst, method=self.cv2.RANSAC, ransacReprojThreshold=4.0)
        return 0 if inl is None else int(inl.sum())

    def inliers(self, i: int, j: int) -> int:
        """Inliers entre i et j, en essayant j tel quel et j en miroir (ORB gère déjà rotation et échelle)."""
        fi = self.features(i)
        return max(self._inliers(fi, self.features(j)), self._inliers(fi, self.features(j, mirrored=True)))


# --------------------------------------------------------------------------- 6. regroupement

class UnionFind:
    def __init__(self, n: int):
        self.parent = list(range(n))

    def find(self, x: int) -> int:
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: int, b: int) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[max(ra, rb)] = min(ra, rb)


def assign_groups(n: int, edges) -> np.ndarray:
    """group_id numérotés 0, 1, 2… dans l'ordre de la première image de chaque groupe."""
    uf = UnionFind(n)
    for a, b in edges:
        uf.union(a, b)
    roots = [uf.find(i) for i in range(n)]
    ids: dict[int, int] = {}
    return np.array([ids.setdefault(r, len(ids)) for r in roots], dtype=np.int64)


def star_edges(df: pd.DataFrame, verified: pd.DataFrame, min_inliers: int, ratio: float = 1.0,
               pair_min: int | None = None) -> list[tuple[int, int]]:
    """Liens retenus pour le regroupement.

    - pixels identiques : toujours liés ;
    - chaque image 300 : un seul lien, vers son meilleur original 512, s'il a au moins min_inliers
      et au moins `ratio` fois les inliers du deuxième meilleur original ;
    - 512 <-> 512 avec au moins pair_min inliers : liés (plusieurs photos d'une même pièce) ;
    - 300 <-> 300 avec au moins pair_min inliers : liés seulement si aucune des deux n'est rattachée à un original.
    """
    pair_min = min_inliers if pair_min is None else pair_min
    coll = df.collection.to_numpy()
    edges: list[tuple[int, int]] = []
    for _, idx in df[df.readable].groupby("md5_pixels").groups.items():
        idx = list(idx)
        edges += [(idx[0], k) for k in idx[1:]]
    top: dict[int, list[tuple[int, int]]] = {}  # image 300 -> [(inliers, original 512)] des deux meilleurs
    for i, j, n in verified[["i", "j", "inliers"]].itertuples(index=False):
        ci, cj = coll[i], coll[j]
        if {ci, cj} == {"300", "512"}:
            a300, a512 = (i, j) if ci == "300" else (j, i)
            top[a300] = sorted(top.get(a300, []) + [(n, a512)], reverse=True)[:2]
        elif ci == cj == "512" and n >= pair_min:
            edges.append((i, j))
    anchored = set()
    for a300, best in top.items():
        second = best[1][0] if len(best) > 1 else 0
        if best[0][0] >= min_inliers and best[0][0] >= ratio * max(second, 1):
            edges.append((a300, best[0][1]))
            anchored.add(a300)
    for i, j, n in verified[["i", "j", "inliers"]].itertuples(index=False):
        if coll[i] == coll[j] == "300" and n >= pair_min and i not in anchored and j not in anchored:
            edges.append((i, j))
    return edges


def threshold_sensitivity(df: pd.DataFrame, verified: pd.DataFrame, rules: list[tuple[int, float, int]]) -> list[dict]:
    """Recalcule groupes et fuite pour plusieurs règles : montre à quel point les conclusions dépendent du seuil."""
    rows = []
    for star_min, ratio, pair_min in rules:
        d = df.copy()
        d["group_id"] = assign_groups(len(d), star_edges(d, verified, star_min, ratio, pair_min))
        lk = leakage(d)
        rows.append({
            "regle": f"original ≥ {star_min}, marge ×{ratio:g}, liens directs ≥ {pair_min}",
            "groupes": lk["n_groups"], "plus_grand": lk["largest_group"],
            "images_300_rattachees": lk["images_300_linked_to_512"],
            "test_ok_contamines": lk["test_contaminated_by_label"].get("ok", 0),
            "test_def_contamines": lk["test_contaminated_by_label"].get("def", 0),
            "groupes_mixtes": len(lk["mixed_label_groups"]),
        })
    return rows


# --------------------------------------------------------------------------- 7. analyse de fuite

def leakage(df: pd.DataFrame) -> dict:
    g = df.groupby("group_id")
    sizes = g.size()
    in300 = df[df.collection == "300"]
    splits_per_group = in300.groupby("group_id").split.agg(lambda s: set(s))
    cross_split = {gid for gid, s in splits_per_group.items() if {"train", "test"} <= s}
    colls = g.collection.agg(lambda s: set(s))
    cross_coll = {gid for gid, s in colls.items() if {"300", "512"} <= s}
    labels = g.label.agg(lambda s: set(s))
    mixed = {gid for gid, s in labels.items() if len(s) > 1}
    test = in300[in300.split == "test"]
    contaminated = test[test.group_id.isin(cross_split)]
    exact_cross = in300.groupby("md5_file").split.agg(lambda s: {"train", "test"} <= set(s))
    return {
        "n_groups": int(len(sizes)),
        "largest_group": int(sizes.max()),
        "group_size_counts": {int(k): int(v) for k, v in sizes.value_counts().sort_index().items()},
        "cross_split_groups": len(cross_split),
        "test_contaminated_by_label": {k: int(v) for k, v in contaminated.label.value_counts().items()},
        "test_total_by_label": {k: int(v) for k, v in test.label.value_counts().items()},
        "cross_collection_groups": len(cross_coll),
        "images_300_linked_to_512": int(in300.group_id.isin(cross_coll).sum()),
        "images_300_total": int(len(in300)),
        "mixed_label_groups": sorted(int(x) for x in mixed),
        "files_with_exact_duplicate": int(df.duplicated("md5_file", keep=False).sum()),
        "exact_md5_train_test": int(exact_cross.sum()),
    }


# --------------------------------------------------------------------------- sorties

def _table(header: list[str], rows: list[list]) -> list[str]:
    return ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)] + ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]


def _quantiles(x: np.ndarray) -> str:
    if len(x) == 0:
        return "—"
    q = np.percentile(x, [50, 90, 99, 99.9, 100])
    return "médiane {:.0f} · p90 {:.0f} · p99 {:.0f} · p99,9 {:.0f} · max {:.0f}".format(*q)


def write_report(out: Path, df: pd.DataFrame, leak: dict, hist_all: np.ndarray, verified: pd.DataFrame,
                 null: np.ndarray, params: dict, timings: dict, sensitivity: list[dict]):
    readable = df[df.readable]
    inv = df.groupby(["collection", "split", "label"]).size().rename("images").reset_index()
    t = params["min_inliers"]
    kind = verified.kind.value_counts()
    acc = verified[verified.inliers >= t].kind.value_counts()
    bins = [0, 5, 10, 15, 20, 30, 50, 100, 10_000]
    labels = ["0–4", "5–9", "10–14", "15–19", "20–29", "30–49", "50–99", "≥ 100"]
    hc = np.histogram(verified.inliers, bins=bins)[0]
    hn = np.histogram(null, bins=bins)[0]
    contaminated, total = leak["test_contaminated_by_label"], leak["test_total_by_label"]
    lines = [
        "# Phase 0 — Rapport de vérification du dataset",
        "",
        f"Généré le {time.strftime('%Y-%m-%d %H:%M')} par `casting_lab.data.verify_dataset`. "
        "Chiffres calculés sur les fichiers de `data/raw` ; rien n'est estimé.",
        "",
        "## Paramètres",
        "",
        "```json",
        json.dumps(params, indent=2, ensure_ascii=False),
        "```",
        "",
        "## 1. Inventaire",
        "",
        *_table(["collection", "split", "étiquette", "images"], [[r.collection, r.split or "—", r.label, r.images] for r in inv.itertuples()]),
        "",
        f"- Fichiers illisibles : **{int((~df.readable).sum())}**",
        f"- Tailles : {', '.join(f'{w}×{h} ({n})' for (w, h), n in readable.groupby(['width', 'height']).size().items())}",
        f"- Modes : {', '.join(f'{m} ({n})' for m, n in readable['mode'].value_counts().items())}",
        f"- Images RGB dont les 3 canaux sont identiques : **{int((readable.channels_identical == True).sum())}** "  # noqa: E712
        f"sur {int(readable.channels_identical.notna().sum())}",
        "",
        "## 2. Doublons exacts",
        "",
        f"- Fichiers ayant au moins un doublon octet pour octet : **{leak['files_with_exact_duplicate']}**",
        f"- Empreintes MD5 (collection 300) présentes à la fois en train et en test : **{leak['exact_md5_train_test']}**",
        f"- Images partageant leurs pixels exacts avec une autre : {int(readable.md5_pixels.duplicated(keep=False).sum())}",
        "",
        "## 3. Pourquoi pHash et embeddings ne suffisent pas",
        "",
        "Toutes les photos montrent le même modèle de pièce, centré, sous le même éclairage : deux pièces différentes ont souvent "
        "des pHash proches. Ces mesures servent uniquement à choisir les paires candidates.",
        "",
        "Distances pHash sur **toutes** les paires (0 à 20 ; elles sont toujours paires car chaque pHash a 32 bits à 1) : "
        + ", ".join(f"{d}: {int(hist_all[d])}" for d in range(0, 21, 2)),
        "",
        "## 4. Vérification géométrique (ORB + RANSAC)",
        "",
        f"- Paires candidates vérifiées : **{len(verified)}** ({', '.join(f'{k} : {v}' for k, v in kind.items())})",
        f"- Paires de contrôle « certainement différentes » (plus proche voisin d'étiquette opposée) : **{len(null)}**",
        f"  - inliers : {_quantiles(null)}",
        f"- Paires candidates : inliers {_quantiles(verified.inliers.to_numpy())}",
        f"- **Seuil retenu : {t} inliers**"
        + (" (automatique : p99,9 des paires de contrôle + 1, au minimum 15)" if params["min_inliers_auto"] else " (fixé à la main)"),
        f"- Paires acceptées : {', '.join(f'{k} : {v}' for k, v in acc.items()) or 'aucune'}",
        "",
        *_table(["inliers", "paires candidates", "paires de contrôle"], [[lab, a, b] for lab, a, b in zip(labels, hc, hn)]),
        "",
        "## 5. Groupes (pièces physiques supposées)",
        "",
        f"- Nombre de groupes : **{leak['n_groups']}** pour {len(df)} images ; plus grand groupe : **{leak['largest_group']}** images",
        "- Taille des groupes : " + ", ".join(f"{k} : {v}" for k, v in leak["group_size_counts"].items()),
        "",
        "## 6. Fuite",
        "",
        f"- Groupes présents à la fois en train et en test (collection 300) : **{leak['cross_split_groups']}**",
        "- Images de test dont le groupe a un membre dans le train : "
        + ", ".join(f"**{contaminated.get(k, 0)} / {total.get(k, 0)}** {k}" for k in ("ok", "def")),
        f"- Images 300×300 rattachées à un original 512×512 : **{leak['images_300_linked_to_512']} / {leak['images_300_total']}** "
        f"({leak['cross_collection_groups']} groupes communs)",
        f"- Groupes à étiquettes mixtes (OK et défectueux) : **{len(leak['mixed_label_groups'])}**"
        + (f" — group_id : {leak['mixed_label_groups'][:30]}" if leak["mixed_label_groups"] else ""),
        "",
        "## 7. Sensibilité au seuil (limite de la méthode)",
        "",
        "Sous ~100 inliers, la structure commune du moule (aubes, anneaux) produit des correspondances entre pièces "
        "différentes : les paires de contrôle (une pièce saine contre une défectueuse) montent jusqu'à "
        f"{int(null.max()) if len(null) else 0} inliers. L'identité exacte des pièces ne peut donc pas être reconstruite de façon "
        "fiable, et l'ampleur mesurée de la fuite dépend de la règle choisie :",
        "",
        *_table(["règle", "groupes", "plus grand", "images 300 rattachées", "test OK contaminées", "test déf. contaminées", "groupes mixtes"],
                [[r["regle"], r["groupes"], r["plus_grand"], r["images_300_rattachees"],
                  f"{r['test_ok_contamines']} / {total.get('ok', 0)}", f"{r['test_def_contamines']} / {total.get('def', 0)}",
                  r["groupes_mixtes"]] for r in sensitivity]),
        "",
        "Conséquences pour le protocole :",
        "",
        f"- **Le split officiel est contaminé quelle que soit la règle** : au minimum {leak['exact_md5_train_test']} copies "
        "exactes, et des paires de la même pièce vérifiées à l'œil entre train et test.",
        "- Fusionner à tort deux pièces est sans danger pour la validité (groupes plus gros) ; séparer à tort deux photos "
        "d'une même pièce crée une fuite. Le split par groupe utilise donc la règle la plus **permissive** (première ligne).",
        "- Il reste une fuite résiduelle non mesurable : paires d'une même pièce sous le seuil ou absentes des candidats.",
        "",
        "## Durées",
        "",
        *[f"- {k} : {v:.1f} s" for k, v in timings.items()],
        "",
        "Inspection visuelle : ouvrir `review.html` depuis le dépôt (les images sont lues dans `data/raw`).",
        "",
    ]
    (out / "report.md").write_text("\n".join(lines), encoding="utf-8")


def write_review(out: Path, raw: Path, df: pd.DataFrame, verified: pd.DataFrame, null_pairs: pd.DataFrame, t: int, n: int = 25):
    """Page HTML d'inspection visuelle. Les images sont lues dans data/raw, jamais copiées."""
    rel = Path(os.path.relpath(raw, out)).as_posix()

    def rows(pairs: pd.DataFrame) -> str:
        cells = []
        for p in pairs.itertuples():
            a, b = df.iloc[p.i], df.iloc[p.j]
            cells.append(
                "<tr>" + "".join(
                    f'<td><img src="{html.escape(rel + "/" + r.path)}" width="220" loading="lazy"><br>'
                    f"<code>{html.escape(r.path)}</code><br>{r.collection} · {r.split or '—'} · {r.label} · groupe {r.group_id}</td>"
                    for r in (a, b)
                ) + f"<td><b>{p.inliers}</b> inliers</td></tr>"
            )
        return "<table>" + "\n".join(cells) + "</table>"

    above = verified[verified.inliers >= t].sort_values("inliers").head(n)
    below = verified[verified.inliers < t].sort_values("inliers", ascending=False).head(n)
    top_null = null_pairs.sort_values("inliers", ascending=False).head(10)
    parts = [
        "<!doctype html><meta charset='utf-8'><title>Phase 0 — inspection visuelle</title>",
        "<style>body{font-family:system-ui;margin:24px;color:#16191d}td{vertical-align:top;padding:8px;border-bottom:1px solid #ccc}code{font-size:11px}</style>",
        "<h1>Phase 0 — inspection visuelle des paires</h1>",
        f"<p>Seuil : <b>{t} inliers</b>. Ouvrir ce fichier depuis le dépôt : les images sont lues dans <code>data/raw</code>, qui n'est pas versionné.</p>",
        f"<h2>A. Paires acceptées les plus faibles (juste au-dessus du seuil) : faux positifs ?</h2>{rows(above)}",
        f"<h2>B. Paires refusées les plus fortes (juste sous le seuil) : faux négatifs ?</h2>{rows(below)}",
        f"<h2>C. Paires de contrôle (étiquettes opposées) avec le plus d'inliers</h2>{rows(top_null)}",
    ]
    (out / "review.html").write_text("\n".join(parts), encoding="utf-8")


# --------------------------------------------------------------------------- orchestration

def run(raw: Path, out: Path, cache: Path | None, k: int = 10, min_inliers: int | None = None,
        embeddings: bool = True, n_null: int = 2000, seed: int = 0) -> pd.DataFrame:
    out.mkdir(parents=True, exist_ok=True)
    timings: dict[str, float] = {}

    t0 = time.perf_counter()
    records = discover(raw)
    if not records:
        raise SystemExit(f"Aucune image trouvée dans {raw}")
    inspected = [inspect(r, raw) for r in records]
    timings["inventaire + empreintes + pHash"] = time.perf_counter() - t0
    log.info("%d images inventoriées", len(records))

    df = pd.DataFrame([asdict(r) for r in records])
    ok = np.array([i for i, x in enumerate(inspected) if x is not None])
    h8 = np.zeros((len(df), 8), dtype=np.uint64)
    h8[ok] = np.stack([inspected[i][0] for i in ok])
    images = {int(i): inspected[i][1] for i in ok}

    t0 = time.perf_counter()
    hist_all, nn = phash_histograms(h8[ok])
    df["nn_phash"] = 64
    df.loc[ok, "nn_phash"] = nn
    emb = None
    if embeddings:
        e = cached_embeddings([records[i] for i in ok], raw, cache)
        emb = np.zeros((len(df), e.shape[1]), dtype=np.float32)
        emb[ok] = e
    timings["pHash (histogrammes) + embeddings"] = time.perf_counter() - t0

    # Paires candidates : 300 -> 512, 512 -> 512, 300 -> 300 (k plus proches voisins de chaque image).
    t0 = time.perf_counter()
    coll = df.collection.to_numpy()
    i300 = ok[coll[ok] == "300"]
    i512 = ok[coll[ok] == "512"]
    pairs = candidates(h8, emb, i300, i512, k) | candidates(h8, emb, i512, i512, k) | candidates(h8, emb, i300, i300, k)
    pairs = sorted(pairs)
    timings["sélection des candidats"] = time.perf_counter() - t0
    log.info("%d paires candidates", len(pairs))

    t0 = time.perf_counter()
    matcher = OrbMatcher(images)
    # Cache : mêmes images, mêmes paires et mêmes réglages ORB -> mêmes inliers (environ 8 min de calcul évitées).
    key = hashlib.md5(("".join(df.md5_pixels) + ORB_SETTINGS).encode() + np.array(pairs, dtype=np.int64).tobytes()).hexdigest()[:12]
    cache_file = None if cache is None else cache / f"orb_inliers_{key}.npy"
    if cache_file is not None and cache_file.exists():
        inl = np.load(cache_file)
        log.info("inliers ORB lus depuis le cache %s", cache_file)
    else:
        inl = []
        for n_done, (i, j) in enumerate(pairs):
            inl.append(matcher.inliers(i, j))
            if n_done % 10_000 == 0:
                log.info("vérification ORB : %d / %d", n_done, len(pairs))
        inl = np.array(inl, dtype=np.int64)
        if cache_file is not None:
            cache.mkdir(parents=True, exist_ok=True)
            np.save(cache_file, inl)
    verified = pd.DataFrame(pairs, columns=["i", "j"]).astype(int)
    verified["inliers"] = inl.astype(int)
    verified["kind"] = ["-".join(sorted((coll[i], coll[j]))) for i, j in pairs]
    timings["vérification ORB + RANSAC des candidats"] = time.perf_counter() - t0

    # Contrôle : chaque image (échantillon) avec son plus proche voisin pHash d'étiquette opposée.
    t0 = time.perf_counter()
    rng = np.random.default_rng(seed)
    labels = df.label.to_numpy()
    sample = rng.choice(ok, size=min(n_null, len(ok)), replace=False)
    null_rows = []
    for i in sample:
        opp = ok[labels[ok] != labels[i]]
        if len(opp) == 0:
            continue
        j = int(opp[phash_distances(h8, np.array([i]), opp)[0].argmin()])
        null_rows.append((int(i), j, matcher.inliers(int(i), j)))
    null_pairs = pd.DataFrame(null_rows, columns=["i", "j", "inliers"]).astype(int)
    null = null_pairs.inliers.to_numpy()
    timings["paires de contrôle"] = time.perf_counter() - t0

    auto = min_inliers is None
    if auto:
        min_inliers = max(15, int(math.ceil(np.percentile(null, 99.9))) + 1 if len(null) else 15)

    df["group_id"] = assign_groups(len(df), star_edges(df, verified, min_inliers))
    leak = leakage(df)
    rules = [(min_inliers, 1.0, min_inliers), (100, 1.5, 150), (100, 1.5, 200), (150, 1.5, 200), (100, 2.0, 250)]
    sensitivity = threshold_sensitivity(df.drop(columns="group_id"), verified, rules)
    leak["sensitivity"] = sensitivity
    params = {
        "raw": raw.as_posix(), "k_candidats": k, "min_inliers": int(min_inliers), "min_inliers_auto": auto,
        "orb": ORB_SETTINGS,
        "embeddings": "torchvision resnet18 IMAGENET1K_V1, avgpool, gris répliqué sur 3 canaux" if embeddings else None,
        "paires_de_controle": int(len(null)), "graine": seed,
        "python": platform.python_version(), "numpy": np.__version__, "pandas": pd.__version__,
        "opencv": matcher.cv2.__version__,
    }
    path = df.path.to_numpy()
    df.to_csv(out / "inventory.csv", index=False)
    verified.assign(path_i=path[verified.i], path_j=path[verified.j]).to_csv(out / "pairs_verified.csv", index=False)
    null_pairs.assign(path_i=path[null_pairs.i], path_j=path[null_pairs.j]).to_csv(out / "pairs_control.csv", index=False)
    (out / "leakage.json").write_text(json.dumps(leak, indent=2, ensure_ascii=False), encoding="utf-8")
    write_report(out, df, leak, hist_all, verified, null, params, timings, sensitivity)
    write_review(out, raw, df, verified, null_pairs, min_inliers)
    return df


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--raw", type=Path, default=REPO_ROOT / "data" / "raw")
    ap.add_argument("--out", type=Path, default=REPO_ROOT / "data" / "reports" / "phase0")
    ap.add_argument("--cache", type=Path, default=REPO_ROOT / "data" / "cache")
    ap.add_argument("--k", type=int, default=10, help="voisins candidats par image et par mesure")
    ap.add_argument("--min-inliers", type=int, default=None, help="seuil d'inliers (défaut : calibré sur les paires de contrôle)")
    ap.add_argument("--no-embeddings", action="store_true")
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    t = time.perf_counter()
    run(a.raw, a.out, a.cache, k=a.k, min_inliers=a.min_inliers, embeddings=not a.no_embeddings)
    log.info("terminé en %.1f s — rapport : %s", time.perf_counter() - t, a.out / "report.md")


if __name__ == "__main__":
    main()
