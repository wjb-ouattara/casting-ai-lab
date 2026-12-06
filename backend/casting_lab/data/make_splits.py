"""Construit les manifestes de splits par groupe à partir de l'inventaire de la phase 0.

Lancer depuis backend/ (après casting_lab.data.verify_dataset) :
    python -m casting_lab.data.make_splits

Règles (décision du 6 décembre 2026) :
  - un groupe (pièce physique supposée) n'appartient qu'à un seul ensemble ;
  - les groupes à étiquettes mixtes (OK et défectueux) sont exclus de tout ;
  - Test : ~20 % des images de chaque étiquette, toutes collections confondues (300 et 512) ;
  - Val-OK : ~15 % des images OK restantes ; Val-DEF : ~10 % des images défectueuses restantes ;
  - Train-OK et Pool-DEF : le reste ;
  - groupes tirés dans un ordre aléatoire à graine fixe, puis ajoutés à un ensemble tant que sa cible
    n'est pas dépassée. Les groupes trop gros pour tenir dans Test ou Val finissent donc en Train-OK / Pool-DEF.

Les manifestes sont figés : le script refuse d'écraser une version existante sans --force.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[3]
PLAN = {
    "ok": [("test", 0.20), ("val_ok", 0.15), ("train_ok", None)],
    "def": [("test", 0.20), ("val_def", 0.10), ("pool_def", None)],
}


def mixed_groups(df: pd.DataFrame) -> set[int]:
    return {int(g) for g, labs in df.groupby("group_id").label.agg(lambda s: set(s)).items() if len(labs) > 1}


def assign_splits(df: pd.DataFrame, seed: int) -> pd.DataFrame:
    """Ajoute les colonnes split et reason. Les fractions s'appliquent aux images restantes à chaque étape."""
    out = df.copy()
    out["split"] = ""
    out["reason"] = ""
    excluded = mixed_groups(out)
    out.loc[out.group_id.isin(excluded), ["split", "reason"]] = ["excluded", "groupe à étiquettes mixtes"]
    out.loc[~out.readable.astype(bool), ["split", "reason"]] = ["excluded", "fichier illisible"]
    rng = np.random.default_rng(seed)
    for label, steps in PLAN.items():
        sizes = out[(out.split == "") & (out.label == label)].groupby("group_id").size()
        order = list(sizes.index[rng.permutation(len(sizes))])
        remaining = int(sizes.sum())
        for name, frac in steps:
            if frac is None:  # dernier ensemble : tout ce qui reste
                chosen, order = order, []
            else:
                target, total, chosen, rest = frac * remaining, 0, [], []
                for g in order:
                    if total + sizes[g] <= target:
                        chosen.append(g)
                        total += sizes[g]
                    else:
                        rest.append(g)
                order = rest
            out.loc[out.group_id.isin(chosen) & (out.label == label) & (out.split == ""), "split"] = name
            remaining -= int(sizes[chosen].sum())
    return out


def summarize(m: pd.DataFrame, seed: int, inventory_md5: str) -> dict:
    used = m[m.split != "excluded"]
    per_group = used.groupby("group_id").split.nunique()
    summary = {
        "seed": seed,
        "inventory_md5": inventory_md5,
        "groups_in_several_splits": int((per_group > 1).sum()),
        "excluded_images": int((m.split == "excluded").sum()),
        "excluded_groups": sorted(int(g) for g in m[m.split == "excluded"].group_id.unique()),
        "splits": {},
    }
    for name, d in used.groupby("split"):
        sizes = d.groupby("group_id").size()
        summary["splits"][name] = {
            "images": int(len(d)),
            "groups": int(d.group_id.nunique()),
            # (Σ tailles)² / Σ tailles² : 50 groupes dont un énorme « pèsent » comme quelques groupes égaux
            "effective_groups": round(float(sizes.sum() ** 2 / (sizes**2).sum()), 1),
            "largest_group": int(sizes.max()),
            "by_label": {k: int(v) for k, v in d.label.value_counts().items()},
            "by_collection": {str(k): int(v) for k, v in d.collection.value_counts().items()},
        }
    return summary


def write_readme(out: Path, s: dict) -> None:
    order = ["train_ok", "val_ok", "pool_def", "val_def", "test"]
    rows = [f"| {n} | {s['splits'][n]['images']} | {s['splits'][n]['groups']} | {s['splits'][n]['effective_groups']} | "
            f"{s['splits'][n]['largest_group']} | "
            f"{s['splits'][n]['by_label'].get('ok', 0)} | {s['splits'][n]['by_label'].get('def', 0)} | "
            f"{s['splits'][n]['by_collection'].get('300', 0)} | {s['splits'][n]['by_collection'].get('512', 0)} |"
            for n in order if n in s["splits"]]
    text = f"""# Splits v1 — figés

Générés par `python -m casting_lab.data.make_splits` à partir de `data/reports/phase0/inventory.csv`
(MD5 `{s['inventory_md5']}`), graine **{s['seed']}**. Ne pas modifier à la main : une nouvelle version = un nouveau dossier.

## Règles

- Les groupes viennent de la phase 0 (règle permissive : fusionner à tort deux pièces est sans danger, les séparer crée une fuite).
- Un groupe n'appartient qu'à un seul ensemble. Contrôle : **{s['groups_in_several_splits']}** groupe(s) dans plusieurs ensembles.
- Test ≈ 20 % des images de chaque étiquette ; Val-OK ≈ 15 % des OK restantes ; Val-DEF ≈ 10 % des défectueuses restantes.
- Test contient toutes les images de ses groupes, collections 300 et 512 confondues.
- Les groupes trop gros pour tenir dans Test ou Val sont restés dans Train-OK / Pool-DEF (biais de sélection documenté).
- Exclus : {s['excluded_images']} images ({len(s['excluded_groups'])} groupes à étiquettes mixtes, erreurs d'étiquette possibles) :
  group_id {s['excluded_groups']}.

## Effectifs

| ensemble | images | groupes | groupes effectifs | plus grand groupe | OK | déf. | 300×300 | 512×512 |
|---|---|---|---|---|---|---|---|---|
{chr(10).join(rows)}

**Limite importante.** « Groupes effectifs » = (Σ tailles)² / Σ tailles². Les images saines se concentrent dans quelques
très gros groupes (pièces sans défaut, que la structure commune du moule fait fusionner) : Val-OK et la partie OK du test
reposent sur très peu de pièces indépendantes. Le seuil à FPR cible et l'AUROC doivent donc être accompagnés d'intervalles
de confiance par bootstrap **par groupe**. Forcer les gros groupes en entraînement a été testé (plafonds 50, 100, 150 images) :
le test OK reste autour de 5 à 6 groupes effectifs, en perdant des images ; la règle n'a donc pas été retenue.

## Usage

- **Test** : évaluateur seulement, à la fin, avec des seuils déjà fixés. Personne ne le regarde pour régler quoi que ce soit.
- **Val-OK** : seuils à FPR cible (1 % et 5 %) et early stopping des méthodes sans défaut.
- **Val-DEF** : early stopping du ResNet18 supervisé uniquement (ces défauts comptent dans k s'ils servent au seuil).
- **Pool-DEF** : tirages des k défauts réels, **par groupe**.
- Les intervalles de confiance sur le test sont calculés par **bootstrap par groupe** (peu de pièces indépendantes, surtout pour les OK).
"""
    (out / "README.md").write_text(text, encoding="utf-8")


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--inventory", type=Path, default=REPO_ROOT / "data" / "reports" / "phase0" / "inventory.csv")
    ap.add_argument("--out", type=Path, default=REPO_ROOT / "data" / "splits" / "v1")
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--force", action="store_true", help="écraser une version existante (à éviter : les splits sont figés)")
    a = ap.parse_args(argv)
    if (a.out / "manifest.csv").exists() and not a.force:
        raise SystemExit(f"{a.out} existe déjà : les splits sont figés. Créez une nouvelle version ou utilisez --force.")
    inv = pd.read_csv(a.inventory, dtype={"collection": str, "split": str}).fillna({"split": ""})
    inv = inv.rename(columns={"split": "official_split"})
    m = assign_splits(inv, a.seed)
    s = summarize(m, a.seed, hashlib.md5(a.inventory.read_bytes()).hexdigest())
    if s["groups_in_several_splits"]:
        raise SystemExit("Erreur : un groupe se trouve dans plusieurs ensembles.")
    a.out.mkdir(parents=True, exist_ok=True)
    cols = ["path", "label", "collection", "official_split", "group_id", "split", "reason"]
    m[cols].sort_values(["split", "group_id", "path"]).to_csv(a.out / "manifest.csv", index=False)
    (a.out / "summary.json").write_text(json.dumps(s, indent=2, ensure_ascii=False), encoding="utf-8")
    write_readme(a.out, s)
    print(json.dumps(s["splits"], indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
