import { AlertIcon, CheckIcon } from "./icons";

// Réglette de décision : le score se lit toujours contre son seuil, jamais comme un pourcentage.
// Les scores n'ont ni borne ni échelle commune entre méthodes.
const DECISION = {
  defective: {
    label: "DÉFECTUEUSE",
    badge: "border-defect bg-defect text-white",
    mark: "bg-defect",
    Icon: AlertIcon,
  },
  ok: {
    label: "SAINE",
    badge: "border-ok bg-ok-soft text-ok",
    mark: "bg-ok",
    Icon: CheckIcon,
  },
  no_threshold: {
    label: "SEUIL NON CALIBRÉ",
    badge: "border-dashed border-muted bg-transparent text-muted",
    mark: "bg-ink",
    Icon: null,
  },
  error: {
    label: "MÉTHODE EN ERREUR",
    badge: "border-fault bg-fault-soft text-fault",
    mark: "bg-fault",
    Icon: AlertIcon,
  },
};
const UNKNOWN = {
  label: "DÉCISION INCONNUE",
  badge: "border-fault bg-fault-soft text-fault",
  mark: "bg-fault",
  Icon: null,
};

const fmt = (x) =>
  x == null ? "—" : x.toLocaleString("fr-FR", { minimumFractionDigits: 3, maximumFractionDigits: 3 });

// Place le score et le seuil sur un axe commun aux deux valeurs (marge de 25 % à droite).
function positions(score, threshold) {
  const values = threshold == null ? [score] : [score, threshold];
  const lo = Math.min(0, ...values);
  const hi = Math.max(...values);
  const end = hi + (hi - lo || 1) * 0.25;
  const pct = (v) => ((v - lo) / (end - lo)) * 100;
  return { score: pct(score), threshold: threshold == null ? null : pct(threshold) };
}

export default function ResultCard({ result, method }) {
  const d = DECISION[result.decision] ?? UNKNOWN;
  const failed = result.score == null; // la méthode n'a pas produit de score
  const pos = failed ? null : positions(result.score, result.threshold);
  const gap = failed || result.threshold == null ? null : result.score - result.threshold;

  return (
    <article className="flex flex-col gap-3 rounded-md border border-line bg-surface px-4.5 py-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-col gap-0.5">
          <h3 className="m-0 text-[15px] font-semibold">{method?.display_name ?? result.method}</h3>
          {method && (
            <span className="text-xs text-muted">
              {method.uses_real_defects
                ? `entraînée avec k = ${method.n_real_defects} défauts réels`
                : "aucun défaut réel à l'entraînement"}
            </span>
          )}
        </div>
        <span
          className={`inline-flex items-center gap-1.5 rounded-sm border px-2.5 py-1 text-xs font-bold tracking-wider ${d.badge}`}
        >
          {d.Icon && <d.Icon width={14} height={14} />}
          {d.label}
        </span>
      </div>

      {failed ? (
        <div role="alert" className="rounded border border-fault bg-fault-soft px-3.5 py-3 text-[13px] leading-snug text-fault-ink">
          <strong>Aucun score pour cette méthode.</strong> {result.error ?? "Erreur inconnue."} Les autres méthodes ne
          sont pas affectées.
        </div>
      ) : (
      <div className="flex flex-col gap-1">
        <div className="relative h-14 border-b border-ink" aria-hidden="true">
          {pos.threshold != null && (
            <>
              <div className="absolute inset-y-0 right-0 bg-defect-soft" style={{ left: `${pos.threshold}%` }} />
              <div
                className="absolute -bottom-1.5 top-0 border-l-2 border-dashed border-ink"
                style={{ left: `${pos.threshold}%` }}
              />
              <span
                className="absolute top-0 translate-x-1.5 whitespace-nowrap font-mono text-[11px]"
                style={{ left: `${pos.threshold}%` }}
              >
                seuil
              </span>
            </>
          )}
          <div className={`absolute -bottom-2 top-2 w-[3px] -translate-x-1/2 ${d.mark}`} style={{ left: `${pos.score}%` }} />
          <div
            className={`absolute bottom-5 h-3 w-3 -translate-x-1/2 rounded-full border-2 border-surface ${d.mark}`}
            style={{ left: `${pos.score}%` }}
          />
        </div>
        <div className="flex flex-wrap justify-between gap-x-3 gap-y-1 text-[11px] text-muted">
          <span>Distribution des pièces saines (Val-OK) non fournie par l'API : position relative au seuil uniquement</span>
          <span>score → plus haut = plus anormal</span>
        </div>
      </div>
      )}

      <dl className="m-0 grid grid-cols-2 gap-3 border-t border-line-soft pt-2.5 sm:grid-cols-4">
        <Figure label="SCORE" value={fmt(result.score)} strong />
        <Figure label="SEUIL" value={fmt(result.threshold)} />
        <Figure label="ÉCART AU SEUIL" value={gap == null ? "—" : (gap > 0 ? "+" : "") + fmt(gap)} />
        <Figure label="TEMPS" value={`${Math.round(result.inference_ms)} ms`} />
      </dl>
    </article>
  );
}

function Figure({ label, value, strong }) {
  return (
    <div className="flex flex-col gap-0.5">
      <dt className="text-[11px] tracking-wide text-muted">{label}</dt>
      <dd className={`m-0 font-mono text-xl tabular-nums ${strong ? "font-semibold" : "font-medium"}`}>{value}</dd>
    </div>
  );
}
