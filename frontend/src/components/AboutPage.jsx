import { FAMILIES } from "../methods";

const REFS = [
  ["Baseline", "Rippel, Mertens, Merhof — Modeling the Distribution of Normal Data in Pre-Trained Deep Features for Anomaly Detection, ICPR 2020", "Adaptation : ResNet18 gelé, une seule couche (avgpool), covariance de Ledoit & Wolf (2004)."],
  ["CutPaste", "Li, Sohn, Yoon, Pfister — CutPaste: Self-Supervised Learning for Anomaly Detection and Localization, CVPR 2021", "Adaptations : ResNet18 pré-entraîné ImageNet, collage limité à la pièce, images en niveaux de gris."],
  ["PatchCore", "Roth et al. — Towards Total Recall in Industrial Anomaly Detection, CVPR 2022", "Livré par le membre 1 de l'équipe."],
  ["ResNet18", "He, Zhang, Ren, Sun — Deep Residual Learning for Image Recognition, CVPR 2016", "Classifieur supervisé entraîné avec k défauts réels (k = 1 à tous, 5 tirages) : livré par le membre 3."],
];

const RULES = [
  "Aucun résultat inventé : les chiffres affichés viennent des modèles ou de results/.",
  "Le seuil de décision est fixé sur des pièces saines de validation (Val-OK), jamais sur le test.",
  "Un score plus élevé signifie toujours « plus anormal » ; les scores n'ont pas d'échelle commune entre méthodes.",
  "Pas de heatmap forcée sur une méthode qui ne localise pas ; pas de métrique pixel (aucun masque).",
  "Le test est découpé par pièce physique (groupes) : le split officiel du dataset est contaminé.",
  "Intervalles de confiance par bootstrap par groupe : il y a peu de pièces saines indépendantes.",
];

export default function AboutPage() {
  return (
    <div className="grid gap-5 xl:grid-cols-[1.4fr_1fr]">
      <section className="flex flex-col gap-4 rounded-2xl border border-line bg-surface p-6 shadow-glow">
        <h2 className="m-0 text-lg font-semibold">Le projet</h2>
        <p className="m-0 text-sm leading-relaxed">
          <strong>CASTING AI LAB</strong> est une plateforme de contrôle qualité qui détecte des roues de pompe de fonderie
          défectueuses à partir d'images, et compare plusieurs méthodes de détection d'anomalies.
        </p>
        <div className="rounded-xl border border-accent/40 bg-accent-soft p-4 text-sm leading-relaxed">
          <span className="font-semibold text-accent">Question scientifique.</span> Peut-on détecter des pièces défectueuses
          sans défauts réels à l'entraînement, et combien de défauts réels faut-il pour qu'un modèle supervisé dépasse les
          méthodes qui n'apprennent que sur des pièces saines ?
        </div>
        <h3 className="m-0 mt-2 text-base font-semibold">Méthodes et références</h3>
        <ul className="m-0 flex list-none flex-col gap-3 p-0">
          {REFS.map(([name, ref, note]) => (
            <li key={name} className="rounded-xl border border-line bg-surface-2 p-3.5">
              <span className="block font-semibold">{name}</span>
              <span className="block text-sm italic text-muted">{ref}</span>
              <span className="mt-1 block text-xs leading-relaxed text-muted">{note}</span>
            </li>
          ))}
        </ul>
      </section>

      <div className="flex flex-col gap-5">
        <section className="flex flex-col gap-3 rounded-2xl border border-line bg-surface p-6 shadow-glow">
          <h2 className="m-0 text-lg font-semibold">L'équipe</h2>
          <ul className="m-0 flex list-none flex-col gap-2 p-0 text-sm">
            <li><strong>Chef de projet</strong> — plateforme, baseline et CutPaste</li>
            <li><strong>Membre 1</strong> — PatchCore</li>
            <li><strong>Membre 3</strong> — ResNet18 supervisé (protocole few-shot)</li>
          </ul>
          <p className="m-0 text-xs text-muted">Projet académique de Computer Vision et Deep Learning, ingénierie informatique.</p>
        </section>

        <section className="flex flex-col gap-3 rounded-2xl border border-line bg-surface p-6 shadow-glow">
          <h2 className="m-0 text-lg font-semibold">Données</h2>
          <p className="m-0 text-sm leading-relaxed">
            Kaggle « Real-Life Industrial Dataset of Casting Product » : 8 648 images en niveaux de gris (collections
            300×300 et 512×512). Les images ne sont jamais versionnées ni redistribuées (licence à respecter, probablement
            CC BY-NC-ND 4.0, à confirmer sur la page du dataset).
          </p>
        </section>

        <section className="flex flex-col gap-3 rounded-2xl border border-line bg-surface p-6 shadow-glow">
          <h2 className="m-0 text-lg font-semibold">Règles scientifiques</h2>
          <ul className="m-0 flex list-disc flex-col gap-1.5 pl-5 text-sm leading-relaxed">
            {RULES.map((r) => <li key={r}>{r}</li>)}
          </ul>
        </section>

        <section className="flex flex-col gap-2 rounded-2xl border border-line bg-surface p-6 shadow-glow">
          <h2 className="m-0 text-lg font-semibold">Familles de méthodes</h2>
          {FAMILIES.map((f) => (
            <span key={f.id} className="inline-flex items-center gap-2 text-sm">
              <span className={f.text}><f.Icon width={16} height={16} /></span>
              <strong>{f.label}</strong> <span className="text-muted">— {f.detail}</span>
            </span>
          ))}
        </section>
      </div>
    </div>
  );
}
