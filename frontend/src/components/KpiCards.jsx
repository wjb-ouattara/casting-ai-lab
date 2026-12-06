import { familyOf } from "../methods";
import { CubeIcon, DatabaseIcon, ShieldCheckIcon, TimerIcon } from "./icons";
import Spark from "./Spark";

const pct = (x) => `${(100 * x).toLocaleString("fr-FR", { maximumFractionDigits: 1 })} %`;

function median(xs) {
  const s = [...xs].sort((a, b) => a - b);
  const m = Math.floor(s.length / 2);
  return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
}

function memory(mb) {
  if (mb == null) return "—";
  return mb >= 1024
    ? `${(mb / 1024).toLocaleString("fr-FR", { maximumFractionDigits: 1 })} GB`
    : `${Math.round(mb).toLocaleString("fr-FR")} MB`;
}

// Chiffres clés au style de la maquette, alimentés uniquement par des valeurs réelles :
// compteur d'analyses de ce poste, results/, mesures de la session et mémoire du processus de l'API.
export default function KpiCards({ results, history, counter, memorySamples }) {
  const bestAcc = results.filter((r) => r.accuracy_at_main_fpr != null).reduce((a, b) => (!a || b.accuracy_at_main_fpr > a.accuracy_at_main_fpr ? b : a), null);
  const times = history.slice().reverse().map((h) => Math.max(...h.report.results.map((r) => r.inference_ms))).filter(Number.isFinite);
  const evalLatency = results.find((r) => r.latency_median_ms != null)?.latency_median_ms;
  const med = times.length ? median(times) : null;
  const last = times.at(-1);
  const latencyDelta = times.length >= 2 && med ? (last - med) / med : null;
  const mem = memorySamples.at(-1) ?? null;

  return (
    <section aria-label="Chiffres clés" className="grid gap-5 sm:grid-cols-2 xl:grid-cols-4">
      <Kpi Icon={CubeIcon} tile="bg-accent-strong/20 text-accent" line="text-accent"
           value={counter.total.toLocaleString("fr-FR")} label="Images analysées"
           chip={counter.today > 0 ? { text: `+${counter.today} aujourd'hui`, tone: "text-ok" } : null}
           title="Nombre réel d'images analysées sur ce poste (mémorisé dans le navigateur)"
           spark={history.length >= 2 ? history.map((_, i) => counter.total - i).reverse() : null} />
      <Kpi Icon={ShieldCheckIcon} tile="bg-ok/15 text-ok" line="text-ok"
           value={bestAcc ? pct(bestAcc.accuracy_at_main_fpr) : "—"} label="Précision globale"
           title={bestAcc
             ? `Exactitude (bonnes décisions / total) de ${familyOf(bestAcc.method).label} sur le test v1 (${bestAcc.test_images} images), au seuil de la plateforme (${pct(bestAcc.main_fpr)} de fausses alarmes sur Val-OK).`
             : "Aucune évaluation dans results/"} />
      <Kpi Icon={TimerIcon} tile="bg-violet/15 text-violet" line="text-violet"
           value={med != null ? `${Math.round(med)} ms` : evalLatency != null ? `${Math.round(evalLatency)} ms` : "—"}
           label="Temps d'inférence"
           chip={latencyDelta != null ? { text: `${latencyDelta <= 0 ? "↓" : "↑"} ${latencyDelta > 0 ? "+" : ""}${Math.round(100 * latencyDelta)} %`, tone: latencyDelta <= 0 ? "text-violet" : "text-defect" } : null}
           title={med != null ? `Médiane mesurée sur ${times.length} analyse(s) de la session ; variation = dernière analyse par rapport à la médiane.` : "Mesuré à l'évaluation (CPU, lot de 1)."}
           spark={times.length >= 2 ? times.slice(-24) : null} />
      <Kpi Icon={DatabaseIcon} tile="bg-accent-strong/20 text-accent" line="text-accent"
           value={memory(mem)} label="Mémoire utilisée"
           title="Mémoire résidente réelle du processus de l'API (modèles chargés compris), relevée toutes les 5 s."
           spark={memorySamples.length >= 2 ? memorySamples.slice(-30) : null} />
    </section>
  );
}

function Kpi({ Icon, tile, line, value, label, chip, spark, title }) {
  return (
    <div title={title} className="card relative flex min-h-[108px] items-center gap-5 overflow-hidden rounded-2xl px-5 py-4">
      <span className={`grid h-[60px] w-[60px] shrink-0 place-items-center rounded-full ${tile}`}>
        <Icon width={28} height={28} />
      </span>
      <div className="relative z-10 flex min-w-0 flex-col">
        <span className="font-sans text-[28px] font-semibold leading-tight tabular-nums">{value}</span>
        <span className="text-[15px] text-ink/85">{label}</span>
      </div>
      {chip && <span className={`absolute right-4 top-3 font-mono text-xs font-semibold ${chip.tone}`}>{chip.text}</span>}
      {spark && <Spark values={spark} className={`absolute bottom-2 right-0 h-12 w-32 ${line}`} />}
    </div>
  );
}
