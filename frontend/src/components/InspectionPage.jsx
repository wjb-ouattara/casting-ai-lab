import { useEffect, useRef, useState } from "react";
import { FAMILIES, consensus, familyOf } from "../methods";
import ResultCard, { fmt } from "./ResultCard";
import Spark from "./Spark";
import {
  AlertIcon, AlignIcon, AtomIcon, BarsIcon, BulbIcon, CheckBold, ChevronDownIcon, ChevronIcon, ClockIcon, ExpandIcon,
  GridIcon, ImageIcon, MinusIcon, PanelIcon, PlayIcon, PlusIcon, QuestionIcon, SplitIcon,
} from "./icons";

const TABS = [
  { id: "results", label: "Résultats", Icon: BarsIcon },
  { id: "heatmap", label: "Heatmap", Icon: GridIcon },
  { id: "details", label: "Détails", Icon: PanelIcon },
  { id: "history", label: "Historique", Icon: ClockIcon },
];

// « Score d'anomalie » affiché : rapport score / seuil (1 = seuil), maximum sur les méthodes calibrées.
// Les scores bruts n'ont pas d'échelle commune ; ce rapport, lui, se lit de la même façon pour toutes.
const ratio = (r) => (r.score != null && r.threshold ? r.score / r.threshold : null);
const fr2 = (x) => x.toLocaleString("fr-FR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

// Module A — Inspection. La session (historique, analyse en cours) est gérée par App.
export default function InspectionPage({ methods, apiUp, session }) {
  const { history, current, pending, error, analyse, select } = session;
  const [tab, setTab] = useState("results");
  const byName = Object.fromEntries(methods.map((m) => [m.name, m]));
  const report = pending ? null : current?.report ?? null;
  const anyMap = methods.some((m) => m.has_anomaly_map);

  return (
    <>
      <section aria-label="Inspection en temps réel" className="card overflow-hidden rounded-2xl">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line bg-gradient-to-r from-accent-strong/25 via-accent-strong/5 to-transparent px-6 py-4">
          <h2 className="m-0 inline-flex items-center gap-3.5 text-[19px] font-semibold">
            <span className="text-accent"><AlignIcon width={22} height={22} /></span>
            Inspection en temps réel
          </h2>
          <label className="relative inline-flex items-center gap-2.5 text-sm">
            <span className={"h-2.5 w-2.5 rounded-full " + (apiUp ? "bg-ok" : "bg-fault")} />
            <span className="sr-only">Mode de calcul</span>
            <select defaultValue="direct" className="cursor-pointer appearance-none bg-transparent pr-6 text-sm text-ink">
              <option value="direct">Mode en direct</option>
              <option value="replay" disabled>Mode rejeu (à venir)</option>
            </select>
            <ChevronDownIcon width={16} height={16} className="pointer-events-none absolute right-0 text-muted" />
          </label>
        </div>

        <div className="grid gap-5 p-5 lg:grid-cols-[minmax(280px,0.9fr)_minmax(0,1.25fr)]">
          <Viewer key={current?.id ?? "empty"} url={pending?.url ?? current?.url} scanning={Boolean(pending)} onFile={analyse}
                  caption={current && !pending ? `${current.report.filename} · ${current.report.width} × ${current.report.height}` : null}
                  rejected={error?.rejected ? error : null} />

          <div className="flex min-w-0 flex-col rounded-2xl border border-line bg-surface/70">
            <div role="tablist" aria-label="Vues du résultat" className="flex gap-2 overflow-x-auto p-2.5">
              {TABS.map((t) => {
                const active = tab === t.id;
                const disabled = t.id === "heatmap" && !anyMap;
                return (
                  <button key={t.id} type="button" role="tab" aria-selected={active} onClick={() => setTab(t.id)}
                          title={disabled ? "Aucune méthode chargée ne produit de carte d'anomalie" : undefined}
                          className={"inline-flex min-h-[46px] shrink-0 cursor-pointer items-center gap-2.5 rounded-xl px-6 text-[15px] " +
                            (active ? "nav-active font-semibold text-white" : "bg-surface-2/60 text-ink/80 hover:text-ink")}>
                    <t.Icon width={18} height={18} />
                    {t.label}
                    {t.id === "history" && history.length > 0 && (
                      <span className="rounded-full bg-app/60 px-1.5 font-mono text-[11px]">{history.length}</span>
                    )}
                  </button>
                );
              })}
            </div>
            <div role="tabpanel" className="flex flex-col gap-5 px-5 pb-5 pt-3">
              {tab === "results" && (
                <ResultsTab report={report} pending={pending} error={error} methods={methods} byName={byName} apiUp={apiUp} />
              )}
              {tab === "heatmap" && <HeatmapTab anyMap={anyMap} />}
              {tab === "details" && <DetailsTab report={report} byName={byName} />}
              {tab === "history" && <HistoryTab history={history} currentId={current?.id} onSelect={(id) => { select(id); setTab("results"); }} />}
            </div>
          </div>
        </div>
      </section>

      <Pipeline pending={pending} current={current} error={error} onFile={analyse} nMethods={methods.length} />
    </>
  );
}

// ---------------------------------------------------------------- visionneuse

function Viewer({ url, scanning, onFile, caption, rejected }) {
  const [zoom, setZoom] = useState(1);
  const [dragOver, setDragOver] = useState(false);
  const box = useRef(null);
  useEffect(() => setZoom(1), [url]);

  return (
    <div className="flex flex-col gap-3">
      <div ref={box}
           onDragOver={(e) => { e.preventDefault(); setDragOver(true); }}
           onDragLeave={() => setDragOver(false)}
           onDrop={(e) => { e.preventDefault(); setDragOver(false); onFile(e.dataTransfer.files?.[0]); }}
           className={"relative aspect-[1.08] w-full overflow-hidden rounded-2xl border bg-[radial-gradient(circle_at_50%_45%,var(--surface-2),var(--app))] " +
             (dragOver ? "border-accent" : "border-line")}>
        <Corners />
        {url ? (
          <img src={url} alt="Pièce analysée" style={{ transform: `scale(${zoom})` }}
               className="absolute inset-[9%] h-[82%] w-[82%] object-contain transition-transform" />
        ) : (
          <label className="absolute inset-0 flex cursor-pointer flex-col items-center justify-center gap-4 px-8 text-center">
            <span className={"grid h-20 w-20 place-items-center rounded-full border-2 border-dashed " + (dragOver ? "border-accent text-accent" : "border-graph text-muted")}>
              <ImageIcon width={30} height={30} />
            </span>
            <span className="text-[15px] font-semibold">{dragOver ? "Relâchez pour lancer l'analyse" : "Déposez une image de roue de pompe"}</span>
            <span className="text-sm text-muted">ou cliquez pour en choisir une · PNG ou JPEG</span>
            <input type="file" accept="image/*" className="sr-only" onChange={(e) => { onFile(e.target.files?.[0]); e.target.value = ""; }} />
          </label>
        )}
        {scanning && (
          <div aria-hidden="true" className="pointer-events-none absolute inset-x-0 top-0 h-full">
            <div className="absolute inset-x-0 h-0.5 animate-scan bg-accent shadow-[0_0_18px_4px_var(--accent)]" />
          </div>
        )}
        {caption && <span className="absolute inset-x-16 top-4 truncate text-center font-mono text-[11px] text-muted">{caption}</span>}
        <div className="absolute bottom-4 left-4 flex items-center gap-2 text-sm">
          <IconBtn label="Dézoomer" disabled={!url} onClick={() => setZoom((z) => Math.max(0.5, z - 0.25))}><MinusIcon /></IconBtn>
          <span className="w-12 text-center tabular-nums">{Math.round(zoom * 100)}%</span>
          <IconBtn label="Zoomer" disabled={!url} onClick={() => setZoom((z) => Math.min(4, z + 0.25))}><PlusIcon /></IconBtn>
        </div>
        <div className="absolute bottom-4 right-4">
          <IconBtn label="Plein écran" onClick={() => box.current?.requestFullscreen?.()}><ExpandIcon /></IconBtn>
        </div>
      </div>
      {rejected && (
        <div role="alert" className="rounded-xl border border-dashed border-fault bg-fault-soft p-3.5 text-fault-ink">
          <span className="block text-sm font-semibold">Fichier refusé</span>
          <span className="text-[13px] leading-snug">« {rejected.filename} » : {rejected.message}</span>
        </div>
      )}
    </div>
  );
}

function Corners() {
  return (
    <svg aria-hidden="true" viewBox="0 0 100 100" preserveAspectRatio="none" className="pointer-events-none absolute inset-0 h-full w-full text-accent">
      <path d="M7 15V7h8M85 7h8v8M93 85v8h-8M15 93H7v-8" fill="none" stroke="currentColor" strokeWidth="3" vectorEffect="non-scaling-stroke" />
    </svg>
  );
}

function IconBtn({ label, onClick, children, disabled }) {
  return (
    <button type="button" aria-label={label} title={label} onClick={onClick} disabled={disabled}
            className="grid h-9 w-9 cursor-pointer place-items-center rounded-lg text-ink/85 hover:bg-surface-2 hover:text-ink disabled:cursor-default disabled:opacity-40">
      {children}
    </button>
  );
}

// ---------------------------------------------------------------- onglet Résultats

function verdictOf(c, nResults) {
  const all = c.calibrated === nResults;
  return {
    ok: { title: "Pièce Normale", sub: "Aucune anomalie détectée", Icon: CheckBold, tone: "text-ok", disc: "bg-ok/15 ring-ok/40 shadow-[0_0_32px_rgb(52_211_153/0.35)]", bar: "bg-ok",
          conclusion: all ? "Cette pièce est considérée comme saine selon tous les modèles." : `Cette pièce est considérée comme saine selon les ${c.calibrated} modèles calibrés.` },
    defective: { title: "Pièce Défectueuse", sub: "Anomalie détectée", Icon: AlertIcon, tone: "text-defect", disc: "bg-defect/15 ring-defect/40 shadow-[0_0_32px_rgb(255_138_61/0.35)]", bar: "bg-defect",
                 conclusion: all ? "Cette pièce est considérée comme défectueuse selon tous les modèles." : `Cette pièce est considérée comme défectueuse selon les ${c.calibrated} modèles calibrés.` },
    split: { title: "Résultat partagé", sub: `${c.defective} modèle(s) détecte(nt) une anomalie, ${c.healthy} non`, Icon: SplitIcon, tone: "text-amber", disc: "bg-amber/15 ring-amber/40", bar: "bg-amber",
             conclusion: "Les modèles ne sont pas d'accord sur cette pièce ; aucune règle de vote n'est encore décidée. Examinez chaque méthode dans l'onglet Détails." },
    undecided: { title: "Non tranchée", sub: "Aucun modèle n'a de seuil calibré", Icon: QuestionIcon, tone: "text-muted", disc: "bg-surface-2 ring-line", bar: "bg-graph",
                 conclusion: "Aucun modèle n'a de seuil calibré : aucune décision n'est possible pour cette pièce." },
  }[c.state];
}

function ResultsTab({ report, pending, error, methods, byName, apiUp }) {
  if (pending) return <Loading methods={methods} />;
  if (error && !error.rejected) {
    return (
      <div role="alert" className="rounded-xl border border-fault bg-fault-soft p-4 text-sm leading-snug text-fault-ink">
        <strong>L'analyse a échoué.</strong> {error.message}
        {apiUp === false ? " L'API est injoignable." : " Détail technique dans le journal de l'API."}
      </div>
    );
  }
  if (!report) return methods.length ? <Ready methods={methods} /> : <NoMethods />;
  if (report.results.length === 0) return <NoMethods imageReceived />;

  const c = consensus(report.results);
  const v = verdictOf(c, report.results.length);
  const ratios = report.results.map(ratio).filter((x) => x != null);
  const score = ratios.length ? Math.max(...ratios) : null;
  const loaded = new Set(report.results.map((r) => familyOf(r.method).id));
  const missing = FAMILIES.filter((f) => f.expected && !loaded.has(f.id));

  return (
    <>
      <div className="flex flex-wrap items-center gap-6">
        <span className={`grid h-[74px] w-[74px] shrink-0 place-items-center rounded-full ring-2 ${v.disc} ${v.tone}`}>
          <v.Icon width={36} height={36} />
        </span>
        <div className="flex min-w-0 flex-1 flex-col">
          <span className={`text-[30px] font-semibold leading-tight ${v.tone}`}>{v.title}</span>
          <span className="text-base text-ink/85">{v.sub}</span>
        </div>
        <div className="flex items-center gap-5 rounded-xl border border-line bg-gradient-to-br from-surface-2 to-surface px-5 py-3"
             title="Rapport score / seuil (1,00 = seuil de la méthode), maximum sur les méthodes calibrées. Les scores bruts n'ont pas d'échelle commune.">
          <div className="flex flex-col">
            <span className="text-sm text-ink/80">Score d'anomalie</span>
            <span className="text-[28px] font-semibold tabular-nums">{score == null ? "—" : fr2(score)}</span>
          </div>
          {score != null && (
            <span className={`grid h-9 w-9 place-items-center rounded-full ${score < 1 ? "bg-ok text-on-defect" : "bg-defect text-on-defect"}`}>
              {score < 1 ? <CheckBold width={18} height={18} /> : <AlertIcon width={18} height={18} />}
            </span>
          )}
        </div>
      </div>
      <div aria-hidden="true" className={`h-[3px] rounded-full ${v.bar} shadow-[0_0_10px_currentColor] ${v.tone}`} />

      <h3 className="m-0 text-[17px] font-semibold">Analyses des méthodes</h3>
      <div className="grid grid-cols-[repeat(auto-fit,minmax(165px,1fr))] gap-4">
        {report.results.map((r) => <MethodCard key={r.method} result={r} method={byName[r.method]} />)}
        {missing.map((f) => <MissingCard key={f.id} family={f} />)}
      </div>

      <div className="flex gap-4 rounded-xl border border-line bg-surface-2/60 px-5 py-4">
        <span className="text-amber"><BulbIcon width={24} height={24} /></span>
        <div className="flex flex-col gap-0.5">
          <span className="font-semibold text-amber">Conclusion</span>
          <span className="text-[15px] leading-relaxed">
            {v.conclusion}
            {c.failed > 0 && ` ${c.failed} méthode(s) en erreur n'ont pas donné de score.`}
          </span>
        </div>
      </div>
    </>
  );
}

const BADGE = {
  ok: ["Normal", "bg-ok/20 text-ok"],
  defective: ["Défaut", "bg-defect/20 text-defect"],
  no_threshold: ["Sans seuil", "bg-surface-2 text-muted"],
  error: ["Erreur", "bg-fault/20 text-fault"],
};

function MethodCard({ result, method }) {
  const fam = familyOf(result.method);
  const [label, cls] = BADGE[result.decision] ?? ["?", "bg-fault/20 text-fault"];
  const hist = method?.val_ok;
  const r = ratio(result);
  const marker = hist && result.score != null
    ? Math.min(1, Math.max(0, (result.score - hist.bin_edges[0]) / (hist.bin_edges.at(-1) - hist.bin_edges[0])))
    : null;
  return (
    <article className="relative flex min-h-[150px] flex-col overflow-hidden rounded-xl border border-line bg-gradient-to-br from-surface-2 to-surface p-4"
             title={result.score != null ? `Score brut ${fmt(result.score)} · seuil ${fmt(result.threshold)} · courbe : distribution Val-OK, trait : cette pièce` : result.error}>
      <div className="flex items-start gap-3.5">
        <span className={fam.text}><fam.Icon width={30} height={30} /></span>
        <div className="flex min-w-0 flex-col gap-1.5">
          <span className="truncate text-base font-semibold">{fam.label}</span>
          <span className={`w-fit rounded-md px-2.5 py-0.5 text-xs font-semibold ${cls}`}>{label}</span>
        </div>
      </div>
      <span className="relative z-10 mt-3 text-[15px] text-ink/85">Score : {r != null ? fr2(r) : result.score != null ? fmt(result.score) : "—"}</span>
      {hist && <Spark values={hist.counts} marker={marker} className={`absolute bottom-1 right-0 h-14 w-[62%] ${fam.text}`}
                      label="distribution des scores des pièces saines de validation, et position de cette pièce" />}
    </article>
  );
}

function MissingCard({ family }) {
  return (
    <article className="relative flex min-h-[150px] flex-col overflow-hidden rounded-xl border border-dashed border-line p-4"
             title={`${family.label} n'est pas encore livré (${family.owner}). Aucun score n'est simulé.`}>
      <div className="flex items-start gap-3.5">
        <span className={`${family.text} opacity-60`}><family.Icon width={30} height={30} /></span>
        <div className="flex flex-col gap-1.5">
          <span className="text-base font-semibold text-ink/80">{family.label}</span>
          <span className="w-fit rounded-md bg-surface-2 px-2.5 py-0.5 text-xs font-semibold text-muted">Non livrée</span>
        </div>
      </div>
      <span className="mt-3 text-[15px] text-muted">Score : —</span>
      <Spark values={[0, 0]} dashed className={`absolute bottom-4 right-0 h-6 w-[62%] text-graph`} />
    </article>
  );
}

function Loading({ methods }) {
  return (
    <div className="flex flex-col gap-3" aria-live="polite">
      <span className="font-mono text-sm text-accent">Analyse en cours…</span>
      {Array.from({ length: Math.max(methods.length, 1) }, (_, i) => (
        <div key={i} className="h-24 animate-pulse rounded-xl border border-line bg-surface-2/60" />
      ))}
      <span className="text-[13px] text-muted">Aucun chiffre provisoire n'est affiché pendant le calcul.</span>
    </div>
  );
}

function Ready({ methods }) {
  return (
    <div className="flex flex-col gap-3">
      <span className="font-mono text-[11px] tracking-widest text-ok">PRÊTE</span>
      <span className="text-xl font-semibold">Chargez une pièce pour lancer l'inspection</span>
      <ul className="m-0 flex list-none flex-col gap-2 p-0">
        {methods.map((m) => (
          <li key={m.name} className="flex flex-wrap items-center justify-between gap-2 border-t border-line pt-2 text-sm">
            <span className="font-semibold">{m.display_name}</span>
            <span className="font-mono text-xs text-muted">
              {m.threshold == null ? "seuil non calibré" : `seuil ${fmt(m.threshold)}`}
              {m.val_ok ? ` · Val-OK n = ${m.val_ok.n}` : ""}
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}

function NoMethods({ imageReceived }) {
  return (
    <div className="flex flex-col gap-3">
      <span className="font-mono text-[11px] tracking-widest text-muted">AUCUNE MÉTHODE CHARGÉE</span>
      <span className="text-xl font-semibold">Aucun modèle n'est disponible côté API</span>
      <span className="text-sm leading-relaxed text-muted">
        {imageReceived ? "L'image a bien été reçue, mais aucun modèle ne peut l'analyser. " : ""}
        Une méthode apparaît dès que son dossier est déposé dans <code className="font-mono text-ink">artifacts/</code> avec un{" "}
        <code className="font-mono text-ink">method.json</code>, puis l'API redémarrée.
      </span>
    </div>
  );
}

// ---------------------------------------------------------------- autres onglets

function HeatmapTab({ anyMap }) {
  return (
    <div className="flex flex-col items-center gap-3 py-10 text-center">
      <span className="grid h-14 w-14 place-items-center rounded-full bg-surface-2 text-muted ring-1 ring-line"><GridIcon width={26} height={26} /></span>
      <span className="text-lg font-semibold">{anyMap ? "Cartes d'anomalie" : "Aucune carte d'anomalie disponible"}</span>
      <span className="max-w-md text-sm leading-relaxed text-muted">
        Les méthodes chargées ne localisent pas les défauts. PatchCore (et la version à patchs de CutPaste) produiront des
        cartes, affichées comme <strong className="text-ink">qualitatives</strong> : le dataset n'a pas de masques. Le Grad-CAM du
        ResNet18 sera présenté comme une explication, jamais comme une carte d'anomalie.
      </span>
    </div>
  );
}

function DetailsTab({ report, byName }) {
  if (!report) return <span className="text-sm text-muted">Aucune pièce analysée pour l'instant.</span>;
  return (
    <>
      <dl className="m-0 grid grid-cols-2 gap-3 rounded-xl border border-line bg-surface-2/60 p-4 font-mono text-xs sm:grid-cols-4">
        <Info k="Fichier" v={report.filename} />
        <Info k="Dimensions" v={`${report.width} × ${report.height}`} />
        <Info k="Méthodes consultées" v={report.results.length} />
        <Info k="Règle de décision" v="score ≥ seuil (Val-OK)" />
      </dl>
      {report.results.map((r) => <ResultCard key={r.method} result={r} method={byName[r.method]} />)}
    </>
  );
}

function Info({ k, v }) {
  return (
    <div className="flex min-w-0 flex-col gap-0.5">
      <dt className="text-muted">{k}</dt>
      <dd className="m-0 truncate text-ink" title={String(v)}>{v}</dd>
    </div>
  );
}

const STATE_DOT = { ok: "bg-ok", defective: "bg-defect", split: "bg-amber", undecided: "bg-graph" };
const STATE_LABEL = { ok: "normale", defective: "défectueuse", split: "partagé", undecided: "non tranchée" };

function HistoryTab({ history, currentId, onSelect }) {
  if (!history.length) {
    return <span className="text-sm text-muted">Aucune pièce inspectée pendant cette session. Rien n'est simulé.</span>;
  }
  return (
    <ul className="m-0 flex list-none flex-col gap-2 p-0">
      {history.map((h, i) => {
        const c = consensus(h.report.results);
        return (
          <li key={h.id}>
            <button type="button" onClick={() => onSelect(h.id)} aria-pressed={h.id === currentId}
                    className={"flex w-full cursor-pointer items-center gap-3 rounded-xl border p-2.5 text-left " +
                      (h.id === currentId ? "border-accent bg-accent-soft" : "border-line bg-surface-2/60 hover:border-accent")}>
              <img src={h.url} alt="" className="h-12 w-12 rounded-lg object-cover" />
              <span className="flex min-w-0 flex-1 flex-col">
                <span className="truncate text-sm font-semibold">#{String(history.length - i).padStart(2, "0")} · {h.report.filename}</span>
                <span className="font-mono text-xs text-muted">{h.at.toLocaleTimeString("fr-FR")}</span>
              </span>
              <span className="inline-flex items-center gap-1.5 text-xs">
                <span className={`h-2 w-2 rounded-full ${STATE_DOT[c.state]}`} />
                {STATE_LABEL[c.state]}
              </span>
            </button>
          </li>
        );
      })}
    </ul>
  );
}

// ---------------------------------------------------------------- frise d'étapes (état réel de la requête)

function Pipeline({ pending, current, error, onFile, nMethods }) {
  const failed = error && !error.rejected;
  const started = Boolean(pending || current);
  const steps = [
    { l1: "Chargement", l2: "de l'image", Icon: ImageIcon, state: started ? "done" : "todo" },
    { l1: "Extraction", l2: "des caractéristiques", Icon: AtomIcon, state: pending ? "active" : current ? "done" : "todo" },
    { l1: "Analyse par", l2: `les ${nMethods || "…"} méthode${nMethods > 1 ? "s" : ""}`, Icon: BarsIcon, state: pending ? "active" : failed ? "error" : current ? "done" : "todo" },
    { l1: "Décision finale", l2: "", Icon: CheckBold, state: !pending && current && !failed ? "final" : "todo" },
  ];
  const ring = {
    done: "bg-accent-strong/20 text-accent ring-accent/60",
    active: "bg-accent-strong text-white ring-accent animate-pulse",
    error: "bg-fault-soft text-fault ring-fault",
    final: "bg-ok/20 text-ok ring-ok/60",
    todo: "bg-surface-2 text-muted ring-line",
  };
  return (
    <section aria-label="Étapes de l'analyse" className="card flex flex-wrap items-center justify-between gap-5 rounded-2xl px-6 py-5">
      <ol className="m-0 flex list-none flex-wrap items-center gap-3 p-0">
        {steps.map((s, i) => (
          <li key={s.l1} className="flex items-center gap-3">
            {i > 0 && <span className="text-ink/60"><ChevronIcon /></span>}
            <span className="flex items-center gap-3.5 rounded-xl px-2 py-1">
              <span className={`grid h-14 w-14 place-items-center rounded-full ring-2 ${ring[s.state]}`}><s.Icon width={24} height={24} /></span>
              <span className={"flex flex-col text-[15px] leading-tight " + (s.state === "todo" ? "text-muted" : "text-ink")}>
                <span>{s.l1}</span>
                {s.l2 && <span>{s.l2}</span>}
              </span>
            </span>
          </li>
        ))}
      </ol>
      <label className={"inline-flex min-h-[56px] cursor-pointer items-center gap-3 rounded-full px-9 text-[16px] font-semibold focus-within:outline-2 focus-within:outline-accent " +
                     (pending ? "cursor-wait bg-surface-2 text-muted" : "nav-active text-white hover:brightness-110")}>
        <PlayIcon width={18} height={18} />
        {pending ? "Analyse en cours…" : "Nouvelle analyse"}
        <input type="file" accept="image/*" className="sr-only" disabled={Boolean(pending)}
               onChange={(e) => { onFile(e.target.files?.[0]); e.target.value = ""; }} />
      </label>
    </section>
  );
}
