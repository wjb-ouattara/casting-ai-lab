import { familyOf } from "../methods";
import { MoonIcon, SunIcon } from "./icons";

export default function SettingsPage({ present, setPresent, apiUp, methods, results, onCheck, session, initials, setInitials }) {
  return (
    <div className="grid gap-5 xl:grid-cols-2">
      <Panel title="Affichage">
        <p className="m-0 text-sm leading-relaxed text-muted">
          Le mode présentation passe en clair, renforce les contrastes et agrandit le texte : à utiliser pour la projection
          au tableau, où un fond sombre perd beaucoup de lisibilité.
        </p>
        <div className="flex flex-wrap gap-3">
          <Choice active={!present} onClick={() => setPresent(false)} Icon={MoonIcon} title="Thème sombre" sub="travail à l'écran" />
          <Choice active={present} onClick={() => setPresent(true)} Icon={SunIcon} title="Mode présentation" sub="projection, clair" />
        </div>
      </Panel>

      <Panel title="Connexion à l'API">
        <dl className="m-0 grid grid-cols-2 gap-3 text-sm">
          <Row k="État" v={apiUp == null ? "vérification…" : apiUp ? "en ligne" : "hors ligne"} tone={apiUp ? "text-ok" : apiUp === false ? "text-fault" : ""} />
          <Row k="Adresse" v="/api → http://localhost:8000 (proxy Vite)" />
          <Row k="Vérification" v="toutes les 5 s" />
          <Row k="Méthodes chargées" v={methods.length} />
        </dl>
        <button type="button" onClick={onCheck}
                className="min-h-10 w-fit cursor-pointer rounded-lg border border-line px-4 text-sm font-semibold hover:border-accent hover:text-accent">
          Vérifier maintenant
        </button>
        <p className="m-0 text-xs leading-relaxed text-muted">
          L'adresse se change dans <code className="font-mono text-ink">frontend/vite.config.js</code> ; les méthodes se chargent
          depuis <code className="font-mono text-ink">artifacts/</code> au démarrage de l'API.
        </p>
      </Panel>

      <Panel title="Méthodes et résultats">
        {methods.length === 0 ? (
          <p className="m-0 text-sm text-muted">Aucune méthode chargée.</p>
        ) : (
          <ul className="m-0 flex list-none flex-col gap-2 p-0">
            {methods.map((m) => {
              const r = results.find((x) => x.method === m.name);
              const fam = familyOf(m.name);
              return (
                <li key={m.name} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-line bg-surface-2 px-3 py-2 text-sm">
                  <span className="inline-flex items-center gap-2"><span className={fam.text}><fam.Icon width={16} height={16} /></span>{m.display_name}</span>
                  <span className="font-mono text-xs text-muted">
                    {m.threshold == null ? "seuil non calibré" : `seuil ${m.threshold.toFixed(3)}`}
                    {r ? ` · AUROC ${r.auroc.toFixed(3)}` : " · pas de résultat"}
                  </span>
                </li>
              );
            })}
          </ul>
        )}
      </Panel>

      <Panel title="Profil affiché">
        <label className="flex flex-col gap-1.5 text-sm">
          <span className="text-muted">Initiales de l'avatar (en haut à droite)</span>
          <input value={initials} maxLength={3} onChange={(e) => setInitials(e.target.value.toUpperCase())}
                 className="w-24 rounded-lg border border-line bg-surface-2 px-3 py-2 font-semibold tracking-wider text-ink" />
        </label>
        <p className="m-0 text-xs text-muted">Simple affichage : la plateforme n'a pas de comptes utilisateurs.</p>
      </Panel>

      <Panel title="Session">
        <p className="m-0 text-sm text-muted">
          {session.history.length} pièce(s) inspectée(s) depuis l'ouverture de la page. Rien n'est enregistré sur le disque :
          l'historique disparaît en fermant l'onglet.
        </p>
        <button type="button" onClick={session.clear} disabled={!session.history.length}
                className="min-h-10 w-fit cursor-pointer rounded-lg border border-line px-4 text-sm font-semibold hover:border-defect hover:text-defect disabled:cursor-not-allowed disabled:opacity-50">
          Vider l'historique de la session
        </button>
      </Panel>
    </div>
  );
}

function Panel({ title, children }) {
  return (
    <section className="flex flex-col gap-4 rounded-2xl border border-line bg-surface p-5 shadow-glow">
      <h2 className="m-0 text-base font-semibold">{title}</h2>
      {children}
    </section>
  );
}

function Choice({ active, onClick, Icon, title, sub }) {
  return (
    <button type="button" onClick={onClick} aria-pressed={active}
            className={"flex min-h-14 cursor-pointer items-center gap-3 rounded-xl border px-4 text-left " +
              (active ? "border-accent bg-accent-soft" : "border-line hover:border-accent")}>
      <span className={active ? "text-accent" : "text-muted"}><Icon /></span>
      <span className="flex flex-col"><span className="text-sm font-semibold">{title}</span><span className="text-xs text-muted">{sub}</span></span>
    </button>
  );
}

function Row({ k, v, tone = "" }) {
  return (
    <>
      <dt className="text-muted">{k}</dt>
      <dd className={`m-0 font-mono text-xs leading-5 ${tone}`}>{v}</dd>
    </>
  );
}
