import { AlertIcon, CheckIcon } from "../icons";

// ⑤ Matrice de confusion au seuil choisi : comptes exacts de metrics.json (at_threshold), rien n'est recalculé
// sauf les pourcentages de ligne. Cases neutres ; les deux cases d'erreur sont nommées et bordées.
const pct = (x) => `${(100 * x).toLocaleString("fr-FR", { maximumFractionDigits: 1 })} %`;

export default function ConfusionMatrix({ at }) {
  const okRow = at.tn + at.fp;
  const defRow = at.fn + at.tp;
  const cell = (n, row, name, hint, error) => (
    <td className={`rounded-lg p-3 align-top ${error ? "border-2 border-ink/60 bg-surface-2" : "border border-line-soft"}`}>
      <div className="font-mono text-2xl font-semibold tabular-nums">{n.toLocaleString("fr-FR")}</div>
      <div className="font-mono text-xs tabular-nums text-muted">{row ? pct(n / row) : "—"}</div>
      <div className={`mt-1 text-xs ${error ? "font-semibold" : "text-muted"}`}>{name}</div>
      {hint && <div className="text-[11px] text-muted">{hint}</div>}
    </td>
  );

  return (
    <div className="flex flex-col gap-2">
      <table className="w-full border-separate border-spacing-1.5 text-left text-sm">
        <thead>
          <tr>
            <th scope="col" className="w-[24%]" />
            <th scope="col" className="pb-1">
              <span className="inline-flex items-center gap-1.5 rounded-md border border-ok bg-ok-soft px-2 py-0.5 text-xs font-bold tracking-wider text-ok">
                <CheckIcon width={14} height={14} />DÉCISION : SAINE
              </span>
            </th>
            <th scope="col" className="pb-1">
              <span className="inline-flex items-center gap-1.5 rounded-md border border-defect bg-defect px-2 py-0.5 text-xs font-bold tracking-wider text-on-defect">
                <AlertIcon width={14} height={14} />DÉCISION : DÉFECTUEUSE
              </span>
            </th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <th scope="row" className="pr-2 align-top text-sm font-semibold">
              Vraie pièce saine<span className="block font-mono text-xs font-normal text-muted">{okRow} images</span>
            </th>
            {cell(at.tn, okRow, "Vrais négatifs (VN)", null, false)}
            {cell(at.fp, okRow, "Fausses alarmes (FP)", "taux de fausses alarmes", true)}
          </tr>
          <tr>
            <th scope="row" className="pr-2 align-top text-sm font-semibold">
              Vraie pièce défectueuse<span className="block font-mono text-xs font-normal text-muted">{defRow} images</span>
            </th>
            {cell(at.fn, defRow, "Défauts manqués (FN)", null, true)}
            {cell(at.tp, defRow, "Défauts détectés (VP)", "rappel", false)}
          </tr>
        </tbody>
      </table>
      <p className="m-0 text-xs leading-relaxed text-muted">
        Pourcentages = part de la ligne (vraie classe). Images du test, pas pièces indépendantes : plusieurs images viennent de la même pièce. L'incertitude se lit dans
        les intervalles du tableau ①.
      </p>
    </div>
  );
}
