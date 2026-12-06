# Effet de la fuite train/test — baseline ResNet18 gelé + Mahalanobis

Généré par `python -m casting_lab.eval.leakage_effect` (graine 2026, 1000 tirages bootstrap par groupe).
Même méthode, même extracteur, collection 300×300 uniquement ; seule la répartition des images change.

| variante | images d'entraînement | test OK / déf. | pièces saines du test déjà vues à l'entraînement | AUROC | IC 95 % | PR-AUC | rappel à 5 % FPR (Val-OK) | FPR test |
|---|---|---|---|---|---|---|---|---|
| A_split_officiel | 2444 | 262 / 453 | 98.1 % | **0.998** | 0.993 – 1.000 | 0.998 | 96.9 % | 1.5 % |
| B_aleatoire_par_image | 2141 | 555 / 855 | 97.7 % | **0.983** | 0.960 – 0.996 | 0.986 | 97.8 % | 8.3 % |
| C_par_groupe_v1 | 2141 | 555 / 855 | 0.0 % | **0.877** | 0.552 – 0.972 | 0.891 | 65.6 % | 16.6 % |

- **A** : split officiel Kaggle ; Val-OK = 15 % des OK du train, tirés au hasard.
- **B** : mêmes images et mêmes effectifs que C, répartis image par image (groupes ignorés).
- **C** : split par groupe `data/splits/v1`, restreint aux images 300×300.

**Lecture.** B et C partagent le même réservoir d'images et les mêmes tailles d'ensembles : leur écart mesure l'effet
de la seule règle de répartition. Les images défectueuses du test sont les mêmes dans B et C : seule la répartition
des pièces saines change. La colonne « déjà vues » utilise les groupes de la phase 0 (règle permissive), qui peuvent
fusionner à tort des pièces différentes : elle donne un ordre de grandeur, pas une vérité.

« FPR test » est le taux de fausses alarmes obtenu sur le test avec le seuil fixé à 5 % sur Val-OK : un écart à 5 %
montre que Val-OK ne représente pas bien les pièces saines du test.
