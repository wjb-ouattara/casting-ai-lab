import { useCallback, useEffect, useRef, useState } from "react";
import {
  getSimulationSample, getSimulationStatus, inspectSimulationSample, simulationImageUrl,
} from "../api/client";
import ResultCard, { DecisionBadge } from "./ResultCard";
import { AlertIcon, FactoryIcon, PauseIcon, PlayIcon } from "./icons";

// Export web de la scène Unity (simulation/Assets/Editor/BuildWeb.cs → frontend/public/simulation/).
const BUILD = "/simulation/Build/simulation";
// Temps minimal d'arrêt sous la caméra, pour que la décision se lise (projection en soutenance).
const DWELL_MS = 1500;

// Chaque pièce sur le tapis porte une vraie photo du jeu de test ; c'est cette photo, et elle seule, que l'API analyse.
export default function SimulationPage({ methods, apiUp }) {
  const unity = useUnity();
  const [status, setStatus] = useState(null);
  const [driver, setDriver] = useState(null); // méthode qui commande l'éjecteur
  const [running, setRunning] = useState(false);
  const [phase, setPhase] = useState("idle"); // idle | moving | analysing | decided
  const [current, setCurrent] = useState(null); // réponse de /simulation/inspect
  const [error, setError] = useState(null);
  const [tally, setTally] = useState(emptyTally);

  const runningRef = useRef(running);
  runningRef.current = running;
  const driverRef = useRef(driver);
  driverRef.current = driver;

  useEffect(() => {
    if (!apiUp) return;
    getSimulationStatus().then(setStatus).catch(() => setStatus(null));
  }, [apiUp]);

  useEffect(() => {
    if (!methods.length) return setDriver(null);
    if (!methods.some((m) => m.name === driver)) {
      const calibrated = methods.find((m) => m.threshold != null);
      setDriver((calibrated ?? methods[0]).name);
    }
  }, [methods, driver]);

  // Photo du test portée par la pièce en cours : tirée à l'apparition, analysée sous la caméra.
  const pieceRef = useRef(null); // { sample, photoFailed }

  const send = unity.send; // stable (useCallback sans dépendance)
  const spawn = useCallback(async () => {
    setPhase("moving");
    try {
      const sample = await getSimulationSample("any");
      pieceRef.current = { sample, photoFailed: false };
      // URL absolue : Unity télécharge lui-même la photo pour l'afficher sur la pièce.
      send("SpawnPiece", new URL(simulationImageUrl(sample.sample_id), window.location.origin).href);
    } catch (err) {
      setError(err.message);
      setRunning(false);
      setPhase("idle");
    }
  }, [send]);

  // Événements envoyés par la scène (Bridge.jslib → « castinglab-unity »).
  useEffect(() => {
    const onEvent = async (e) => {
      const { event, payload } = e.detail ?? {};
      if (event === "PhotoError") {
        if (pieceRef.current) pieceRef.current.photoFailed = true;
        setError(`photo non affichée sur la pièce (${payload || "erreur inconnue"})`);
        setRunning(false);
      } else if (event === "PieceAtCamera") {
        const piece = pieceRef.current;
        if (!piece || piece.photoFailed) {
          // Pièce sans photo visible : on ne l'analyse pas, elle continue sans décision.
          setPhase("decided");
          send("Verdict", "error");
          return;
        }
        setPhase("analysing");
        const t0 = performance.now();
        let decision = "error";
        try {
          const report = await inspectSimulationSample(piece.sample.sample_id);
          setCurrent(report);
          setError(null);
          const r = report.results.find((x) => x.method === driverRef.current);
          decision = r?.decision ?? "error";
          setTally((t) => count(t, report.label, decision));
        } catch (err) {
          setError(err.message);
          setRunning(false); // on ne fait pas défiler des pièces sans analyse
        }
        await wait(Math.max(0, DWELL_MS - (performance.now() - t0)));
        setPhase("decided");
        send("Verdict", decision); // "defective" : éjection ; toute autre valeur : la pièce continue
      } else if (event === "PieceDone") {
        setPhase("idle");
        pieceRef.current = null;
        if (runningRef.current) setTimeout(() => runningRef.current && spawn(), 400);
      }
    };
    window.addEventListener("castinglab-unity", onEvent);
    return () => window.removeEventListener("castinglab-unity", onEvent);
  }, [send, spawn]);

  const toggle = () => {
    if (running) return setRunning(false); // la pièce en cours termine son passage
    setRunning(true);
    if (phase === "idle") spawn();
  };

  const blocked = !apiUp ? "API injoignable" : status && !status.available ? `Simulation indisponible : ${status.reason}` :
    !methods.length ? "Aucune méthode chargée côté API" : null;
  const byName = Object.fromEntries(methods.map((m) => [m.name, m]));

  return (
    <div className="grid gap-6 xl:grid-cols-[minmax(0,1.35fr)_minmax(360px,1fr)]">
      <section aria-label="Scène 3D" className="card flex flex-col overflow-hidden rounded-2xl">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line-soft px-5 py-3">
          <span className="inline-flex items-center gap-2.5 font-semibold"><FactoryIcon /> Chaîne d'inspection</span>
          <div className="flex flex-wrap items-center gap-3">
            <label className="flex items-center gap-2 text-sm text-muted">
              Éjecteur commandé par
              <select value={driver ?? ""} onChange={(e) => setDriver(e.target.value)} disabled={!methods.length}
                      className="min-h-10 rounded-lg border border-line bg-surface-2 px-2.5 text-sm text-ink">
                {methods.map((m) => <option key={m.name} value={m.name}>{m.display_name}</option>)}
              </select>
            </label>
            <button type="button" onClick={toggle} disabled={unity.state !== "ready" || !!blocked}
                    className="inline-flex min-h-10 cursor-pointer items-center gap-2 rounded-lg bg-accent-strong px-4 text-sm font-semibold text-white disabled:cursor-not-allowed disabled:opacity-50">
              {running ? <><PauseIcon /> Pause</> : <><PlayIcon /> Démarrer</>}
            </button>
          </div>
        </div>
        <div className="relative aspect-video w-full bg-black">
          {/* id obligatoire : Unity Web cible le canvas par le sélecteur « #id » (clavier, plein écran). */}
          <canvas id="unity-canvas" ref={unity.canvasRef} className="block h-full w-full" tabIndex={-1} />
          <UnityOverlay unity={unity} />
        </div>
        <p className="m-0 border-t border-line-soft px-5 py-2.5 text-xs text-muted">
          Chaque pièce porte une photo réelle du jeu de test : c'est exactement cette photo qui est analysée.
          {running && phase === "idle" ? "" : ` · état : ${PHASES[phase]}`}
        </p>
      </section>

      <section aria-label="Analyse de la pièce" className="card flex flex-col gap-4 rounded-2xl p-5">
        {blocked && <Notice>{blocked}</Notice>}
        {error && <Notice>Analyse impossible : {error}. La chaîne est en pause.</Notice>}
        {!current && !blocked && (
          <p className="m-0 text-sm text-muted">
            Lancez la chaîne : chaque pièce porte une photo réelle tirée au hasard dans le test figé, analysée à son
            passage sous la caméra ({status ? `${status.n_test} photos : ${status.n_ok} saines, ${status.n_def} défectueuses` : "…"}).
          </p>
        )}
        {current && <Analysis report={current} byName={byName} driver={driver} />}
        <Tally tally={tally} driverName={byName[driver]?.display_name ?? driver} onReset={() => setTally(emptyTally)} />
      </section>
    </div>
  );
}

const PHASES = { idle: "en attente", moving: "pièce en approche", analysing: "analyse en cours", decided: "décision appliquée" };

function Analysis({ report, byName, driver }) {
  const truth = report.label === "def" ? "defective" : "ok";
  return (
    <div className="flex flex-col gap-4">
      <div className="flex gap-4">
        <img src={simulationImageUrl(report.sample_id)} alt={`Photo analysée : ${report.filename}`}
             className="h-36 w-36 shrink-0 rounded-lg border border-line object-cover" />
        <dl className="m-0 flex flex-col gap-2 text-sm">
          <div><dt className="text-[11px] tracking-wide text-muted">PHOTO RÉELLE DU TEST</dt>
            <dd className="m-0 font-mono text-xs">{report.filename}</dd></div>
          <div><dt className="text-[11px] tracking-wide text-muted">VRAIE ÉTIQUETTE</dt>
            <dd className="m-0 mt-1"><DecisionBadge decision={truth} small /></dd></div>
          <div><dt className="text-[11px] tracking-wide text-muted">GROUPE · COLLECTION</dt>
            <dd className="m-0 font-mono text-xs">{report.group_id} · {report.collection}</dd></div>
        </dl>
      </div>
      {[...report.results].sort((a, b) => (a.method === driver ? -1 : b.method === driver ? 1 : 0)).map((r) => (
        <div key={r.method} className="flex flex-col gap-1">
          {r.method === driver && <span className="text-[11px] font-semibold tracking-wide text-accent">COMMANDE L'ÉJECTEUR</span>}
          <ResultCard result={r} method={byName[r.method]} />
        </div>
      ))}
    </div>
  );
}

const emptyTally = { n: 0, rejected: 0, accepted: 0, fp: 0, fn: 0, other: 0 };

function count(t, label, decision) {
  const n = { ...t, n: t.n + 1 };
  if (decision === "defective") n.rejected++;
  else if (decision === "ok") n.accepted++;
  else n.other++;
  if (decision === "defective" && label === "ok") n.fp++;
  if (decision === "ok" && label === "def") n.fn++;
  return n;
}

function Tally({ tally, driverName, onReset }) {
  const cell = (label, value, title) => (
    <div className="flex flex-col gap-0.5" title={title}>
      <dt className="text-[11px] tracking-wide text-muted">{label}</dt>
      <dd className="m-0 font-mono text-xl tabular-nums">{value}</dd>
    </div>
  );
  return (
    <div className="mt-auto flex flex-col gap-2 border-t border-line-soft pt-3">
      <div className="flex items-center justify-between gap-3">
        <span className="text-sm font-semibold">Session · {driverName ?? "—"}</span>
        <button type="button" onClick={onReset} className="cursor-pointer text-xs text-muted underline hover:text-ink">remettre à zéro</button>
      </div>
      <dl className="m-0 grid grid-cols-5 gap-3">
        {cell("PIÈCES", tally.n)}
        {cell("ACCEPTÉES", tally.accepted)}
        {cell("REJETÉES", tally.rejected)}
        {cell("FAUSSES ALARMES", tally.fp, "Pièce saine rejetée")}
        {cell("DÉFAUTS MANQUÉS", tally.fn, "Pièce défectueuse acceptée")}
      </dl>
      <p className="m-0 text-xs text-muted">
        Décisions réelles sur un échantillon aléatoire de cette session ; les performances évaluées sont dans le module
        Comparaison.{tally.other ? ` ${tally.other} pièce(s) sans décision (méthode en erreur ou non calibrée).` : ""}
      </p>
    </div>
  );
}

function Notice({ children }) {
  return (
    <div role="alert" className="flex items-start gap-2.5 rounded-lg border border-fault bg-fault-soft px-3.5 py-3 text-[13px] leading-snug text-fault-ink">
      <AlertIcon className="mt-0.5 shrink-0" /> <span>{children}</span>
    </div>
  );
}

function UnityOverlay({ unity }) {
  if (unity.state === "ready") return null;
  let body;
  if (unity.state === "loading") {
    body = (
      <>
        <span>Chargement de la scène 3D… {Math.round(unity.progress * 100)} %</span>
        <span className="h-1.5 w-56 overflow-hidden rounded-full bg-white/15">
          <span className="block h-full bg-accent" style={{ width: `${unity.progress * 100}%` }} />
        </span>
      </>
    );
  } else if (unity.state === "missing") {
    body = (
      <>
        <strong>Export web de la scène introuvable.</strong>
        <span className="max-w-md text-center text-xs opacity-80">
          Générer <code className="font-mono">frontend/public/simulation/</code> : dans Unity, menu
          « Casting AI Lab → Exporter pour le web ».
        </span>
      </>
    );
  } else {
    body = <><strong>La scène 3D n'a pas pu démarrer.</strong><span className="text-xs opacity-80">{unity.error}</span></>;
  }
  return <div className="absolute inset-0 flex flex-col items-center justify-center gap-3 text-sm text-white">{body}</div>;
}

const wait = (ms) => new Promise((r) => setTimeout(r, ms));

// Charge l'export Unity dans le canvas ; « ready » quand la scène a envoyé son événement Ready.
function useUnity() {
  const canvasRef = useRef(null);
  const instanceRef = useRef(null);
  const [state, setState] = useState("loading"); // loading | ready | missing | error
  const [progress, setProgress] = useState(0);
  const [error, setError] = useState(null);

  useEffect(() => {
    let cancelled = false;
    let sceneReady = false; // « prête » = instance créée ET événement Ready reçu, dans n'importe quel ordre
    const markReady = () => !cancelled && sceneReady && instanceRef.current && setState("ready");
    const onEvent = (e) => {
      if (e.detail?.event === "Ready") { sceneReady = true; markReady(); }
    };
    window.addEventListener("castinglab-unity", onEvent);

    // Différé d'un tour : en développement, React monte/démonte l'effet deux fois (StrictMode) ;
    // le premier montage est annulé avant d'avoir créé une instance sur le canvas.
    const timer = setTimeout(() => loadScript(`${BUILD}.loader.js`)
      .then(() => window.createUnityInstance(canvasRef.current, {
        dataUrl: `${BUILD}.data`,
        frameworkUrl: `${BUILD}.framework.js`,
        codeUrl: `${BUILD}.wasm`,
        streamingAssetsUrl: "/simulation/StreamingAssets",
        companyName: "CASTING AI LAB",
        productName: "Simulation",
        productVersion: "0.1",
      }, (p) => !cancelled && setProgress(p)))
      .then((instance) => {
        if (cancelled) return instance.Quit();
        instanceRef.current = instance;
        markReady();
      })
      .catch((err) => {
        if (cancelled) return;
        setState(err === "missing" ? "missing" : "error");
        setError(String(err?.message ?? err));
      }), 0);

    return () => {
      cancelled = true;
      clearTimeout(timer);
      window.removeEventListener("castinglab-unity", onEvent);
      instanceRef.current?.Quit();
      instanceRef.current = null;
    };
  }, []);

  const send = useCallback((method, value) => {
    instanceRef.current?.SendMessage("SimulationBridge", method, value);
  }, []);

  return { canvasRef, state, progress, error, send };
}

function loadScript(src) {
  if (window.createUnityInstance) return Promise.resolve();
  return new Promise((resolve, reject) => {
    const s = document.createElement("script");
    s.src = src;
    // Fichier absent : Vite renvoie la page d'accueil (200) au lieu d'une 404, donc on vérifie aussi le résultat.
    s.onload = () => (window.createUnityInstance ? resolve() : (s.remove(), reject("missing")));
    s.onerror = () => { s.remove(); reject("missing"); };
    document.body.appendChild(s);
  });
}
