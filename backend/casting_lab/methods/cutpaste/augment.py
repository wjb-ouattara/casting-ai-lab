"""Anomalies synthétiques CutPaste et CutPaste-Scar, limitées au disque centré de la pièce."""
from __future__ import annotations

import math
import random

from PIL import Image, ImageEnhance

T = Image.Transpose
DIHEDRAL = [None, T.ROTATE_90, T.ROTATE_180, T.ROTATE_270, T.FLIP_LEFT_RIGHT, T.TRANSPOSE, T.FLIP_TOP_BOTTOM, T.TRANSVERSE]


def random_dihedral(img: Image.Image, rng: random.Random) -> Image.Image:
    """Une des 8 symétries du carré : la rotation ne doit pas devenir un indice d'anomalie."""
    op = rng.choice(DIHEDRAL)
    return img if op is None else img.transpose(op)


def _inside_disc(x0: float, y0: float, w: float, h: float, size: int, radius_frac: float) -> bool:
    c, r = size / 2, radius_frac * size
    return all(math.hypot(x - c, y - c) <= r for x, y in ((x0, y0), (x0 + w, y0), (x0, y0 + h), (x0 + w, y0 + h)))


def _place(w: int, h: int, size: int, radius_frac: float, rng: random.Random, tries: int = 100) -> tuple[int, int]:
    """Coin haut-gauche d'un rectangle w×h entièrement contenu dans le disque de la pièce."""
    for _ in range(tries):
        x, y = rng.randint(0, size - w), rng.randint(0, size - h)
        if _inside_disc(x, y, w, h, size, radius_frac):
            return x, y
    c = size // 2  # repli : centré (le rectangle est petit devant le disque)
    return c - w // 2, c - h // 2


def _jitter(patch: Image.Image, amount: float, rng: random.Random) -> Image.Image:
    """Images grises : luminosité et contraste seulement, dans un ordre aléatoire."""
    ops = [ImageEnhance.Brightness, ImageEnhance.Contrast]
    rng.shuffle(ops)
    for op in ops:
        patch = op(patch).enhance(rng.uniform(1 - amount, 1 + amount))
    return patch


class CutPaste:
    """Découpe un rectangle (2–15 % de la surface) dans la pièce et le recolle ailleurs dans la pièce."""

    def __init__(self, area=(0.02, 0.15), aspect=((0.3, 1.0), (1.0, 3.3)), jitter=0.1, radius_frac=0.4):
        self.area, self.aspect, self.jitter, self.radius_frac = area, aspect, jitter, radius_frac

    def __call__(self, img: Image.Image, rng: random.Random) -> Image.Image:
        size = img.width
        # La surface est relative au disque de la pièce, pas à l'image entière (sinon le patch déborde).
        disc_area = math.pi * (self.radius_frac * size) ** 2
        a = rng.uniform(*self.area) * disc_area
        lo, hi = rng.choice(self.aspect)
        r = rng.uniform(lo, hi)
        w = max(2, min(int(round(math.sqrt(a * r))), size // 2))
        h = max(2, min(int(round(math.sqrt(a / r))), size // 2))
        sx, sy = _place(w, h, size, self.radius_frac, rng)
        dx, dy = _place(w, h, size, self.radius_frac, rng)
        patch = _jitter(img.crop((sx, sy, sx + w, sy + h)), self.jitter, rng)
        out = img.copy()
        out.paste(patch, (dx, dy))
        return out


class Scar:
    """Bande fine (2–16 × 10–25 px, ±45°) découpée dans la pièce et recollée ailleurs dans la pièce."""

    def __init__(self, width=(2, 16), height=(10, 25), rotation=(-45, 45), jitter=0.1, radius_frac=0.4):
        self.width, self.height, self.rotation, self.jitter, self.radius_frac = width, height, rotation, jitter, radius_frac

    def __call__(self, img: Image.Image, rng: random.Random) -> Image.Image:
        size = img.width
        w, h = rng.randint(*self.width), rng.randint(*self.height)
        sx, sy = _place(w, h, size, self.radius_frac, rng)
        patch = _jitter(img.crop((sx, sy, sx + w, sy + h)), self.jitter, rng).convert("RGBA")
        patch = patch.rotate(rng.uniform(*self.rotation), expand=True, resample=Image.Resampling.BILINEAR)
        dx, dy = _place(patch.width, patch.height, size, self.radius_frac, rng)
        out = img.copy()
        out.paste(patch.convert(img.mode), (dx, dy), mask=patch.getchannel("A"))
        return out


VARIANTS = {
    # nom -> liste des transformations ; la classe 0 est toujours « normale »
    "cutpaste": [CutPaste()],
    "scar": [Scar()],
    "3way": [CutPaste(), Scar()],
}
