import { useCallback, useEffect, useState } from "react";
import { getHealth, getMethods } from "./api/client";
import InspectionPage from "./components/InspectionPage";
import ModulePlaceholder from "./components/ModulePlaceholder";
import { OfflineIcon } from "./components/icons";

// Les modules A à E. Navigation par l'URL (#A … #E), sans bibliothèque de routage.
export const MODULES = [
  { id: "A", label: "Inspection" },
  { id: "B", label: "Comparaison" },
  { id: "C", label: "Few-shot (k défauts)" },
  { id: "D", label: "Analyse d'erreurs" },
  { id: "E", label: "Rapport" },
];

const RETRY_MS = 5000;

function moduleFromHash() {
  const id = window.location.hash.replace("#", "").toUpperCase();
  return MODULES.some((m) => m.id === id) ? id : "A";
}

export default function App() {
  const [moduleId, setModuleId] = useState(moduleFromHash);
  const [apiUp, setApiUp] = useState(null); // null = première vérification en cours
  const [methods, setMethods] = useState([]);

  useEffect(() => {
    const onHash = () => setModuleId(moduleFromHash());
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  const checkHealth = useCallback(async () => {
    try {
      const h = await getHealth();
      setApiUp(h.status === "ok");
    } catch {
      setApiUp(false);
    }
  }, []);

  // Vérifie l'API au démarrage puis toutes les 5 s : la page se reconnecte seule
  // si l'API est lancée après le navigateur.
  useEffect(() => {
    checkHealth();
    const id = setInterval(checkHealth, RETRY_MS);
    return () => clearInterval(id);
  }, [checkHealth]);

  // Les méthodes sont chargées au démarrage de l'API : on relit la liste à chaque (re)connexion.
  useEffect(() => {
    if (apiUp) getMethods().then(setMethods).catch(() => setMethods([]));
    else if (apiUp === false) setMethods([]);
  }, [apiUp]);

  const current = MODULES.find((m) => m.id === moduleId);

  return (
    <div className="flex min-h-screen flex-col">
      <header className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3 border-b border-line bg-surface px-6 py-3">
        <div className="flex flex-wrap items-baseline gap-3">
          <span className="text-lg font-bold tracking-wide">CASTING AI LAB</span>
          <span className="text-sm text-muted">Inspection visuelle de roues de pompe</span>
        </div>
        <div className="flex flex-wrap items-center gap-x-5 gap-y-2 text-sm">
          <ApiStatus apiUp={apiUp} />
          <span className="font-mono text-muted">
            {methods.length} méthode{methods.length > 1 ? "s" : ""} chargée{methods.length > 1 ? "s" : ""}
          </span>
          <span className="rounded-sm border border-accent bg-accent-soft px-2 py-0.5 font-mono text-xs font-medium tracking-wide text-accent">
            CALCUL EN DIRECT
          </span>
        </div>
      </header>

      {apiUp === false && (
        <div
          role="alert"
          className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 bg-fault px-6 py-2.5 text-white"
        >
          <span className="inline-flex items-center gap-2.5 text-sm font-semibold">
            <OfflineIcon />
            API injoignable — nouvelle tentative automatique toutes les {RETRY_MS / 1000} s
          </span>
          <button
            type="button"
            onClick={checkHealth}
            className="min-h-10 cursor-pointer rounded border border-white px-3.5 text-sm font-semibold hover:bg-white/10"
          >
            Réessayer maintenant
          </button>
        </div>
      )}

      <div className="flex flex-1 flex-wrap items-stretch">
        <nav
          aria-label="Modules"
          className="flex max-w-full flex-[1_1_220px] flex-col gap-1 border-r border-line bg-surface px-3 py-4 md:max-w-60"
        >
          <span className="px-2.5 pb-2 font-mono text-[11px] tracking-widest text-muted">MODULES</span>
          {MODULES.map((m) => {
            const active = m.id === moduleId;
            return (
              <a
                key={m.id}
                href={`#${m.id}`}
                aria-current={active ? "page" : undefined}
                className={
                  "flex min-h-11 items-center gap-2.5 rounded px-2.5 text-sm no-underline " +
                  (active ? "bg-ink font-semibold text-white" : "text-ink hover:bg-line-soft")
                }
              >
                <span className={"w-4 font-mono " + (active ? "text-white" : "text-muted")}>{m.id}</span>
                {m.label}
              </a>
            );
          })}
          <div className="mt-4 flex flex-col gap-1.5 border-t border-line-soft px-2.5 pt-3 text-xs leading-snug text-muted">
            <span className="font-mono text-[11px] tracking-widest">SOURCE DES MODULES B–E</span>
            <span>results/ (évaluateur) — jamais l'API en direct</span>
          </div>
        </nav>

        <main className="box-border flex min-w-0 flex-[999_1_560px] flex-col gap-5 p-6">
          {moduleId === "A" ? (
            <InspectionPage methods={methods} apiUp={apiUp} />
          ) : (
            <ModulePlaceholder module={current} />
          )}
        </main>
      </div>
    </div>
  );
}

function ApiStatus({ apiUp }) {
  if (apiUp === null) return <span className="text-muted">Connexion à l'API…</span>;
  return (
    <span className="inline-flex items-center gap-1.5">
      <span className={"h-2.5 w-2.5 rounded-full " + (apiUp ? "bg-ok" : "bg-fault")} />
      {apiUp ? "API connectée" : "API injoignable"}
    </span>
  );
}
