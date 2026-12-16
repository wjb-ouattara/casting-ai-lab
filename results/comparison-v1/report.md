# Comparaison appariée des méthodes — test v1

Calculée par `casting_lab.eval.compare` à partir des `results/*/scores_*.csv`.
Bootstrap apparié par groupe : 1000 tirages (graine 2026), le même échantillon de groupes pour toutes les méthodes ; seuils réestimés sur le Val-OK de chaque tirage.
Comparaisons multiples : correction de Bonferroni sur 6 paires, intervalles à 99.2 % (niveau global 95 %).
Différence = B − A. Significatif si l'intervalle exclut 0 ; sinon, non concluant (ce qui ne prouve pas l'égalité des méthodes).

## Valeurs observées

| méthode | AUROC | PR-AUC | rappel @ 5 % | FPR test @ 5 % |
|---|---|---|---|---|
| baseline-resnet18-maha | 0.824 | 0.837 | 21.1 % | 3.5 % |
| cutpaste-cutpaste | 0.983 | 0.988 | 96.2 % | 11.1 % |
| cutpaste-scar | 0.933 | 0.942 | 84.8 % | 8.5 % |
| patchcore-recadrage | 0.936 | 0.949 | 65.6 % | 7.6 % |

## Métrique principale : AUROC

| A | B | ΔAUROC (B − A) | IC 99.2 % | part des tirages où B > A | verdict |
|---|---|---|---|---|---|
| baseline-resnet18-maha | cutpaste-cutpaste | **+0.159** | +0.040 – +0.546 | 100.0 % | B meilleur (significatif) |
| baseline-resnet18-maha | cutpaste-scar | **+0.109** | +0.009 – +0.407 | 99.9 % | B meilleur (significatif) |
| baseline-resnet18-maha | patchcore-recadrage | **+0.112** | +0.034 – +0.339 | 100.0 % | B meilleur (significatif) |
| cutpaste-cutpaste | cutpaste-scar | **-0.049** | -0.196 – -0.002 | 0.3 % | A meilleur (significatif) |
| cutpaste-cutpaste | patchcore-recadrage | **-0.047** | -0.219 – -0.000 | 0.4 % | A meilleur (significatif) |
| cutpaste-scar | patchcore-recadrage | **+0.003** | -0.108 – +0.061 | 53.3 % | non concluant |

## Métriques secondaires (seuil de la plateforme : 5 % de fausses alarmes visé sur Val-OK)

| A | B | métrique | différence (B − A) | IC 99.2 % | verdict |
|---|---|---|---|---|---|
| baseline-resnet18-maha | cutpaste-cutpaste | PR-AUC | +0.151 | +0.040 – +0.281 | B meilleur (significatif) |
| baseline-resnet18-maha | cutpaste-cutpaste | rappel (TPR) | +75.1 pts | +2.8 pts – +87.0 pts | B meilleur (significatif) |
| baseline-resnet18-maha | cutpaste-cutpaste | taux de fausses alarmes (FPR) | +7.6 pts | -18.9 pts – +27.7 pts | non concluant |
| baseline-resnet18-maha | cutpaste-scar | PR-AUC | +0.104 | +0.014 – +0.218 | B meilleur (significatif) |
| baseline-resnet18-maha | cutpaste-scar | rappel (TPR) | +63.7 pts | +0.1 pts – +80.3 pts | B meilleur (significatif) |
| baseline-resnet18-maha | cutpaste-scar | taux de fausses alarmes (FPR) | +5.0 pts | -26.0 pts – +30.4 pts | non concluant |
| baseline-resnet18-maha | patchcore-recadrage | PR-AUC | +0.111 | +0.033 – +0.211 | B meilleur (significatif) |
| baseline-resnet18-maha | patchcore-recadrage | rappel (TPR) | +44.5 pts | +2.5 pts – +63.3 pts | B meilleur (significatif) |
| baseline-resnet18-maha | patchcore-recadrage | taux de fausses alarmes (FPR) | +4.1 pts | -15.1 pts – +23.9 pts | non concluant |
| cutpaste-cutpaste | cutpaste-scar | PR-AUC | -0.046 | -0.132 – -0.000 | A meilleur (significatif) |
| cutpaste-cutpaste | cutpaste-scar | rappel (TPR) | -11.4 pts | -35.2 pts – -0.6 pts | A meilleur (significatif) |
| cutpaste-cutpaste | cutpaste-scar | taux de fausses alarmes (FPR) | -2.5 pts | -29.6 pts – +16.9 pts | non concluant |
| cutpaste-cutpaste | patchcore-recadrage | PR-AUC | -0.039 | -0.099 – -0.001 | A meilleur (significatif) |
| cutpaste-cutpaste | patchcore-recadrage | rappel (TPR) | -30.6 pts | -51.5 pts – +0.1 pts | non concluant |
| cutpaste-cutpaste | patchcore-recadrage | taux de fausses alarmes (FPR) | -3.5 pts | -32.1 pts – +16.3 pts | non concluant |
| cutpaste-scar | patchcore-recadrage | PR-AUC | +0.007 | -0.042 – +0.070 | non concluant |
| cutpaste-scar | patchcore-recadrage | rappel (TPR) | -19.2 pts | -38.1 pts – +9.1 pts | non concluant |
| cutpaste-scar | patchcore-recadrage | taux de fausses alarmes (FPR) | -1.0 pts | -21.7 pts – +26.9 pts | non concluant |

Pour le taux de fausses alarmes, une différence négative signifie que B fait moins de fausses alarmes.

## Effectifs

- Val-OK : 428 images, 12 groupes (2.2 effectifs)
- Test : 714 OK (50 groupes, 4.2 effectifs), 995 défectueuses (78 groupes)

Peu de groupes effectifs côté OK : les intervalles sont larges, en particulier pour les métriques au seuil.
