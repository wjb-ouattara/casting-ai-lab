# Résultats — cutpaste-scar

Calculés par `casting_lab.eval.evaluate` sur le test figé `data/splits/v1` ; seuils fixés sur Val-OK uniquement.
Intervalles de confiance à 95 % : bootstrap par groupe (1000 tirages, graine 2026), seuil réestimé à chaque tirage.

| métrique | valeur | IC 95 % |
|---|---|---|
| AUROC | **0.933** | 0.809 – 0.979 |
| PR-AUC | **0.942** | 0.870 – 0.989 |
| proportion de défauts dans le test | 58.2 % | (PR-AUC d'un score aléatoire) |

| FPR visé sur Val-OK | seuil | FPR obtenu sur Val-OK | FPR sur le test | rappel (TPR) sur le test | précision | F1 |
|---|---|---|---|---|---|---|
| 1 % | 651.455 | 1.2 % | 4.9 % [0.0 % – 24.9 %] | 62.5 % [49.5 % – 91.3 %] | 94.7 % | 0.753 |
| 5 % (seuil de la plateforme) | 79.821 | 5.1 % | 8.5 % [1.3 % – 43.5 %] | 84.8 % [61.6 % – 97.4 %] | 93.3 % | 0.888 |

## Effectifs

- Val-OK : 428 images, 12 groupes (2.2 effectifs)
- Test : 714 OK (50 groupes, 4.2 effectifs), 995 défectueuses (78 groupes)

Peu de groupes effectifs côté OK : les intervalles de confiance sont la lecture honnête de ces chiffres.

## Détails

```json
{
  "variante": "scar",
  "graine_entrainement": 2026,
  "weights_md5": "5e4677969d1e03cfb1c49eadbaea30fe",
  "n_train": 2428,
  "shrinkage_ledoit_wolf": 0.0015914072891094887,
  "latence_inference": {
    "median_ms": 34.6,
    "p90_ms": 67.5,
    "n_images": 50,
    "batch": 1,
    "warmup": 10,
    "device": "cpu",
    "cpu": "AMD64 Family 25 Model 117 Stepping 2, AuthenticAMD"
  },
  "controle_rechargement_ecart_max": 0.0
}
```
