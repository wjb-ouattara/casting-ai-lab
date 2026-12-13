import { useEffect, useState } from "react";
import { getComparison, getResultDetail } from "../api/client";
import { familyOf, methodLabel } from "../methods";
import AurocChart from "./charts/AurocChart";
import ConfusionMatrix from "./charts/ConfusionMatrix";
import ScoreHistogram from "./charts/ScoreHistogram";
import RocChart, { OperatingPoints } from "./charts/RocChart";
import { AlertIcon } from "./icons";

// Module B : comparaison des méthodes sur le test figé. Tout vient de results/ (metrics.json, paired_bootstrap.json),
// relu par l'API sans calcul. Rien n'est inventé : une valeur absente s'affiche « — ».

const num = (x, d = 3) => (x == null || Number.isNaN(x) ? "—" : x.toLocaleString("fr-FR", { minimumFractionDigits: d, maximumFractionDigits: d }));
const pct = (x, d = 1) => (x == null || Number.isNaN(x) ? "—" : `${(100 * x).toLocaleString("fr-FR", { minimumFractionDigits: d, maximumFractionDigits: d })} %`);
const ci = (c, f) => (c ? `${f(c[0])} – ${f(c[1])}` : null);
const signed = (x, isPct) => {
  if (x == null) return "—";
  const s = x > 0 ? "+" : x < 0 ? "−" : "±";
  const v = Math.abs(x);
  return isPct ? `${s}${(100 * v).toLocaleString("fr-FR", { minimumFractionDigits: 1, maximumFractionDigits: 1 })} pts` : `${s}${num(v)}`;
};

function useComparisonData(results, apiUp) {
  const [details, setDetails] = useState({});
  const [comparison, setComparison] = useState({ state: "loading" });
  const names = results.map((r) => r.method).join("|");

  useEffect(() => {
    if (!apiUp) return;
    let live = true;
    Promise.all(results.map((r) => getResultDetail(r.method).then((d) => [r.method, d]).catch(() => [r.method, null])))
      .then((pairs) => live && setDetails(Object.fromEntries(pairs)));
    getComparison()
      .then((c) => live && setComparison({ state: "ok", data: c }))
      .catch((e) => live && setComparison({ state: e.status === 404 ? "absent" : "error", message: e.message }));
    return () => { live = false; };
  }, [apiUp, names]); // eslint-disable-line react-hooks/exhaustive-deps

  return { details, comparison };
}

export default function ComparisonPage({ results, apiUp }) {
  const { details, comparison } = useComparisonData(results, apiUp);

  if (apiUp === false) return <Notice title="API injoignable">Les résultats sont lus par l'API dans <Code>results/</Code>.</Notice>;
  if (!results.length) {
    return (
      <Notice title="Aucune évaluation dans results/">
        Lancer l'évaluation d'une méthode (par exemple <Code>python -m casting_lab.methods.baseline_maha.fit</Code>) écrit
        ses résultats dans <Code>results/&lt;méthode&gt;/</Code>.
      </Notice>
    );
  }

  return (
    <div className="flex flex-col gap-6">
      <MetricsTable results={results} details={details} />
      <AurocBlock results={results} />
      <RocBlock results={results} details={details} />
      <PairedBlock comparison={comparison} />
      <MethodBlock results={results} details={details} />
    </div>
  );
}

// ① Tableau des métriques, une ligne par méthode évaluée.
function MetricsTable({ results, details }) {
  const any = Object.values(details).find(Boolean)?.metrics;
  const mainFpr = any?.main_fpr ?? 0.05;
  const key = `${mainFpr}`;
  const counts = any?.counts;

  return (
    <Block id="①" title="Métriques sur le test figé"
           caption={counts
             ? `Test v1 : ${counts.test_ok_images} pièces OK et ${counts.test_def_images} défectueuses (${pct(counts.test_def_images / (counts.test_ok_images + counts.test_def_images))} de défauts). Entre crochets : intervalle de confiance à 95 % (bootstrap par groupe de pièces).`
             : "Lecture des résultats…"}>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[880px] border-collapse text-left text-sm">
          <thead>
            <tr className="border-b border-line text-xs uppercase tracking-wider text-muted">
              <Th rowSpan={2}>Méthode</Th>
              <Th rowSpan={2} title="Défauts réels vus à l'entraînement">Défauts réels<br />à l'entraînement</Th>
              <Th colSpan={2} className="border-l border-line-soft">Sans seuil</Th>
              <Th colSpan={4} className="border-l border-line-soft">
                Au seuil de la plateforme ({pct(mainFpr, 0)} de fausses alarmes visées sur Val-OK)
              </Th>
              <Th rowSpan={2} className="border-l border-line-soft" title="Médiane, CPU, une image à la fois">Temps<br />(médiane)</Th>
            </tr>
            <tr className="border-b border-line text-xs uppercase tracking-wider text-muted">
              <Th className="border-l border-line-soft" title="Aire sous la courbe ROC : 0,5 = hasard, 1 = parfait">AUROC</Th>
              <Th title="Aire sous la courbe précision-rappel ; un score au hasard obtient la proportion de défauts">PR-AUC</Th>
              <Th className="border-l border-line-soft" title="Fixé sur les pièces saines de validation uniquement">Seuil</Th>
              <Th title="Part des défauts détectés sur le test">Rappel</Th>
              <Th title="Part des pièces saines du test signalées à tort. Visé : la valeur choisie sur Val-OK">Fausses alarmes<br />(test)</Th>
              <Th title="Part des pièces signalées qui sont vraiment défectueuses">Précision</Th>
            </tr>
          </thead>
          <tbody>
            {results.map((r) => {
              const m = details[r.method]?.metrics;
              const c = m?.ci95_group_bootstrap ?? {};
              const at = m?.at_threshold?.[key];
              const fam = familyOf(r.method);
              return (
                <tr key={r.method} className="border-b border-line-soft align-top last:border-0">
                  <td className="py-3 pr-4">
                    <div className="font-semibold">{methodLabel(r.method)}</div>
                    <div className="text-xs text-muted">{fam.detail}</div>
                    <div className="font-mono text-[11px] text-muted">{r.method}</div>
                  </td>
                  <td className="py-3 pr-4 tabular-nums">{fam.id === "resnet18" ? "k (voir module C)" : "0"}</td>
                  <Cell v={num(r.auroc)} c={ci(r.auroc_ci95, num)} strong border />
                  <Cell v={num(r.pr_auc)} c={ci(c.pr_auc, num)} />
                  <Cell v={m ? num(m.thresholds?.[key], 1) : "…"} c={at ? `Val-OK : ${pct(at.val_ok_fpr)}` : null} border />
                  <Cell v={at ? pct(at.recall_tpr) : "…"} c={ci(c[`recall_tpr@${key}`], pct)} />
                  <Cell v={at ? pct(at.fpr) : "…"} c={ci(c[`fpr@${key}`], pct)} />
                  <Cell v={at ? pct(at.precision) : "…"} c={at ? `${at.tp} VP · ${at.fp} FP` : null} />
                  <Cell v={r.latency_median_ms != null ? `${num(r.latency_median_ms, 0)} ms` : "—"} border />
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p className="m-0 mt-3 text-xs leading-relaxed text-muted">
        Score plus élevé = plus anormal. Le seuil n'est jamais choisi sur le test : il est fixé sur les pièces saines de
        validation (Val-OK). Peu de groupes de pièces indépendants côté OK : les intervalles, larges, sont la lecture honnête.
        Pour savoir si deux méthodes diffèrent vraiment, lire le bloc ④ (comparaison appariée), pas le chevauchement des
        intervalles de ce tableau.
      </p>
    </Block>
  );
}

// ② AUROC et intervalle de confiance, par méthode (valeurs de /api/results, ordre du tableau ①).
function AurocBlock({ results }) {
  return (
    <Block id="②" title="AUROC par méthode, avec intervalle de confiance à 95 %"
           caption="Point = AUROC observée sur le test ; trait = intervalle de confiance (bootstrap par groupe de pièces).">
      <AurocChart rows={results.map((r) => ({ method: r.method, auroc: r.auroc, ci: r.auroc_ci95 }))} />
      <p className="m-0 mt-3 text-xs leading-relaxed text-muted">
        Des intervalles qui se chevauchent ne prouvent pas que deux méthodes sont équivalentes, et des intervalles séparés
        ne sont pas le bon test non plus : la comparaison qui fait foi est le bloc ④, appariée sur les mêmes tirages.
      </p>
    </Block>
  );
}

// ③ Courbes ROC (curves.json) et points de fonctionnement réels (metrics.json).
function RocBlock({ results, details }) {
  const series = results
    .map((r) => {
      const d = details[r.method];
      if (!d?.curves?.roc) return null;
      const m = d.metrics;
      const at = m?.at_threshold?.[`${m.main_fpr}`];
      return { method: r.method, roc: d.curves.roc, op: at ? { fpr: at.fpr, tpr: at.recall_tpr } : null };
    })
    .filter(Boolean);
  const missing = results.filter((r) => details[r.method] && !details[r.method].curves?.roc).map((r) => r.method);
  const mainFpr = Object.values(details).find(Boolean)?.metrics?.main_fpr ?? 0.05;

  return (
    <Block id="③" title="Courbes ROC sur le test"
           caption="Chaque courbe parcourt tous les seuils possibles : à gauche, peu de fausses alarmes ; en haut, beaucoup de défauts détectés. Le coin en haut à gauche est l'idéal.">
      {!Object.keys(details).length && <p className="m-0 text-sm text-muted">Lecture…</p>}
      {series.length > 0 && (
        <div className="grid gap-6 lg:grid-cols-[minmax(0,640px)_minmax(240px,1fr)]">
          <RocChart series={series} />
          <OperatingPoints series={series} mainFpr={mainFpr} />
        </div>
      )}
      {missing.length > 0 && (
        <p className="m-0 mt-3 text-xs text-muted">
          Pas encore de courbe pour : {missing.map(methodLabel).join(", ")}. La générer avec <Code>python -m casting_lab.eval.curves</Code>.
        </p>
      )}
    </Block>
  );
}

// ④ Comparaisons appariées : différences B − A et leur intervalle (mêmes tirages pour toutes les méthodes).
const METRICS = [
  { k: "pr_auc", label: "PR-AUC", isPct: false, lowerBetter: false },
  { k: "recall", label: "Rappel", isPct: true, lowerBetter: false },
  { k: "fpr", label: "Fausses alarmes (test)", isPct: true, lowerBetter: true },
];

function verdict(c, lowerBetter, a, b) {
  const bBetter = lowerBetter ? c[1] < 0 : c[0] > 0;
  const aBetter = lowerBetter ? c[0] > 0 : c[1] < 0;
  if (bBetter) return { text: `${methodLabel(b)} meilleure`, sig: true };
  if (aBetter) return { text: `${methodLabel(a)} meilleure`, sig: true };
  return { text: "non concluant", sig: false };
}

function PairedBlock({ comparison }) {
  if (comparison.state === "loading") return <Block id="④" title="Comparaisons appariées"><p className="m-0 text-sm text-muted">Lecture…</p></Block>;
  if (comparison.state !== "ok") {
    return (
      <Block id="④" title="Comparaisons appariées">
        <p className="m-0 text-sm text-muted">
          {comparison.state === "absent"
            ? <>Aucune comparaison calculée. La lancer avec <Code>python -m casting_lab.eval.compare</Code> (depuis <Code>backend/</Code>).</>
            : `Comparaison illisible : ${comparison.message}`}
        </p>
      </Block>
    );
  }
  const d = comparison.data;
  const level = pct(d.ci_level_per_pair, 1);
  const auroc = d.pairs.map((p) => p.metrics.auroc);
  const span = Math.max(0.05, ...auroc.flatMap((r) => r.ci.map(Math.abs)));

  return (
    <Block id="④" title="Comparaisons appariées : différence d'AUROC (B − A)"
           caption={`Bootstrap apparié par groupe de pièces (${d.n_boot} tirages, mêmes tirages pour toutes les méthodes). Intervalles à ${level} : correction de Bonferroni sur ${d.n_pairs} paires (niveau global ${pct(1 - d.alpha_global, 0)}).`}>
      {d.stale && (
        <div role="status" className="mb-4 flex gap-2.5 rounded-lg border border-fault/50 bg-fault-soft px-3.5 py-2.5 text-sm text-fault-ink">
          <AlertIcon className="mt-0.5 shrink-0" />
          <div>
            <strong>Comparaison à recalculer</strong> : elle ne correspond plus aux résultats actuels.
            <ul className="m-0 mt-1 pl-5">{d.stale_reasons.map((r) => <li key={r}>{r}</li>)}</ul>
            Relancer <Code>python -m casting_lab.eval.compare</Code>.
          </div>
        </div>
      )}

      <div role="table" aria-label="Différences d'AUROC entre paires de méthodes" className="flex flex-col">
        <div role="row" className="grid grid-cols-[minmax(220px,1.2fr)_minmax(260px,2fr)_210px] gap-4 border-b border-line pb-2 text-xs uppercase tracking-wider text-muted">
          <span role="columnheader">B − A</span>
          <span role="columnheader" className="relative">
            <span className="absolute left-0">← A meilleure</span>
            <span className="absolute left-1/2 -translate-x-1/2">0</span>
            <span className="absolute right-0">B meilleure →</span>
            &nbsp;
          </span>
          <span role="columnheader">Verdict</span>
        </div>
        {d.pairs.map((p) => {
          const r = p.metrics.auroc;
          const v = verdict(r.ci, false, p.a, p.b);
          const X = (x) => `${50 + (50 * x) / span}%`;
          return (
            <div role="row" key={`${p.a}|${p.b}`}
                 title={`${methodLabel(p.b)} − ${methodLabel(p.a)} : ΔAUROC ${signed(r.observed)}, IC ${level} [${signed(r.ci[0])} ; ${signed(r.ci[1])}], B > A dans ${pct(r.share_b_greater)} des tirages`}
                 className="grid grid-cols-[minmax(220px,1.2fr)_minmax(260px,2fr)_210px] items-center gap-4 border-b border-line-soft py-3 last:border-0 hover:bg-surface-2/60">
              <span role="cell" className="text-sm">
                <span className="font-semibold">{methodLabel(p.b)}</span>
                <span className="text-muted"> − {methodLabel(p.a)}</span>
                <span className="block font-mono text-xs tabular-nums">
                  {signed(r.observed)} <span className="text-muted">[{signed(r.ci[0])} ; {signed(r.ci[1])}]</span>
                </span>
              </span>
              <span role="cell" className="relative h-8">
                <svg className="absolute inset-0 h-full w-full overflow-visible" aria-hidden="true">
                  <line x1="50%" x2="50%" y1="0" y2="100%" stroke="var(--graph)" strokeDasharray="3 3" />
                  <line x1={X(r.ci[0])} x2={X(r.ci[1])} y1="50%" y2="50%" stroke="var(--ink)" strokeWidth="2" strokeLinecap="round" />
                  <line x1={X(r.ci[0])} x2={X(r.ci[0])} y1="30%" y2="70%" stroke="var(--ink)" strokeWidth="2" />
                  <line x1={X(r.ci[1])} x2={X(r.ci[1])} y1="30%" y2="70%" stroke="var(--ink)" strokeWidth="2" />
                  <circle cx={X(r.observed)} cy="50%" r="5" fill="var(--accent)" stroke="var(--surface)" strokeWidth="2" />
                </svg>
              </span>
              <span role="cell" className={`text-sm ${v.sig ? "font-semibold" : "text-muted"}`}>
                {v.text}
                <span className="block text-xs font-normal text-muted">{v.sig ? "significatif" : "l'intervalle contient 0"}</span>
              </span>
            </div>
          );
        })}
      </div>
      <p className="m-0 mt-2 text-xs text-muted">
        Axe : ΔAUROC de −{num(span, 2)} à +{num(span, 2)}. Point = différence observée ; trait = intervalle. Non concluant
        ne veut pas dire « égales » : l'écart n'est simplement pas établi avec ces données.
      </p>

      <h3 className="m-0 mt-6 text-sm font-semibold">Métriques secondaires (au seuil de la plateforme : {pct(d.platform_fpr, 0)} visé sur Val-OK)</h3>
      <div className="mt-2 overflow-x-auto">
        <table className="w-full min-w-[720px] border-collapse text-left text-sm">
          <thead>
            <tr className="border-b border-line text-xs uppercase tracking-wider text-muted">
              <Th>B − A</Th>
              {METRICS.map((m) => <Th key={m.k} className="border-l border-line-soft">{m.label}</Th>)}
            </tr>
          </thead>
          <tbody>
            {d.pairs.map((p) => (
              <tr key={`${p.a}|${p.b}`} className="border-b border-line-soft align-top last:border-0">
                <td className="py-2.5 pr-4"><span className="font-semibold">{methodLabel(p.b)}</span><span className="text-muted"> − {methodLabel(p.a)}</span></td>
                {METRICS.map((m) => {
                  const r = p.metrics[m.k];
                  const v = verdict(r.ci, m.lowerBetter, p.a, p.b);
                  return (
                    <td key={m.k} className="border-l border-line-soft py-2.5 pl-3 pr-3">
                      <span className="font-mono tabular-nums">{signed(r.observed, m.isPct)}</span>
                      <span className="block font-mono text-xs text-muted">[{signed(r.ci[0], m.isPct)} ; {signed(r.ci[1], m.isPct)}]</span>
                      <span className={`block text-xs ${v.sig ? "font-semibold" : "text-muted"}`}>{v.text}</span>
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="m-0 mt-2 text-xs text-muted">
        Fausses alarmes : une différence négative signifie que B en fait moins. Les métriques au seuil ont des intervalles
        plus larges que l'AUROC, car le seuil est réestimé sur Val-OK à chaque tirage.
      </p>
    </Block>
  );
}

// ⑤ Une méthode à la fois : distribution des scores et matrice de confusion, au même seuil (fixé sur Val-OK).
function MethodBlock({ results, details }) {
  const [chosen, setChosen] = useState(null);
  const [fpr, setFpr] = useState(null);
  const method = chosen && results.some((r) => r.method === chosen) ? chosen : results[0]?.method;
  const d = details[method];
  const m = d?.metrics;
  const fprs = m ? Object.keys(m.thresholds).sort((a, b) => b - a) : [];
  const key = fpr && fprs.includes(fpr) ? fpr : m ? `${m.main_fpr}` : null;
  const at = m?.at_threshold?.[key];
  const isMain = m && Number(key) === m.main_fpr;

  return (
    <Block id="⑤" title="Par méthode : distribution des scores et matrice de confusion"
           caption="Couleur = vraie classe de la pièce. La décision dépend seulement du côté du seuil où tombe le score.">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div role="tablist" aria-label="Méthode" className="flex flex-wrap gap-1.5">
          {results.map((r) => (
            <button key={r.method} type="button" role="tab" aria-selected={r.method === method} onClick={() => setChosen(r.method)}
                    className={`min-h-9 cursor-pointer rounded-lg border px-3 text-sm font-semibold ${r.method === method ? "border-accent bg-accent-soft text-accent" : "border-line text-muted hover:text-ink"}`}>
              {methodLabel(r.method)}
            </button>
          ))}
        </div>
        {fprs.length > 0 && (
          <div role="group" aria-label="Seuil" className="flex items-center gap-2 text-xs">
            <span className="text-muted">Seuil fixé sur Val-OK pour viser :</span>
            <div className="flex rounded-lg border border-line p-0.5">
              {fprs.map((f) => (
                <button key={f} type="button" aria-pressed={f === key} onClick={() => setFpr(f)}
                        className={`min-h-8 cursor-pointer rounded-md px-3 font-semibold ${f === key ? "bg-accent-soft text-accent" : "text-muted hover:text-ink"}`}>
                  {pct(Number(f), 0)} de fausses alarmes{Number(f) === m.main_fpr ? " (plateforme)" : ""}
                </button>
              ))}
            </div>
          </div>
        )}
      </div>

      {!d && <p className="m-0 text-sm text-muted">Lecture…</p>}
      {d && m && at && (
        <div className="grid gap-6 xl:grid-cols-[minmax(0,1.5fr)_minmax(380px,1fr)]">
          <div className="flex flex-col gap-2">
            {d.curves?.histograms
              ? <ScoreHistogram hist={d.curves.histograms} threshold={m.thresholds[key]}
                                thresholdLabel={`seuil ${num(m.thresholds[key], 1)}${isMain ? " (plateforme)" : ""}`} />
              : <p className="m-0 text-sm text-muted">Pas d'histogramme pour cette méthode : lancer <Code>python -m casting_lab.eval.curves</Code>.</p>}
            <p className="m-0 text-xs leading-relaxed text-muted">
              Le seuil tombe à l'intérieur d'un intervalle de l'histogramme : les nombres exacts sont dans la matrice.
              Sur Val-OK, {pct(at.val_ok_fpr)} des pièces dépassent ce seuil (visé : {pct(Number(key), 0)}).
            </p>
          </div>
          <ConfusionMatrix at={at} />
        </div>
      )}
    </Block>
  );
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

function Cell({ v, c, strong, border }) {
  return (
    <td className={`py-3 pr-3 ${border ? "border-l border-line-soft pl-3" : ""}`}>
      <span className={`font-mono tabular-nums ${strong ? "text-[15px] font-semibold" : ""}`}>{v}</span>
      {c && <span className="block font-mono text-xs text-muted">{c}</span>}
    </td>
  );
}

function Code({ children }) {
  return <code className="font-mono text-[0.92em] text-ink">{children}</code>;
}

function Notice({ title, children }) {
  return (
    <section className="card rounded-2xl p-6">
      <h2 className="m-0 text-base font-semibold">{title}</h2>
      <p className="m-0 mt-2 text-sm text-muted">{children}</p>
    </section>
  );
}
