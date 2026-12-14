# Résultats — patchcore

Calculés par `casting_lab.eval.evaluate` sur le test figé `data/splits/v1` ; seuils fixés sur Val-OK uniquement.
Intervalles de confiance à 95 % : bootstrap par groupe (1000 tirages, graine 2026), seuil réestimé à chaque tirage.

| métrique | valeur | IC 95 % |
|---|---|---|
| AUROC | **0.928** | 0.761 – 0.981 |
| PR-AUC | **0.940** | 0.877 – 0.983 |
| proportion de défauts dans le test | 58.2 % | (PR-AUC d'un score aléatoire) |

| FPR visé sur Val-OK | seuil | FPR obtenu sur Val-OK | FPR sur le test | rappel (TPR) sur le test | précision | F1 |
|---|---|---|---|---|---|---|
| 1 % | 2.143 | 1.2 % | 2.8 % [0.0 % – 25.9 %] | 45.2 % [28.5 % – 93.5 %] | 95.7 % | 0.614 |
| 5 % (seuil de la plateforme) | 2.053 | 5.1 % | 4.8 % [0.6 % – 44.0 %] | 54.9 % [35.1 % – 99.0 %] | 94.1 % | 0.693 |

## Effectifs

- Val-OK : 428 images, 12 groupes (2.2 effectifs)
- Test : 714 OK (50 groupes, 4.2 effectifs), 995 défectueuses (78 groupes)

Peu de groupes effectifs côté OK : les intervalles de confiance sont la lecture honnête de ces chiffres.

## Détails

```json
{
  "livraison": "patchcore-v1",
  "bank_md5": "a4c9baaf56600a557b06c854949dbb0c",
  "weights_md5": "e0b1c919e74f9a193d36871d9964bf7d",
  "bank_patches": 19036,
  "bank_provenance": null,
  "latence_inference": {
    "median_ms": 108.2,
    "p90_ms": 116.4,
    "n_images": 50,
    "batch": 1,
    "warmup": 10,
    "device": "cpu",
    "cpu": "AMD64 Family 25 Model 117 Stepping 2, AuthenticAMD"
  },
  "controle_rechargement_ecart_max": 0.0
}
```
