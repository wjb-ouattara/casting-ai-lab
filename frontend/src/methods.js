import { CubeIcon, LayersIcon, NetworkIcon, ScanIcon } from "./components/icons";

// Familles de méthodes du projet. Une méthode chargée est rattachée à sa famille par le début de son nom.
// Les familles « attendues » apparaissent comme « non livrées » tant qu'aucune méthode de la famille n'est chargée.
export const FAMILIES = [
  {
    id: "baseline", prefix: "baseline", label: "Baseline", detail: "ResNet18 gelé + Mahalanobis",
    Icon: LayersIcon, text: "text-series-baseline", tint: "bg-accent-soft", owner: "Chef de projet", expected: true,
    series: "var(--series-baseline)", dash: "2 4",
  },
  {
    id: "patchcore", prefix: "patchcore", label: "PatchCore", detail: "Banque mémoire de patchs (Roth et al., 2022)",
    Icon: CubeIcon, text: "text-series-patchcore", tint: "bg-accent-soft", owner: "Membre 1", expected: true,
    series: "var(--series-patchcore)",
  },
  {
    id: "cutpaste", prefix: "cutpaste", label: "CutPaste", detail: "Auto-supervisé (Li et al., 2021)",
    Icon: ScanIcon, text: "text-series-cutpaste", tint: "bg-accent-soft", owner: "Chef de projet", expected: true,
    series: "var(--series-cutpaste)",
  },
  {
    id: "resnet18", prefix: "resnet18", label: "ResNet18 supervisé", detail: "Classifieur, k défauts réels",
    Icon: NetworkIcon, text: "text-amber", tint: "bg-accent-soft", owner: "Membre 3", expected: true,
    series: null, // couleur de graphique à choisir à la livraison (voir index.css)
  },
];

export function familyOf(name = "") {
  return FAMILIES.find((f) => name.startsWith(f.prefix)) ?? {
    id: "autre", label: name, detail: "", Icon: LayersIcon, text: "text-accent", tint: "bg-accent-soft", expected: false,
  };
}

// Nom lisible d'une méthode évaluée : famille, puis variante (ce qui suit le préfixe), ex. « CutPaste · Scar ».
export function methodLabel(name = "") {
  const f = familyOf(name);
  if (f.id === "autre") return name;
  const rest = name.slice(f.prefix.length).replace(/^[-_]/, "");
  if (!rest || rest === f.prefix || f.id === "baseline") return f.label;
  return `${f.label} · ${rest.charAt(0).toUpperCase()}${rest.slice(1)}`;
}

// Couleur et trait d'une méthode dans les graphiques. La couleur suit la famille ; dans une famille, la variante
// de base a un trait plein, les autres des tirets. Une famille sans couleur choisie est tracée en couleur de texte.
export function seriesOf(name = "") {
  const f = familyOf(name);
  const rest = name.slice((f.prefix ?? "").length).replace(/^[-_]/, "");
  const base = !rest || rest === f.prefix;
  return { color: f.series ?? "var(--ink)", dash: f.dash ?? (base ? null : "7 5") };
}

// Description d'un ensemble de résultats, sans vote : on dit seulement ce que disent les méthodes.
export function consensus(results) {
  const calibrated = results.filter((r) => r.decision === "ok" || r.decision === "defective");
  const defective = calibrated.filter((r) => r.decision === "defective").length;
  const failed = results.filter((r) => r.decision === "error").length;
  const n = calibrated.length;
  let state = "undecided";
  if (n > 0 && defective === n) state = "defective";
  else if (n > 0 && defective === 0) state = "ok";
  else if (n > 0) state = "split";
  return { state, calibrated: n, defective, healthy: n - defective, failed, uncalibrated: results.length - n - failed };
}
