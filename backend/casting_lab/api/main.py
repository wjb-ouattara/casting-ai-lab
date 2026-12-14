"""API de CASTING AI LAB : le pont entre les modèles Python et la plateforme React.

Lancer :  uvicorn casting_lab.api.main:app --reload --port 8000
"""
from __future__ import annotations

import io
import json
import logging
import math
import os
import time
from contextlib import asynccontextmanager
from pathlib import Path

import numpy as np
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from PIL import Image
from pydantic import BaseModel

from casting_lab.api import simulation
from casting_lab.core.registry import LoadedMethod, load_methods

log = logging.getLogger(__name__)

DEFAULT_ARTIFACTS_DIR = Path(__file__).resolve().parents[3] / "artifacts"
METHODS: dict[str, LoadedMethod] = {}


DEFAULT_RESULTS_DIR = Path(__file__).resolve().parents[3] / "results"


def artifacts_dir() -> Path:
    # Lu au démarrage de l'application (et non à l'import) : les tests peuvent pointer vers un dossier temporaire.
    return Path(os.environ.get("CASTING_ARTIFACTS", DEFAULT_ARTIFACTS_DIR))


def results_dir() -> Path:
    return Path(os.environ.get("CASTING_RESULTS", DEFAULT_RESULTS_DIR))


@asynccontextmanager
async def lifespan(_: FastAPI):
    METHODS.update(load_methods(artifacts_dir()))
    simulation.load_test_set()
    yield
    METHODS.clear()
    simulation.unload()


app = FastAPI(title="CASTING AI LAB API", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],  # serveur de dev Vite
    allow_methods=["*"],
    allow_headers=["*"],
)


class HistogramOut(BaseModel):
    """Distribution des scores des pièces saines de validation (Val-OK), calculée sur les vrais scores sauvegardés."""

    n: int
    bin_edges: list[float]  # len(counts) + 1 bornes
    counts: list[int]


class MethodOut(BaseModel):
    name: str
    display_name: str
    uses_real_defects: bool
    n_real_defects: int
    has_anomaly_map: bool
    threshold: float | None
    val_ok: HistogramOut | None = None  # None si l'artefact ne fournit pas val_ok_scores.npy


class ResultOut(BaseModel):
    method: str
    score: float | None  # None si la méthode a échoué
    threshold: float | None
    decision: str  # "defective", "ok", "no_threshold" ou "error"
    inference_ms: float
    error: str | None = None
    val_ok_percentile: float | None = None  # % des scores Val-OK strictement inférieurs à ce score


HISTOGRAM_BINS = 30


def histogram(scores: np.ndarray | None) -> HistogramOut | None:
    if scores is None:
        return None
    counts, edges = np.histogram(scores, bins=HISTOGRAM_BINS)
    return HistogramOut(n=int(len(scores)), bin_edges=[float(e) for e in edges], counts=[int(c) for c in counts])


def percentile_in(scores: np.ndarray | None, score: float) -> float | None:
    return None if scores is None else float(100.0 * np.mean(scores < score))


class InspectOut(BaseModel):
    filename: str
    width: int
    height: int
    results: list[ResultOut]


class ResultSummaryOut(BaseModel):
    """Résumé d'une évaluation lue dans results/<méthode>/metrics.json (jamais recalculée par l'API)."""

    method: str
    auroc: float
    auroc_ci95: list[float] | None
    pr_auc: float
    prevalence: float
    test_images: int
    latency_median_ms: float | None
    main_fpr: float | None
    accuracy_at_main_fpr: float | None = None  # (VP + VN) / total sur le test, au seuil de la plateforme


@app.get("/api/results", response_model=list[ResultSummaryOut])
def results() -> list[ResultSummaryOut]:
    out = []
    for f in sorted(results_dir().glob("*/metrics.json")):
        try:
            m = json.loads(f.read_text(encoding="utf-8"))
            if "ranking" not in m:  # autres fichiers de résultats (ex. expérience sur la fuite) : ignorés ici
                continue
            c = m.get("counts", {})
            at = (m.get("at_threshold") or {}).get(f"{m.get('main_fpr', 0.05):g}")
            acc = None
            if at:
                total = at["tp"] + at["fp"] + at["tn"] + at["fn"]
                acc = (at["tp"] + at["tn"]) / total if total else None
            out.append(ResultSummaryOut(
                accuracy_at_main_fpr=acc,
                method=m.get("method", f.parent.name),
                auroc=m["ranking"]["auroc"],
                auroc_ci95=m.get("ci95_group_bootstrap", {}).get("auroc"),
                pr_auc=m["ranking"]["pr_auc"],
                prevalence=m["ranking"]["prevalence"],
                test_images=int(c.get("test_ok_images", 0)) + int(c.get("test_def_images", 0)),
                latency_median_ms=(m.get("latence_inference") or {}).get("median_ms"),
                main_fpr=m.get("main_fpr"),
            ))
        except Exception:  # un fichier abîmé ne doit pas casser la route
            log.exception("metrics.json illisible : %s", f)
    return out


def _read_json(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except Exception:
        log.exception("fichier illisible : %s", path)
        return None


def _method_dirs() -> dict[str, Path]:
    """Dossiers de results/ qui contiennent une évaluation de méthode (metrics.json avec « ranking »)."""
    root = results_dir()
    if not root.is_dir():
        return {}
    out = {}
    for d in sorted(p for p in root.iterdir() if p.is_dir()):
        m = _read_json(d / "metrics.json")
        if m and "ranking" in m:
            out[d.name] = d
    return out


@app.get("/api/results/{method}")
def result_detail(method: str) -> dict:
    """Détail d'une évaluation : metrics.json et curves.json tels qu'écrits par l'évaluateur (rien n'est recalculé)."""
    d = _method_dirs().get(method)  # nom cherché dans la liste : pas de chemin construit depuis la requête
    if d is None:
        raise HTTPException(404, f"Aucun résultat d'évaluation pour « {method} ».")
    return {"method": method, "metrics": _read_json(d / "metrics.json"), "curves": _read_json(d / "curves.json")}


@app.get("/api/comparison")
def comparison() -> dict:
    """Comparaison appariée (results/comparison-v1), avec un signal si elle ne correspond plus aux résultats."""
    f = results_dir() / "comparison-v1" / "paired_bootstrap.json"
    data = _read_json(f)
    if data is None:
        raise HTTPException(404, "Aucune comparaison calculée (lancer python -m casting_lab.eval.compare).")
    dirs = _method_dirs()
    compared = data.get("methods", [])
    reasons = []
    missing = sorted(set(dirs) - set(compared))
    gone = sorted(set(compared) - set(dirs))
    if missing:
        reasons.append(f"méthodes évaluées absentes de la comparaison : {', '.join(missing)}")
    if gone:
        reasons.append(f"méthodes comparées sans résultat actuel : {', '.join(gone)}")
    t_comp = f.stat().st_mtime
    newer = sorted(m for m in compared if m in dirs and (dirs[m] / "scores_test.csv").exists()
                   and (dirs[m] / "scores_test.csv").stat().st_mtime > t_comp)
    if newer:
        reasons.append(f"scores réécrits après la comparaison : {', '.join(newer)}")
    return {**data, "stale": bool(reasons), "stale_reasons": reasons}


@app.get("/api/errors")
def errors() -> dict:
    """Analyse d'erreurs croisée (results/errors-v1), relue sans calcul, avec un signal si elle est périmée.

    Chaque cas reçoit sample_id, son numéro dans le jeu de test de la simulation : le navigateur affiche la photo par
    /api/simulation/image/{sample_id}, sans jamais manipuler de chemin. None si le dataset n'est pas disponible.
    """
    f = results_dir() / "errors-v1" / "errors.json"
    data = _read_json(f)
    if data is None:
        raise HTTPException(404, "Aucune analyse d'erreurs calculée (lancer python -m casting_lab.eval.errors).")
    dirs = _method_dirs()
    analysed = data.get("methods", [])
    reasons = []
    missing = sorted(set(dirs) - set(analysed))
    gone = sorted(set(analysed) - set(dirs))
    if missing:
        reasons.append(f"méthodes évaluées absentes de l'analyse : {', '.join(missing)}")
    if gone:
        reasons.append(f"méthodes analysées sans résultat actuel : {', '.join(gone)}")
    t = f.stat().st_mtime
    newer = sorted(m for m in analysed if m in dirs and any(
        (dirs[m] / n).exists() and (dirs[m] / n).stat().st_mtime > t for n in ("scores_test.csv", "metrics.json")))
    if newer:
        reasons.append(f"résultats réécrits après l'analyse : {', '.join(newer)}")
    ids = simulation.sample_ids()
    for c in data.get("cases", []):
        c["sample_id"] = ids.get(c.get("path"))
    return {**data, "images_available": bool(ids), "stale": bool(reasons), "stale_reasons": reasons}


def process_memory_mb() -> float | None:
    """Mémoire résidente du processus de l'API, sans dépendance (Windows : psapi ; Linux : /proc)."""
    try:
        if os.name == "nt":
            import ctypes
            from ctypes import wintypes

            class Counters(ctypes.Structure):
                _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD)] + [
                    (n, ctypes.c_size_t) for n in ("PeakWorkingSetSize", "WorkingSetSize", "QuotaPeakPagedPoolUsage",
                                                   "QuotaPagedPoolUsage", "QuotaPeakNonPagedPoolUsage",
                                                   "QuotaNonPagedPoolUsage", "PagefileUsage", "PeakPagefileUsage")]

            pmc = Counters()
            pmc.cb = ctypes.sizeof(Counters)
            k32 = ctypes.WinDLL("kernel32", use_last_error=True)
            k32.GetCurrentProcess.restype = wintypes.HANDLE  # sans cela, le handle est tronqué en 64 bits
            get_info = k32.K32GetProcessMemoryInfo
            get_info.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
            get_info.restype = wintypes.BOOL
            if not get_info(k32.GetCurrentProcess(), ctypes.byref(pmc), pmc.cb):
                return None
            return pmc.WorkingSetSize / 2**20
        for line in Path("/proc/self/status").read_text().splitlines():
            if line.startswith("VmRSS:"):
                return int(line.split()[1]) / 1024
    except Exception:
        log.exception("mesure de la mémoire impossible")
    return None


@app.get("/api/system")
def system() -> dict:
    return {"memory_mb": process_memory_mb(), "methods_loaded": len(METHODS)}


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "methods_loaded": len(METHODS)}


@app.get("/api/methods", response_model=list[MethodOut])
def methods() -> list[MethodOut]:
    return [
        MethodOut(**m.detector.info.__dict__, threshold=m.threshold, val_ok=histogram(m.val_ok_scores))
        for m in METHODS.values()
    ]


@app.post("/api/inspect", response_model=InspectOut)
async def inspect(file: UploadFile = File(...)) -> InspectOut:
    try:
        image = Image.open(io.BytesIO(await file.read()))
        image.load()
    # OSError couvre le format inconnu (UnidentifiedImageError) et le fichier tronqué ;
    # DecompressionBombError, une image aux dimensions démesurées.
    except (OSError, Image.DecompressionBombError):
        raise HTTPException(status_code=400, detail="Fichier image illisible ou incomplet.")
    return InspectOut(filename=file.filename or "image", width=image.width, height=image.height,
                      results=run_methods(image))


def run_methods(image: Image.Image) -> list[ResultOut]:
    """Fait noter l'image par chaque méthode chargée ; une méthode qui échoue n'empêche pas les autres."""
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
        results.append(ResultOut(method=name, score=score, threshold=m.threshold, decision=decision, inference_ms=ms,
                                 val_ok_percentile=percentile_in(m.val_ok_scores, score)))
    return results


app.include_router(simulation.build_router(run_methods, ResultOut))
