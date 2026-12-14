import { useCallback, useEffect, useRef, useState } from "react";
import { getHealth, getMethods, getResults, getSystem, inspectImage } from "./api/client";
import AboutPage from "./components/AboutPage";
import ComparisonPage from "./components/ComparisonPage";
import ErrorsPage from "./components/ErrorsPage";
import InspectionPage from "./components/InspectionPage";
import KpiCards from "./components/KpiCards";
import ModulePlaceholder from "./components/ModulePlaceholder";
import SettingsPage from "./components/SettingsPage";
import SimulationPage from "./components/SimulationPage";
import Sidebar, { NAV, NAV_EXTRA } from "./components/Sidebar";
import { MoonIcon, OfflineIcon, SunIcon } from "./components/icons";

export const RETRY_MS = 5000;
const HISTORY_MAX = 20;
const PAGES = [...NAV, ...NAV_EXTRA];
const TITLES = {
  A: ["Inspection Intelligente", "Analysez, détectez et comparez les anomalies sur vos roues de pompe"],
  B: ["Comparaison", "Performances des méthodes sur le test figé"],
  C: ["Few-shot", "Combien de défauts réels faut-il au modèle supervisé ?"],
  D: ["Analyse d'erreurs", "Faux positifs, faux négatifs et désaccords entre méthodes"],
  E: ["Rapport", "Synthèse des résultats"],
  simulation: ["Simulation", "Chaîne d'inspection : vraies photos du test, analysées en direct"],
  parametres: ["Paramètres", "Affichage, connexion à l'API et session"],
  apropos: ["À propos", "Le projet, l'équipe et les méthodes"],
};

function pageFromHash() {
  const id = window.location.hash.replace("#", "");
  const hit = PAGES.find((p) => p.id.toLowerCase() === id.toLowerCase());
  return hit ? hit.id : "A";
}

function useStored(key, initial) {
  const [v, setV] = useState(() => {
    try {
      const raw = localStorage.getItem(key);
      return raw == null ? initial : JSON.parse(raw);
    } catch {
      return initial;
    }
  });
  useEffect(() => localStorage.setItem(key, JSON.stringify(v)), [key, v]);
  return [v, setV];
}

function usePresentationMode() {
  const [on, setOn] = useStored("casting-present", false);
  useEffect(() => {
    document.documentElement.dataset.theme = on ? "present" : "";
  }, [on]);
  return [on, setOn];
}

const today = () => new Date().toISOString().slice(0, 10);

// Compteur réel des analyses faites sur ce poste (aucune valeur de départ inventée).
function useCounter() {
  const [c, setC] = useStored("casting-counter", { total: 0, day: today(), today: 0 });
  const view = c.day === today() ? c : { ...c, day: today(), today: 0 };
  const increment = useCallback(() => setC((p) => {
    const sameDay = p.day === today();
    return { total: p.total + 1, day: today(), today: (sameDay ? p.today : 0) + 1 };
  }), [setC]);
  return [view, increment];
}

// Session d'inspection : uniquement les pièces réellement analysées depuis l'ouverture de la page.
function useSession(onAnalysed) {
  const [history, setHistory] = useState([]);
  const [currentId, setCurrentId] = useState(null);
  const [pending, setPending] = useState(null);
  const [error, setError] = useState(null);
  const historyRef = useRef(history);
  historyRef.current = history;
  useEffect(() => () => historyRef.current.forEach((h) => URL.revokeObjectURL(h.url)), []);

  const analyse = useCallback(async (file) => {
    if (!file || pending) return;
    const url = URL.createObjectURL(file);
    setPending({ url, name: file.name });
    setError(null);
    try {
      const report = await inspectImage(file);
      const entry = { id: crypto.randomUUID(), url, report, at: new Date() };
      setHistory((h) => {
        h.slice(HISTORY_MAX - 1).forEach((old) => URL.revokeObjectURL(old.url));
        return [entry, ...h].slice(0, HISTORY_MAX);
      });
      setCurrentId(entry.id);
      onAnalysed();
    } catch (err) {
      URL.revokeObjectURL(url);
      setError({ message: err.message, rejected: err.status === 400, filename: file.name });
    } finally {
      setPending(null);
    }
  }, [pending, onAnalysed]);

  const clear = useCallback(() => {
    historyRef.current.forEach((h) => URL.revokeObjectURL(h.url));
    setHistory([]);
    setCurrentId(null);
    setError(null);
  }, []);

  const current = history.find((h) => h.id === currentId) ?? null;
  return { history, current, pending, error, analyse, select: setCurrentId, clear };
}

export default function App() {
  const [page, setPage] = useState(pageFromHash);
  const [apiUp, setApiUp] = useState(null); // null = première vérification en cours
  const [methods, setMethods] = useState([]);
  const [results, setResults] = useState([]);
  const [memorySamples, setMemorySamples] = useState([]);
  const [present, setPresent] = usePresentationMode();
  const [initials, setInitials] = useStored("casting-initials", "JD");
  const [counter, increment] = useCounter();
  const session = useSession(increment);

  useEffect(() => {
    const onHash = () => setPage(pageFromHash());
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  const checkHealth = useCallback(async () => {
    try {
      const h = await getHealth();
      setApiUp(h.status === "ok");
      const s = await getSystem().catch(() => null);
      if (s?.memory_mb != null) setMemorySamples((m) => [...m, s.memory_mb].slice(-60));
    } catch {
      setApiUp(false);
    }
  }, []);

  useEffect(() => {
    checkHealth();
    const id = setInterval(checkHealth, RETRY_MS);
    return () => clearInterval(id);
  }, [checkHealth]);

  // Méthodes et résultats sont relus à chaque (re)connexion de l'API.
  useEffect(() => {
    if (apiUp) {
      getMethods().then(setMethods).catch(() => setMethods([]));
      getResults().then(setResults).catch(() => setResults([]));
    } else if (apiUp === false) {
      setMethods([]);
    }
  }, [apiUp]);

  const [title, subtitle] = TITLES[page];
  const module = NAV.find((n) => n.id === page);

  return (
    <div className="min-h-screen">
      <Sidebar current={page} />

      <div className="flex min-h-screen min-w-0 flex-col lg:pl-[222px]">
        <header className="topbar sticky top-0 z-30 flex flex-wrap items-center justify-between gap-4 border-b border-line-soft px-6 py-4 lg:px-8">
          <div className="flex items-center gap-4">
            <span aria-hidden="true" className="h-11 w-[5px] -skew-x-[14deg] rounded-sm bg-accent-strong shadow-glow-strong" />
            <div>
              <h1 className="m-0 text-[24px] font-semibold leading-tight">{title}</h1>
              <p className="m-0 mt-0.5 text-sm text-muted">{subtitle}</p>
            </div>
          </div>
          <div className="flex items-center gap-5">
            <ApiStatus apiUp={apiUp} />
            <span aria-hidden="true" className="hidden h-8 w-px bg-line sm:block" />
            <ThemeSwitch present={present} setPresent={setPresent} />
            <a href="#parametres" title="Paramètres (initiales modifiables)"
               className="grid h-11 w-11 place-items-center rounded-full bg-accent-soft font-semibold text-accent no-underline ring-1 ring-line hover:ring-accent">
              {initials}
            </a>
          </div>
        </header>

        {apiUp === false && (
          <div role="alert" className="mx-6 mt-4 flex flex-wrap items-center justify-between gap-x-4 gap-y-2 rounded-xl border border-fault/50 bg-fault-soft px-4 py-2.5 text-fault-ink lg:mx-8">
            <span className="inline-flex items-center gap-2.5 text-sm font-semibold">
              <OfflineIcon />
              API injoignable — nouvelle tentative toutes les {RETRY_MS / 1000} s
              <span className="font-mono text-xs font-normal opacity-80">(uvicorn est-il lancé sur le port 8000 ?)</span>
            </span>
            <button type="button" onClick={checkHealth}
                    className="min-h-10 cursor-pointer rounded-lg border border-fault px-3.5 text-sm font-semibold hover:bg-fault/10">
              Réessayer maintenant
            </button>
          </div>
        )}

        <main className="flex flex-1 flex-col gap-6 px-6 py-6 lg:px-8">
          {page === "A" && (
            <>
              <KpiCards results={results} history={session.history} counter={counter} memorySamples={memorySamples} />
              <InspectionPage methods={methods} apiUp={apiUp} session={session} />
            </>
          )}
          {page === "B" && <ComparisonPage results={results} apiUp={apiUp} />}
          {page === "D" && <ErrorsPage apiUp={apiUp} />}
          {module && !["A", "B", "D", "simulation"].includes(page) && <ModulePlaceholder module={module} />}
          {page === "simulation" && <SimulationPage methods={methods} apiUp={apiUp} />}
          {page === "parametres" && (
            <SettingsPage present={present} setPresent={setPresent} apiUp={apiUp} methods={methods} results={results}
                          onCheck={checkHealth} session={session} initials={initials} setInitials={setInitials} />
          )}
          {page === "apropos" && <AboutPage />}
        </main>
      </div>
    </div>
  );
}

function ApiStatus({ apiUp }) {
  if (apiUp === null) return <span className="text-sm text-muted">Connexion…</span>;
  return (
    <span className="inline-flex items-center gap-2.5 text-sm">
      <span className="relative flex h-2.5 w-2.5">
        {apiUp && <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-ok opacity-60" />}
        <span className={"relative inline-flex h-2.5 w-2.5 rounded-full " + (apiUp ? "bg-ok" : "bg-fault")} />
      </span>
      {apiUp ? "Système en ligne" : "API hors ligne"}
    </span>
  );
}

// Bascule soleil (mode présentation, clair et très contrasté) / lune (thème sombre).
function ThemeSwitch({ present, setPresent }) {
  const opt = (on, label, Icon) => (
    <button type="button" aria-pressed={present === on} aria-label={label} title={label} onClick={() => setPresent(on)}
            className={"grid h-9 w-9 cursor-pointer place-items-center rounded-full " +
              (present === on ? "nav-active text-white" : "text-ink/80 hover:text-ink")}>
      <Icon width={18} height={18} />
    </button>
  );
  return (
    <div className="flex items-center gap-1 rounded-full border border-line bg-surface p-1">
      {opt(true, "Mode présentation (clair)", SunIcon)}
      {opt(false, "Thème sombre", MoonIcon)}
    </div>
  );
}
