// Modules B à E : postes de la ligne pas encore construits. On l'affiche tel quel, sans graphique ni chiffre.
const PLANNED = {
  B: "Comparaison des méthodes sur le test figé : AUROC, PR-AUC (avec la proportion de défauts), courbes ROC, temps d'inférence.",
  C: "Figure centrale : AUROC en fonction du nombre k de défauts réels (1, 2, 5, 10, 20, 50, 200, tous ; 5 tirages par k). PatchCore et CutPaste en lignes horizontales (k = 0).",
  D: "Analyse d'erreurs croisée : faux positifs et faux négatifs de chaque méthode, cas où les méthodes sont en désaccord.",
  E: "Rapport : synthèse des résultats et figures exportables, générés uniquement depuis results/.",
};

export default function ModulePlaceholder({ module }) {
  return (
    <section className="flex flex-col overflow-hidden rounded-xl border border-line bg-surface">
      <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2 border-b border-line bg-surface-2 px-5 py-3">
        <div className="flex items-baseline gap-3">
          <span className="font-mono text-xs tracking-widest text-muted">MODULE {module.id}</span>
          <h1 className="m-0 text-lg font-semibold tracking-wide">{module.label}</h1>
        </div>
        <span className="inline-flex items-center gap-2 font-mono text-xs font-semibold tracking-wider text-muted">
          <span className="h-2 w-2 rounded-full bg-graph" />
          MODULE NON DÉVELOPPÉ
        </span>
      </div>
      <div className="grid gap-6 p-6 md:grid-cols-[1fr_minmax(240px,320px)]">
        <div className="flex flex-col gap-3">
          <p className="m-0 text-[15px] leading-relaxed">
            <strong>Prévu :</strong> {PLANNED[module.id]}
          </p>
          <p className="m-0 text-sm leading-relaxed text-muted">
            Ce module lira uniquement les résultats calculés par l'évaluateur dans <code className="font-mono text-ink">results/</code>,
            avec des intervalles de confiance par bootstrap par groupe. L'évaluateur existe et des résultats sont déjà
            disponibles (voir Paramètres), mais ce module n'est pas encore développé : aucun graphique n'est affiché ici.
          </p>
        </div>
        <div aria-hidden="true" className="blueprint flex min-h-40 items-center justify-center rounded-lg border border-dashed border-line">
          <span className="font-mono text-xs tracking-widest text-muted">EN ATTENTE DE results/</span>
        </div>
      </div>
    </section>
  );
}
