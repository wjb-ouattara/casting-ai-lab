import { familyOf } from "../methods";
import Gauge from "./Gauge";
import { AlertIcon, CheckIcon } from "./icons";

// Carte détaillée d'une méthode (onglet Détails) : badge, réglette complète et chiffres.
export const DECISION = {
  defective: { label: "DÉFECTUEUSE", badge: "border-defect bg-defect text-on-defect", Icon: AlertIcon },
  ok: { label: "SAINE", badge: "border-ok bg-ok-soft text-ok", Icon: CheckIcon },
  no_threshold: { label: "SEUIL NON CALIBRÉ", badge: "border-dashed border-muted bg-transparent text-muted", Icon: null },
  error: { label: "MÉTHODE EN ERREUR", badge: "border-fault bg-fault-soft text-fault", Icon: AlertIcon },
};
export const UNKNOWN = { label: "DÉCISION INCONNUE", badge: "border-fault bg-fault-soft text-fault", Icon: null };

export const fmt = (x) =>
  x == null ? "—" : x.toLocaleString("fr-FR", { minimumFractionDigits: 3, maximumFractionDigits: 3 });
export const fmtPct = (p) =>
  p == null ? "—" : `${p.toLocaleString("fr-FR", { minimumFractionDigits: 1, maximumFractionDigits: 1 })} %`;

export function DecisionBadge({ decision, small }) {
  const d = DECISION[decision] ?? UNKNOWN;
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-md border font-bold tracking-wider ${d.badge} ${
        small ? "px-2 py-0.5 text-[10px]" : "px-2.5 py-1 text-xs"
      }`}
    >
      {d.Icon && <d.Icon width={small ? 12 : 14} height={small ? 12 : 14} />}
      {d.label}
    </span>
  );
}

export default function ResultCard({ result, method }) {
  const failed = result.score == null; // la méthode n'a pas produit de score
  const hist = method?.val_ok ?? null;
  const gap = failed || result.threshold == null ? null : result.score - result.threshold;
  const fam = familyOf(result.method);

  return (
    <article className="flex flex-col gap-3 rounded-xl border border-line bg-surface-2 px-4.5 py-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <span className={`grid h-9 w-9 place-items-center rounded-lg ${fam.tint} ${fam.text}`}>
            <fam.Icon />
          </span>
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
        </div>
        <DecisionBadge decision={result.decision} />
      </div>

      {failed ? (
        <div role="alert" className="rounded-lg border border-fault bg-fault-soft px-3.5 py-3 text-[13px] leading-snug text-fault-ink">
          <strong>Aucun score pour cette méthode.</strong> {result.error ?? "Erreur inconnue."} Les autres méthodes ne
          sont pas affectées.
        </div>
      ) : (
        <div className="flex flex-col gap-1">
          <Gauge score={result.score} threshold={result.threshold} decision={result.decision} hist={hist} />
          <div className="flex flex-wrap justify-between gap-x-3 gap-y-1 text-[11px] text-muted">
            {hist ? (
              <span className="inline-flex items-center gap-1.5">
                <span className="inline-block h-2 w-2.5 bg-graph" />
                scores des pièces saines de validation (Val-OK, n = {hist.n})
              </span>
            ) : (
              <span>Distribution Val-OK non fournie pour cette méthode : position relative au seuil uniquement</span>
            )}
            <span>score → plus haut = plus anormal · échelle propre à la méthode</span>
          </div>
        </div>
      )}

      <dl className={`m-0 grid grid-cols-2 gap-3 border-t border-line-soft pt-2.5 ${hist ? "sm:grid-cols-5" : "sm:grid-cols-4"}`}>
        <Figure label="SCORE" value={fmt(result.score)} strong />
        <Figure label="SEUIL" value={fmt(result.threshold)} />
        <Figure label="ÉCART AU SEUIL" value={gap == null ? "—" : (gap > 0 ? "+" : "") + fmt(gap)} />
        {hist && (
          <Figure
            label="PERCENTILE VAL-OK"
            value={fmtPct(result.val_ok_percentile)}
            title="Part des pièces saines de validation dont le score est plus bas"
          />
        )}
        <Figure label="TEMPS" value={`${Math.round(result.inference_ms)} ms`} />
      </dl>
    </article>
  );
}

function Figure({ label, value, strong, title }) {
  return (
    <div className="flex flex-col gap-0.5" title={title}>
      <dt className="text-[11px] tracking-wide text-muted">{label}</dt>
      <dd className={`m-0 font-mono text-xl tabular-nums ${strong ? "font-semibold" : "font-medium"}`}>{value}</dd>
    </div>
  );
}
