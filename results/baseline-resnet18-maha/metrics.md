# Résultats — baseline-resnet18-maha

Calculés par `casting_lab.eval.evaluate` sur le test figé `data/splits/v1` ; seuils fixés sur Val-OK uniquement.
Intervalles de confiance à 95 % : bootstrap par groupe (1000 tirages, graine 2026), seuil réestimé à chaque tirage.

| métrique | valeur | IC 95 % |
|---|---|---|
| AUROC | **0.824** | 0.519 – 0.935 |
| PR-AUC | **0.837** | 0.729 – 0.934 |
| proportion de défauts dans le test | 58.2 % | (PR-AUC d'un score aléatoire) |

| FPR visé sur Val-OK | seuil | FPR obtenu sur Val-OK | FPR sur le test | rappel (TPR) sur le test | précision | F1 |
|---|---|---|---|---|---|---|
| 1 % | 53.757 | 1.2 % | 0.1 % [0.0 % – 25.4 %] | 12.6 % [5.7 % – 49.5 %] | 99.2 % | 0.223 |
| 5 % (seuil de la plateforme) | 46.982 | 5.1 % | 3.5 % [0.0 % – 43.1 %] | 21.1 % [8.0 % – 89.3 %] | 89.4 % | 0.341 |

## Effectifs

- Val-OK : 428 images, 12 groupes (2.2 effectifs)
- Test : 714 OK (50 groupes, 4.2 effectifs), 995 défectueuses (78 groupes)

Peu de groupes effectifs côté OK : les intervalles de confiance sont la lecture honnête de ces chiffres.

## Détails

```json
{
  "n_train": 2428,
  "shrinkage_ledoit_wolf": 0.005070514716396902,
  "latence_inference": {
    "median_ms": 27.0,
    "p90_ms": 32.6,
    "n_images": 50,
    "batch": 1,
    "warmup": 10,
    "device": "cpu",
    "cpu": "AMD64 Family 25 Model 117 Stepping 2, AuthenticAMD"
  },
  "controle_rechargement_ecart_max": 0.0,
  "splits": "v1",
  "manifest_md5": "a1169553ef7bfb93d4aae251c6c43e0f",
  "duree_totale_s": 132.1
}
```
