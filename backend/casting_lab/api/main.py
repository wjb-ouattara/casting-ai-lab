"""API de CASTING AI LAB : le pont entre les modèles Python et la plateforme React.

Lancer :  uvicorn casting_lab.api.main:app --reload --port 8000
"""
from __future__ import annotations

import io
import logging
import math
import os
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from PIL import Image
from pydantic import BaseModel

from casting_lab.core.registry import LoadedMethod, load_methods

log = logging.getLogger(__name__)

DEFAULT_ARTIFACTS_DIR = Path(__file__).resolve().parents[3] / "artifacts"
METHODS: dict[str, LoadedMethod] = {}


def artifacts_dir() -> Path:
    # Lu au démarrage de l'application (et non à l'import) : les tests peuvent pointer vers un dossier temporaire.
    return Path(os.environ.get("CASTING_ARTIFACTS", DEFAULT_ARTIFACTS_DIR))


@asynccontextmanager
async def lifespan(_: FastAPI):
    METHODS.update(load_methods(artifacts_dir()))
    yield
    METHODS.clear()


app = FastAPI(title="CASTING AI LAB API", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],  # serveur de dev Vite
    allow_methods=["*"],
    allow_headers=["*"],
)


class MethodOut(BaseModel):
    name: str
    display_name: str
    uses_real_defects: bool
    n_real_defects: int
    has_anomaly_map: bool
    threshold: float | None


class ResultOut(BaseModel):
    method: str
    score: float | None  # None si la méthode a échoué
    threshold: float | None
    decision: str  # "defective", "ok", "no_threshold" ou "error"
    inference_ms: float
    error: str | None = None


class InspectOut(BaseModel):
    filename: str
    width: int
    height: int
    results: list[ResultOut]


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "methods_loaded": len(METHODS)}


@app.get("/api/methods", response_model=list[MethodOut])
def methods() -> list[MethodOut]:
    return [MethodOut(**m.detector.info.__dict__, threshold=m.threshold) for m in METHODS.values()]


@app.post("/api/inspect", response_model=InspectOut)
async def inspect(file: UploadFile = File(...)) -> InspectOut:
    try:
        image = Image.open(io.BytesIO(await file.read()))
        image.load()
    # OSError couvre le format inconnu (UnidentifiedImageError) et le fichier tronqué ;
    # DecompressionBombError, une image aux dimensions démesurées.
    except (OSError, Image.DecompressionBombError):
        raise HTTPException(status_code=400, detail="Fichier image illisible ou incomplet.")

    results = []
    for name, m in METHODS.items():
        t0 = time.perf_counter()
        try:  # une méthode qui échoue ne doit pas empêcher les autres de répondre
            score = float(m.detector.score([image])[0])
            error = None if math.isfinite(score) else "score non fini (NaN ou infini)"
        except Exception:
            log.exception("score() a échoué pour %s", name)
            error = "score() a levé une exception (détail dans le journal de l'API)"
        ms = (time.perf_counter() - t0) * 1000
        if error is not None:
            results.append(
                ResultOut(method=name, score=None, threshold=m.threshold, decision="error", inference_ms=ms, error=error)
            )
            continue
        if m.threshold is None:
            decision = "no_threshold"
        else:
            decision = "defective" if score >= m.threshold else "ok"
        results.append(ResultOut(method=name, score=score, threshold=m.threshold, decision=decision, inference_ms=ms))
    return InspectOut(filename=file.filename or "image", width=image.width, height=image.height, results=results)
