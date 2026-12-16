# Résultats — patchcore-recadrage

Calculés par `casting_lab.eval.evaluate` sur le test figé `data/splits/v1` ; seuils fixés sur Val-OK uniquement.
Intervalles de confiance à 95 % : bootstrap par groupe (1000 tirages, graine 2026), seuil réestimé à chaque tirage.

| métrique | valeur | IC 95 % |
|---|---|---|
| AUROC | **0.936** | 0.784 – 0.984 |
| PR-AUC | **0.949** | 0.895 – 0.984 |
| proportion de défauts dans le test | 58.2 % | (PR-AUC d'un score aléatoire) |

| FPR visé sur Val-OK | seuil | FPR obtenu sur Val-OK | FPR sur le test | rappel (TPR) sur le test | précision | F1 |
|---|---|---|---|---|---|---|
| 1 % | 2.082 | 1.2 % | 4.2 % [0.6 % – 26.0 %] | 58.3 % [41.2 % – 92.8 %] | 95.1 % | 0.723 |
| 5 % (seuil de la plateforme) | 2.023 | 5.1 % | 7.6 % [1.3 % – 43.5 %] | 65.6 % [47.3 % – 99.5 %] | 92.4 % | 0.767 |

## Effectifs

- Val-OK : 428 images, 12 groupes (2.2 effectifs)
- Test : 714 OK (50 groupes, 4.2 effectifs), 995 défectueuses (78 groupes)

Peu de groupes effectifs côté OK : les intervalles de confiance sont la lecture honnête de ces chiffres.

## Détails

```json
{
  "livraison": "patchcore-v1-recadrage",
  "recadrage": true,
  "bank_md5": "68a6df16c084fa0d6b37ab58da4835e4",
  "weights_md5": "e0b1c919e74f9a193d36871d9964bf7d",
  "bank_patches": 19035,
  "bank_provenance": {
    "source": "detec_anomalie/outputs/v1/banque_recadrage.pt (membre 1, notebook patchcore/6_eval_v1)",
    "construite_sur": "train_ok du split v1 (2428 images), chaque image recadrée sur la pièce",
    "coreset": "glouton k-center 1 %, projection aléatoire 128 d (graine 0), 19035 patchs",
    "controles_integration": {
      "reproduction_scores_membre1": "écart max 0.0005 sur 24 images (12 en 300, 12 en 512)",
      "fuite": "patch à distance < 0.05 de la banque : 37/40 images train_ok, 0/40 val_ok, 0/40 test OK"
    }
  },
  "latence_inference": {
    "median_ms": 104.7,
    "p90_ms": 110.8,
    "n_images": 50,
    "batch": 1,
    "warmup": 10,
    "device": "cpu",
    "cpu": "AMD64 Family 25 Model 117 Stepping 2, AuthenticAMD"
  },
  "controle_rechargement_ecart_max": 0.0
}
```
