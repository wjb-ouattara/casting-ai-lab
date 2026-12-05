// Modules B à E : pas encore développés. On l'affiche tel quel, sans graphique ni chiffre.
const PLANNED = {
  B: "Comparaison des méthodes sur le test figé : AUROC, PR-AUC (avec la proportion de défauts), courbes ROC, temps d'inférence.",
  C: "Figure centrale : AUROC en fonction du nombre k de défauts réels (1, 2, 5, 10, 20, 50, 200, tous ; 5 tirages par k). PatchCore et CutPaste en lignes horizontales (k = 0).",
  D: "Analyse d'erreurs croisée : faux positifs et faux négatifs de chaque méthode, cas où les méthodes sont en désaccord.",
  E: "Rapport : synthèse des résultats et figures exportables, générés uniquement depuis results/.",
};

export default function ModulePlaceholder({ module }) {
  return (
    <>
      <h1 className="m-0 text-3xl font-bold">
        {module.id} · {module.label}
      </h1>
      <section className="flex max-w-3xl flex-col gap-3 rounded-md border border-line bg-surface p-5">
        <span className="font-mono text-[11px] tracking-widest text-muted">MODULE NON DÉVELOPPÉ</span>
        <span className="text-lg font-semibold">Ce module n'existe pas encore</span>
        <p className="m-0 text-sm leading-relaxed text-muted">
          <strong className="text-ink">Prévu :</strong> {PLANNED[module.id]}
        </p>
        <p className="m-0 text-sm leading-relaxed text-muted">
          Il lira uniquement les résultats calculés par l'évaluateur dans <code className="font-mono">results/</code>.
          L'évaluateur n'est pas encore écrit : aucun résultat n'est affiché ici.
        </p>
      </section>
    </>
  );
}
