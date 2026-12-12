# Résultats — cutpaste-cutpaste

Calculés par `casting_lab.eval.evaluate` sur le test figé `data/splits/v1` ; seuils fixés sur Val-OK uniquement.
Intervalles de confiance à 95 % : bootstrap par groupe (1000 tirages, graine 2026), seuil réestimé à chaque tirage.

| métrique | valeur | IC 95 % |
|---|---|---|
| AUROC | **0.983** | 0.956 – 0.993 |
| PR-AUC | **0.988** | 0.976 – 0.997 |
| proportion de défauts dans le test | 58.2 % | (PR-AUC d'un score aléatoire) |

| FPR visé sur Val-OK | seuil | FPR obtenu sur Val-OK | FPR sur le test | rappel (TPR) sur le test | précision | F1 |
|---|---|---|---|---|---|---|
| 1 % | 55.176 | 1.2 % | 5.9 % [0.3 % – 30.4 %] | 90.3 % [70.0 % – 99.3 %] | 95.5 % | 0.928 |
| 5 % (seuil de la plateforme) | 43.158 | 5.1 % | 11.1 % [2.5 % – 54.6 %] | 96.2 % [88.8 % – 99.9 %] | 92.4 % | 0.942 |

## Effectifs

- Val-OK : 428 images, 12 groupes (2.2 effectifs)
- Test : 714 OK (50 groupes, 4.2 effectifs), 995 défectueuses (78 groupes)

Peu de groupes effectifs côté OK : les intervalles de confiance sont la lecture honnête de ces chiffres.

## Détails

```json
{
  "variante": "cutpaste",
  "graine_entrainement": 2026,
  "weights_md5": "ab959c9d27db84beb3ee984176dcd091",
  "n_train": 2428,
  "shrinkage_ledoit_wolf": 0.002557679860443452,
  "latence_inference": {
    "median_ms": 29.8,
    "p90_ms": 34.6,
    "n_images": 50,
    "batch": 1,
    "warmup": 10,
    "device": "cpu",
    "cpu": "AMD64 Family 25 Model 117 Stepping 2, AuthenticAMD"
  },
  "controle_rechargement_ecart_max": 0.0
}
```
