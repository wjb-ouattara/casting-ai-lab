# Comparaison appariée des méthodes — test v1

Calculée par `casting_lab.eval.compare` à partir des `results/*/scores_*.csv`.
Bootstrap apparié par groupe : 1000 tirages (graine 2026), le même échantillon de groupes pour toutes les méthodes ; seuils réestimés sur le Val-OK de chaque tirage.
Comparaisons multiples : correction de Bonferroni sur 3 paires, intervalles à 98.3 % (niveau global 95 %).
Différence = B − A. Significatif si l'intervalle exclut 0 ; sinon, non concluant (ce qui ne prouve pas l'égalité des méthodes).

## Valeurs observées

| méthode | AUROC | PR-AUC | rappel @ 5 % | FPR test @ 5 % |
|---|---|---|---|---|
| baseline-resnet18-maha | 0.824 | 0.837 | 21.1 % | 3.5 % |
| cutpaste-cutpaste | 0.983 | 0.988 | 96.2 % | 11.1 % |
| cutpaste-scar | 0.933 | 0.942 | 84.8 % | 8.5 % |

## Métrique principale : AUROC

| A | B | ΔAUROC (B − A) | IC 98.3 % | part des tirages où B > A | verdict |
|---|---|---|---|---|---|
| baseline-resnet18-maha | cutpaste-cutpaste | **+0.159** | +0.045 – +0.490 | 100.0 % | B meilleur (significatif) |
| baseline-resnet18-maha | cutpaste-scar | **+0.109** | +0.017 – +0.381 | 99.9 % | B meilleur (significatif) |
| cutpaste-cutpaste | cutpaste-scar | **-0.049** | -0.188 – -0.005 | 0.3 % | A meilleur (significatif) |

## Métriques secondaires (seuil de la plateforme : 5 % de fausses alarmes visé sur Val-OK)

| A | B | métrique | différence (B − A) | IC 98.3 % | verdict |
|---|---|---|---|---|---|
| baseline-resnet18-maha | cutpaste-cutpaste | PR-AUC | +0.151 | +0.049 – +0.266 | B meilleur (significatif) |
| baseline-resnet18-maha | cutpaste-cutpaste | rappel (TPR) | +75.1 pts | +4.0 pts – +86.0 pts | B meilleur (significatif) |
| baseline-resnet18-maha | cutpaste-cutpaste | taux de fausses alarmes (FPR) | +7.6 pts | -12.5 pts – +26.6 pts | non concluant |
| baseline-resnet18-maha | cutpaste-scar | PR-AUC | +0.104 | +0.018 – +0.206 | B meilleur (significatif) |
| baseline-resnet18-maha | cutpaste-scar | rappel (TPR) | +63.7 pts | +1.5 pts – +78.0 pts | B meilleur (significatif) |
| baseline-resnet18-maha | cutpaste-scar | taux de fausses alarmes (FPR) | +5.0 pts | -21.4 pts – +27.5 pts | non concluant |
| cutpaste-cutpaste | cutpaste-scar | PR-AUC | -0.046 | -0.127 – -0.001 | A meilleur (significatif) |
| cutpaste-cutpaste | cutpaste-scar | rappel (TPR) | -11.4 pts | -33.2 pts – -1.0 pts | A meilleur (significatif) |
| cutpaste-cutpaste | cutpaste-scar | taux de fausses alarmes (FPR) | -2.5 pts | -26.4 pts – +15.8 pts | non concluant |

Pour le taux de fausses alarmes, une différence négative signifie que B fait moins de fausses alarmes.

## Effectifs

- Val-OK : 428 images, 12 groupes (2.2 effectifs)
- Test : 714 OK (50 groupes, 4.2 effectifs), 995 défectueuses (78 groupes)

Peu de groupes effectifs côté OK : les intervalles sont larges, en particulier pour les métriques au seuil.
