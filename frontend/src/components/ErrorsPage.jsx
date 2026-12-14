import { useEffect, useMemo, useState } from "react";
import { getErrors, simulationImageUrl } from "../api/client";
import { methodLabel, seriesOf } from "../methods";
import { AlertIcon, CheckIcon } from "./icons";

// Module D : analyse d'erreurs croisée. Tout vient de results/errors-v1/errors.json (casting_lab.eval.errors),
// relu par l'API sans calcul. Les seuils sont ceux de metrics.json, fixés sur Val-OK : jamais sur le test.

const PAGE = 24;
const fr = (x) => x.toLocaleString("fr-FR");
const pct = (x, d = 0) => `${(100 * x).toLocaleString("fr-FR", { minimumFractionDigits: d, maximumFractionDigits: d })} %`;
const plural = (n, w) => `${fr(n)} ${w}${n > 1 ? "s" : ""}`;
const KIND = {
  ok: { short: "Fausses alarmes", long: "pièces saines signalées défectueuses", tag: "FP", truth: "Vraie : saine" },
  def: { short: "Défauts manqués", long: "pièces défectueuses jugées saines", tag: "FN", truth: "Vraie : défectueuse" },
};

function useErrors(apiUp) {
  const [state, setState] = useState({ state: "loading" });
  useEffect(() => {
    if (!apiUp) return;
    let live = true;
    getErrors()
      .then((d) => live && setState({ state: "ok", data: d }))
      .catch((e) => live && setState({ state: e.status === 404 ? "absent" : "error", message: e.message }));
    return () => { live = false; };
  }, [apiUp]);
  return state;
}

export default function ErrorsPage({ apiUp }) {
  const res = useErrors(apiUp);
  const [fpr, setFpr] = useState(null);
  const [filter, setFilter] = useState({ label: "def", wrong: null }); // wrong : profil exact, ou null = tous

  if (apiUp === false) return <Notice title="API injoignable">L'analyse est lue par l'API dans <Code>results/errors-v1/</Code>.</Notice>;
  if (res.state === "loading") return <Notice title="Lecture de l'analyse d'erreurs…" />;
  if (res.state === "absent") {
    return (
      <Notice title="Aucune analyse d'erreurs calculée">
        La lancer depuis <Code>backend/</Code> avec <Code>python -m casting_lab.eval.errors</Code> : elle relit les scores
        de <Code>results/</Code>, sans réentraîner aucun modèle.
      </Notice>
    );
  }
  if (res.state === "error") return <Notice title="Analyse illisible">{res.message}</Notice>;

  const d = res.data;
  const key = fpr && d.fprs.includes(fpr) ? fpr : d.main_fpr != null && d.fprs.includes(`${d.main_fpr}`) ? `${d.main_fpr}` : d.fprs[0];
  const b = d.by_threshold[key];
  const pick = (label, wrong) => {
    setFilter({ label, wrong });
    document.getElementById("galerie")?.scrollIntoView({ behavior: "smooth", block: "start" });
  };

  return (
    <div className="flex flex-col gap-6">
      {d.stale && (
        <div role="status" className="flex gap-2.5 rounded-xl border border-fault/50 bg-fault-soft px-4 py-3 text-sm text-fault-ink">
          <AlertIcon className="mt-0.5 shrink-0" />
          <div>
            <strong>Analyse à recalculer</strong> : elle ne correspond plus aux résultats actuels.
            <ul className="m-0 mt-1 pl-5">{d.stale_reasons.map((r) => <li key={r}>{r}</li>)}</ul>
            Relancer <Code>python -m casting_lab.eval.errors</Code>.
          </div>
        </div>
      )}

      <div className="card flex flex-wrap items-center justify-between gap-3 rounded-2xl px-5 py-3">
        <p className="m-0 text-sm text-muted">
          Test v1 : {plural(d.counts.test_ok.images, "image")} saines ({plural(d.counts.test_ok.groups, "pièce")}) et{" "}
          {plural(d.counts.test_def.images, "image")} défectueuses ({plural(d.counts.test_def.groups, "pièce")}).
        </p>
        <div role="group" aria-label="Seuil" className="flex items-center gap-2 text-xs">
          <span className="text-muted">Seuil fixé sur Val-OK pour viser :</span>
          <div className="flex rounded-lg border border-line p-0.5">
            {d.fprs.map((f) => (
              <button key={f} type="button" aria-pressed={f === key} onClick={() => setFpr(f)}
                      className={`min-h-8 cursor-pointer rounded-md px-3 font-semibold ${f === key ? "bg-accent-soft text-accent" : "text-muted hover:text-ink"}`}>
                {pct(Number(f))} de fausses alarmes{Number(f) === d.main_fpr ? " (plateforme)" : ""}
              </button>
            ))}
          </div>
        </div>
      </div>

      <CountsBlock d={d} b={b} />
      <PatternsBlock d={d} b={b} filter={filter} onPick={pick} />
      <GalleryBlock d={d} fprKey={key} filter={filter} setFilter={setFilter} />
    </div>
  );
}

// ① Erreurs de chaque méthode, en images et en pièces.
function CountsBlock({ d, b }) {
  const rows = d.methods.map((m) => ({ m, ...b.per_method[m] }));
  const bar = (n, total, kind) => (
    <div className="flex items-center gap-2">
      <span className="relative h-2 w-28 shrink-0 overflow-hidden rounded-full bg-surface-2" aria-hidden="true">
        <span className={`absolute inset-y-0 left-0 rounded-full ${kind === "ok" ? "bg-fault" : "bg-defect"}`}
              style={{ width: `${(100 * n) / total}%` }} />
      </span>
      <span className="font-mono text-xs tabular-nums text-muted">{pct(n / total, 1)}</span>
    </div>
  );

  return (
    <Block id="①" title="Erreurs de chaque méthode"
           caption="Une erreur se compte en images et en pièces : les images d'une même pièce sont des augmentations les unes des autres, donc plusieurs images fausses peuvent n'être qu'une seule pièce mal jugée.">
      <div className="overflow-x-auto">
        <table className="w-full min-w-[760px] border-collapse text-left text-sm">
          <thead>
            <tr className="border-b border-line text-xs uppercase tracking-wider text-muted">
              <Th>Méthode</Th>
              <Th className="border-l border-line-soft" title="Pièces saines signalées défectueuses">Fausses alarmes (FP)</Th>
              <Th title="Part des images saines du test">Part des saines</Th>
              <Th className="border-l border-line-soft" title="Pièces défectueuses jugées saines">Défauts manqués (FN)</Th>
              <Th title="Part des images défectueuses du test">Part des défectueuses</Th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.m} className="border-b border-line-soft last:border-0">
                <td className="py-3 pr-4"><MethodName m={r.m} /></td>
                <td className="border-l border-line-soft py-3 pl-3 pr-3">
                  <span className="font-mono text-[15px] font-semibold tabular-nums">{fr(r.fp.images)}</span>
                  <span className="text-xs text-muted"> images · {plural(r.fp.groups, "pièce")}</span>
                </td>
                <td className="py-3 pr-3">{bar(r.fp.images, d.counts.test_ok.images, "ok")}</td>
                <td className="border-l border-line-soft py-3 pl-3 pr-3">
                  <span className="font-mono text-[15px] font-semibold tabular-nums">{fr(r.fn.images)}</span>
                  <span className="text-xs text-muted"> images · {plural(r.fn.groups, "pièce")}</span>
                </td>
                <td className="py-3 pr-3">{bar(r.fn.images, d.counts.test_def.images, "def")}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="m-0 mt-3 text-xs leading-relaxed text-muted">
        Les comptes en images sont ceux de la matrice de confusion du module B. Le compte en pièces dit sur combien de
        pièces distinctes portent ces erreurs : c'est l'ordre de grandeur réel de ce qui a été vu.
      </p>
    </Block>
  );
}

// ② Profils d'erreur : quelles méthodes se trompent ensemble, pour chaque vraie classe.
function PatternsBlock({ d, b, filter, onPick }) {
  const n = d.methods.length;
  const total = { ok: d.counts.test_ok.images, def: d.counts.test_def.images };

  const panel = (label) => {
    const rows = b.patterns.filter((p) => p.label === label && p.wrong.length > 0 && p.images > 0)
      .sort((x, y) => y.wrong.length - x.wrong.length || y.images - x.images);
    const max = Math.max(1, ...rows.map((r) => r.images));
    const errors = rows.reduce((s, r) => s + r.images, 0);
    return (
      <div className="flex flex-col gap-2">
        <h3 className="m-0 flex items-baseline justify-between gap-3 text-sm font-semibold">
          <span>{KIND[label].short} <span className="font-normal text-muted">({KIND[label].long})</span></span>
          <span className="font-mono text-xs font-normal text-muted">{plural(errors, "image")} sur {fr(total[label])}</span>
        </h3>
        <div role="table" aria-label={`Profils : ${KIND[label].short}`} className="flex flex-col">
          <div role="row" className="grid items-end gap-3 border-b border-line pb-1.5 text-[11px] uppercase tracking-wider text-muted"
               style={{ gridTemplateColumns: `repeat(${n}, 22px) 1fr 150px` }}>
            {d.methods.map((m) => (
              <span role="columnheader" key={m} title={methodLabel(m)} className="flex justify-center">
                <span className="h-2.5 w-2.5 rounded-full" style={{ background: seriesOf(m).color }} />
              </span>
            ))}
            <span role="columnheader">Images</span>
            <span role="columnheader" />
          </div>
          {rows.length === 0 && <p className="m-0 py-3 text-sm text-muted">Aucune erreur à ce seuil.</p>}
          {rows.map((r) => {
            const all = r.wrong.length === n;
            const active = filter.label === label && sameSet(filter.wrong, r.wrong);
            return (
              <button key={r.wrong.join("|")} type="button" role="row" onClick={() => onPick(label, r.wrong)}
                      aria-pressed={active}
                      title={`Se trompent : ${r.wrong.map(methodLabel).join(", ")}. Afficher ces cas dans la galerie.`}
                      className={`grid cursor-pointer items-center gap-3 border-b border-line-soft py-2 text-left last:border-0 hover:bg-surface-2/60 ${active ? "bg-accent-soft/60" : ""}`}
                      style={{ gridTemplateColumns: `repeat(${n}, 22px) 1fr 150px` }}>
                {d.methods.map((m) => (
                  <span role="cell" key={m} className="flex justify-center">
                    {r.wrong.includes(m)
                      ? <span className="h-3.5 w-3.5 rounded-full ring-2 ring-surface" style={{ background: seriesOf(m).color }} />
                      : <span className="h-1.5 w-1.5 rounded-full bg-line" />}
                  </span>
                ))}
                <span role="cell" className="flex items-center gap-2">
                  <span className={`h-3 rounded-sm ${label === "ok" ? "bg-fault" : "bg-defect"} ${all ? "" : "opacity-60"}`}
                        style={{ width: `${Math.max(2, (100 * r.images) / max)}%` }} />
                  <span className="font-mono text-xs tabular-nums">{fr(r.images)}</span>
                </span>
                <span role="cell" className="text-xs text-muted">
                  {plural(r.groups, "pièce")}
                  {all && <span className="block font-semibold text-ink">toutes les méthodes</span>}
                  {r.wrong.length === 1 && <span className="block">seule {methodLabel(r.wrong[0])}</span>}
                </span>
              </button>
            );
          })}
        </div>
      </div>
    );
  };

  return (
    <Block id="②" title="Qui se trompe avec qui ?"
           caption="Chaque ligne est un profil : les points pleins sont les méthodes qui se trompent sur ces images, et seulement elles. Cliquer sur une ligne pour voir ces cas dans la galerie.">
      <div className="grid gap-8 xl:grid-cols-2">
        {panel("def")}
        {panel("ok")}
      </div>
      <div className="mt-4 grid gap-3 sm:grid-cols-3">
        <Stat value={b.all_right.images} label="images bien jugées par toutes les méthodes" />
        <Stat value={b.disagreement.images} label={`images où les méthodes sont en désaccord (${plural(b.disagreement.groups, "pièce")})`} />
        <Stat value={b.all_wrong.def.images + b.all_wrong.ok.images} strong
              label={`images mal jugées par toutes (${plural(b.all_wrong.def.groups, "pièce")} défectueuse${b.all_wrong.def.groups > 1 ? "s" : ""} manquée${b.all_wrong.def.groups > 1 ? "s" : ""}, ${plural(b.all_wrong.ok.groups, "pièce")} saine${b.all_wrong.ok.groups > 1 ? "s" : ""} signalée${b.all_wrong.ok.groups > 1 ? "s" : ""})`} />
      </div>
      <p className="m-0 mt-3 text-xs leading-relaxed text-muted">
        Une erreur commise par une seule méthode montre une faiblesse de cette méthode ; une erreur commise par toutes
        montre une pièce réellement difficile, ou une étiquette discutable : ce sont les premières photos à regarder.
      </p>
    </Block>
  );
}

// ③ Galerie : les vraies photos du test, filtrées par classe et par profil.
function GalleryBlock({ d, fprKey, filter, setFilter }) {
  const [onePerPiece, setOnePerPiece] = useState(true);
  const [shown, setShown] = useState(PAGE);
  const [selected, setSelected] = useState(null);

  const cases = useMemo(() => {
    let c = d.cases.filter((x) => x.label === filter.label && x.wrong[fprKey].length > 0);
    if (filter.wrong) c = c.filter((x) => sameSet(x.wrong[fprKey], filter.wrong));
    // Les plus nettes d'abord : erreurs partagées par le plus de méthodes, puis les plus éloignées du seuil.
    const far = (x) => {
      const r = Object.values(x.val_ok_rank);
      return x.label === "def" ? -Math.max(...r) : Math.min(...r);
    };
    c = [...c].sort((x, y) => y.wrong[fprKey].length - x.wrong[fprKey].length || far(y) - far(x));
    if (onePerPiece) {
      const seen = new Set();
      c = c.filter((x) => (seen.has(x.group_id) ? false : seen.add(x.group_id)));
    }
    return c;
  }, [d, fprKey, filter, onePerPiece]);

  useEffect(() => { setShown(PAGE); setSelected(null); }, [fprKey, filter, onePerPiece]);
  const current = cases.find((c) => c.path === selected) ?? null;
  const threshRank = 1 - Number(fprKey);

  return (
    <section id="galerie" className="scroll-mt-24">
      <Block id="③" title="Galerie des cas"
             caption={`Vraies photos du test. Pour comparer des méthodes dont les scores n'ont pas la même échelle, chaque score est situé parmi les pièces saines de validation : « 97 % » veut dire plus anormal que 97 % d'entre elles. Le seuil est vers ${pct(threshRank)}.`}>
        <div className="mb-4 flex flex-wrap items-center gap-x-5 gap-y-3">
          <div role="tablist" aria-label="Type d'erreur" className="flex gap-1.5">
            {["def", "ok"].map((l) => (
              <button key={l} type="button" role="tab" aria-selected={filter.label === l}
                      onClick={() => setFilter({ label: l, wrong: null })}
                      className={`min-h-9 cursor-pointer rounded-lg border px-3 text-sm font-semibold ${filter.label === l ? "border-accent bg-accent-soft text-accent" : "border-line text-muted hover:text-ink"}`}>
                {KIND[l].short} ({KIND[l].tag})
              </button>
            ))}
          </div>
          {filter.wrong && (
            <span className="inline-flex items-center gap-2 rounded-lg border border-line px-2.5 py-1 text-xs">
              Profil : se trompent seulement {filter.wrong.map(methodLabel).join(", ")}
              <button type="button" onClick={() => setFilter({ ...filter, wrong: null })}
                      className="cursor-pointer font-semibold text-accent hover:underline">Retirer</button>
            </span>
          )}
          <label className="inline-flex cursor-pointer items-center gap-2 text-sm">
            <input type="checkbox" checked={onePerPiece} onChange={(e) => setOnePerPiece(e.target.checked)} className="h-4 w-4 accent-[var(--accent)]" />
            Une seule image par pièce
          </label>
          <span className="ml-auto font-mono text-xs text-muted">{plural(cases.length, onePerPiece ? "pièce" : "image")}</span>
        </div>

        {!d.images_available && (
          <p className="m-0 mb-3 text-xs text-muted">
            Photos indisponibles : le dataset n'est pas dans <Code>data/raw/</Code>. Les scores restent affichés.
          </p>
        )}
        {cases.length === 0 && <p className="m-0 text-sm text-muted">Aucun cas pour ce filtre à ce seuil.</p>}

        <div className={`grid gap-6 ${current ? "lg:grid-cols-[minmax(0,1fr)_380px]" : ""}`}>
          <div className="grid content-start gap-3 [grid-template-columns:repeat(auto-fill,minmax(168px,1fr))]">
            {cases.slice(0, shown).map((c) => (
              <CaseCard key={c.path} c={c} d={d} fprKey={fprKey} active={c.path === selected}
                        onClick={() => setSelected(c.path === selected ? null : c.path)} />
            ))}
          </div>
          {current && <CaseDetail c={current} d={d} fprKey={fprKey} threshRank={threshRank} onClose={() => setSelected(null)} />}
        </div>

        {shown < cases.length && (
          <div className="mt-4 flex justify-center">
            <button type="button" onClick={() => setShown((s) => s + PAGE)}
                    className="min-h-10 cursor-pointer rounded-lg border border-line px-4 text-sm font-semibold hover:border-accent hover:text-accent">
              Afficher plus ({fr(cases.length - shown)} restant{cases.length - shown > 1 ? "s" : ""})
            </button>
          </div>
        )}
      </Block>
    </section>
  );
}

function Photo({ c, className = "" }) {
  if (c.sample_id == null) {
    return <div className={`blueprint grid place-items-center font-mono text-[11px] text-muted ${className}`}>photo indisponible</div>;
  }
  return <img src={simulationImageUrl(c.sample_id)} alt={`Pièce ${c.group_id}, ${c.path.split("/").pop()}`} loading="lazy"
              className={`bg-surface-2 object-cover ${className}`} />;
}

function CaseCard({ c, d, fprKey, active, onClick }) {
  const wrong = c.wrong[fprKey];
  return (
    <button type="button" onClick={onClick} aria-pressed={active}
            className={`flex cursor-pointer flex-col overflow-hidden rounded-xl border bg-surface text-left transition-colors ${active ? "border-accent ring-2 ring-accent/40" : "border-line hover:border-accent/60"}`}>
      <div className="relative">
        <Photo c={c} className="aspect-square w-full" />
        <span className={`absolute left-2 top-2 rounded-md px-1.5 py-0.5 font-mono text-[11px] font-bold ${c.label === "def" ? "bg-defect text-on-defect" : "bg-ok-soft text-ok ring-1 ring-ok"}`}>
          {c.label === "def" ? "DÉFECTUEUSE" : "SAINE"}
        </span>
        {wrong.length === d.methods.length && (
          <span className="absolute bottom-2 left-2 rounded-md bg-surface/90 px-1.5 py-0.5 text-[11px] font-semibold">toutes se trompent</span>
        )}
      </div>
      <div className="flex flex-col gap-1 px-2.5 py-2">
        <span className="font-mono text-[11px] text-muted">pièce {c.group_id} · {c.collection}×{c.collection}</span>
        <div className="flex gap-1.5">
          {d.methods.map((m) => (
            <span key={m} title={`${methodLabel(m)} : ${wrong.includes(m) ? "se trompe" : "juste"} (${pct(c.val_ok_rank[m])} des Val-OK en dessous)`}
                  className={`h-2 flex-1 rounded-full ${wrong.includes(m) ? "" : "opacity-25"}`} style={{ background: seriesOf(m).color }} />
          ))}
        </div>
      </div>
    </button>
  );
}

function CaseDetail({ c, d, fprKey, threshRank, onClose }) {
  const wrong = c.wrong[fprKey];
  return (
    <aside className="flex flex-col gap-4 self-start rounded-xl border border-line bg-surface-2/40 p-4 lg:sticky lg:top-24" aria-label="Détail du cas">
      <div className="flex items-start justify-between gap-3">
        <div>
          <div className="text-sm font-semibold">{KIND[c.label].truth}</div>
          <div className="font-mono text-[11px] text-muted break-all">{c.path.split("/").pop()} · pièce {c.group_id}</div>
        </div>
        <button type="button" onClick={onClose} aria-label="Fermer le détail"
                className="grid h-8 w-8 cursor-pointer place-items-center rounded-lg border border-line text-muted hover:text-ink">×</button>
      </div>
      <Photo c={c} className="aspect-square w-full rounded-lg" />
      <div className="flex flex-col gap-3">
        {d.methods.map((m) => {
          const r = c.val_ok_rank[m];
          const bad = wrong.includes(m);
          const said = (c.label === "def") === bad ? "saine" : "défectueuse";
          return (
            <div key={m} className="flex flex-col gap-1">
              <div className="flex items-baseline justify-between gap-2 text-sm">
                <MethodName m={m} compact />
                <span className={`inline-flex items-center gap-1 text-xs font-semibold ${bad ? "text-defect" : "text-ok"}`}>
                  {bad ? <AlertIcon width={13} height={13} /> : <CheckIcon width={13} height={13} />}
                  dit « {said} »{bad ? " : erreur" : ""}
                </span>
              </div>
              <div className="relative h-2 rounded-full bg-surface-2" aria-hidden="true">
                <span className="absolute inset-y-0 left-0 rounded-full" style={{ width: `${100 * r}%`, background: seriesOf(m).color, opacity: 0.85 }} />
                <span className="absolute -inset-y-1 w-0.5 bg-ink" style={{ left: `${100 * threshRank}%` }} />
              </div>
              <div className="flex justify-between font-mono text-[11px] tabular-nums text-muted">
                <span>score {c.scores[m].toLocaleString("fr-FR", { maximumFractionDigits: 1 })} · seuil {d.thresholds[m][fprKey].toLocaleString("fr-FR", { maximumFractionDigits: 1 })}</span>
                <span>{pct(r)} des Val-OK en dessous</span>
              </div>
            </div>
          );
        })}
      </div>
      <p className="m-0 text-xs leading-relaxed text-muted">
        Trait vertical : position approximative du seuil sur l'échelle Val-OK. La décision exacte compare le score brut
        au seuil brut, tous deux affichés.
      </p>
    </aside>
  );
}

function MethodName({ m, compact }) {
  return (
    <span className="inline-flex items-center gap-2">
      <span className="h-2.5 w-2.5 shrink-0 rounded-full" style={{ background: seriesOf(m).color }} />
      <span>
        <span className="font-semibold">{methodLabel(m)}</span>
        {!compact && <span className="block font-mono text-[11px] text-muted">{m}</span>}
      </span>
    </span>
  );
}

function Stat({ value, label, strong }) {
  return (
    <div className={`rounded-xl border px-4 py-3 ${strong ? "border-ink/40 bg-surface-2" : "border-line-soft"}`}>
      <div className="font-mono text-2xl font-semibold tabular-nums">{fr(value)}</div>
      <div className="text-xs text-muted">{label}</div>
    </div>
  );
}

function sameSet(a, b) {
  return !!a && !!b && a.length === b.length && a.every((x) => b.includes(x));
}

function Block({ id, title, caption, children }) {
  return (
    <section className="card rounded-2xl p-5">
      <div className="mb-4 flex items-baseline gap-3">
        <span aria-hidden="true" className="text-xl leading-none text-accent">{id}</span>
        <div>
          <h2 className="m-0 text-base font-semibold">{title}</h2>
          {caption && <p className="m-0 mt-1 text-xs leading-relaxed text-muted">{caption}</p>}
        </div>
      </div>
      {children}
    </section>
  );
}

function Th({ children, className = "", ...rest }) {
  return <th scope="col" className={`py-2 pr-3 font-semibold ${className} ${className.includes("border-l") ? "pl-3" : ""}`} {...rest}>{children}</th>;
}

function Code({ children }) {
  return <code className="font-mono text-[0.92em] text-ink">{children}</code>;
}

function Notice({ title, children }) {
  return (
    <section className="card rounded-2xl p-6">
      <h2 className="m-0 text-base font-semibold">{title}</h2>
      {children && <p className="m-0 mt-2 text-sm text-muted">{children}</p>}
    </section>
  );
}
