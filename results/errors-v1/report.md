# Analyse d'erreurs croisée — test v1

Calculée par `casting_lab.eval.errors` à partir des `results/*/scores_*.csv` et des seuils de `metrics.json`
(fixés sur Val-OK uniquement). Décision « défectueuse » si score >= seuil.
Test : 714 images OK (50 pièces), 995 défectueuses (78 pièces).
Une erreur se compte en images et en pièces : les images d'une même pièce sont des augmentations.

## Seuil visant 5 % de fausses alarmes sur Val-OK (seuil de la plateforme)

| méthode | faux positifs (images / pièces) | faux négatifs (images / pièces) |
|---|---|---|
| baseline-resnet18-maha | 25 / 4 | 785 / 60 |
| cutpaste-cutpaste | 79 / 10 | 38 / 15 |
| cutpaste-scar | 61 / 8 | 151 / 31 |
| patchcore-recadrage | 54 / 6 | 342 / 34 |

- Bien jugées par toutes les méthodes : 780 images.
- Désaccord (au moins une méthode se trompe, pas toutes) : 906 images (70 pièces).
- Fausses alarmes de toutes les méthodes : 8 images (1 pièce).
- Défauts manqués par toutes les méthodes : 15 images (8 pièces).

| vraie classe | méthodes qui se trompent | images | pièces |
|---|---|---|---|
| ok | baseline-resnet18-maha | 5 | 1 |
| ok | cutpaste-cutpaste | 43 | 5 |
| ok | cutpaste-scar | 24 | 6 |
| ok | patchcore-recadrage | 19 | 5 |
| ok | baseline-resnet18-maha, cutpaste-cutpaste | 3 | 2 |
| ok | baseline-resnet18-maha, cutpaste-scar | 2 | 2 |
| ok | baseline-resnet18-maha, patchcore-recadrage | 5 | 1 |
| ok | cutpaste-cutpaste, cutpaste-scar | 8 | 4 |
| ok | cutpaste-cutpaste, patchcore-recadrage | 4 | 2 |
| ok | cutpaste-scar, patchcore-recadrage | 5 | 1 |
| ok | baseline-resnet18-maha, cutpaste-cutpaste, cutpaste-scar | 1 | 1 |
| ok | baseline-resnet18-maha, cutpaste-scar, patchcore-recadrage | 1 | 1 |
| ok | cutpaste-cutpaste, cutpaste-scar, patchcore-recadrage | 12 | 1 |
| ok | baseline-resnet18-maha, cutpaste-cutpaste, cutpaste-scar, patchcore-recadrage | 8 | 1 |
| def | baseline-resnet18-maha | 391 | 45 |
| def | cutpaste-scar | 2 | 2 |
| def | patchcore-recadrage | 1 | 1 |
| def | baseline-resnet18-maha, cutpaste-cutpaste | 9 | 3 |
| def | baseline-resnet18-maha, cutpaste-scar | 40 | 15 |
| def | baseline-resnet18-maha, patchcore-recadrage | 228 | 25 |
| def | cutpaste-scar, patchcore-recadrage | 1 | 1 |
| def | baseline-resnet18-maha, cutpaste-cutpaste, cutpaste-scar | 5 | 3 |
| def | baseline-resnet18-maha, cutpaste-cutpaste, patchcore-recadrage | 9 | 4 |
| def | baseline-resnet18-maha, cutpaste-scar, patchcore-recadrage | 88 | 20 |
| def | baseline-resnet18-maha, cutpaste-cutpaste, cutpaste-scar, patchcore-recadrage | 15 | 8 |

## Seuil visant 1 % de fausses alarmes sur Val-OK

| méthode | faux positifs (images / pièces) | faux négatifs (images / pièces) |
|---|---|---|
| baseline-resnet18-maha | 1 / 1 | 870 / 69 |
| cutpaste-cutpaste | 42 / 6 | 97 / 28 |
| cutpaste-scar | 35 / 2 | 373 / 52 |
| patchcore-recadrage | 30 / 6 | 415 / 39 |

- Bien jugées par toutes les méthodes : 737 images.
- Désaccord (au moins une méthode se trompe, pas toutes) : 929 images (77 pièces).
- Fausses alarmes de toutes les méthodes : 0 image (0 pièce).
- Défauts manqués par toutes les méthodes : 43 images (16 pièces).

| vraie classe | méthodes qui se trompent | images | pièces |
|---|---|---|---|
| ok | baseline-resnet18-maha | 1 | 1 |
| ok | cutpaste-cutpaste | 27 | 5 |
| ok | cutpaste-scar | 15 | 2 |
| ok | patchcore-recadrage | 15 | 5 |
| ok | cutpaste-cutpaste, cutpaste-scar | 7 | 1 |
| ok | cutpaste-cutpaste, patchcore-recadrage | 2 | 1 |
| ok | cutpaste-scar, patchcore-recadrage | 7 | 2 |
| ok | cutpaste-cutpaste, cutpaste-scar, patchcore-recadrage | 6 | 1 |
| def | baseline-resnet18-maha | 306 | 45 |
| def | cutpaste-cutpaste | 1 | 1 |
| def | cutpaste-scar | 18 | 8 |
| def | patchcore-recadrage | 2 | 2 |
| def | baseline-resnet18-maha, cutpaste-cutpaste | 20 | 7 |
| def | baseline-resnet18-maha, cutpaste-scar | 118 | 28 |
| def | baseline-resnet18-maha, patchcore-recadrage | 171 | 26 |
| def | cutpaste-cutpaste, cutpaste-scar | 1 | 1 |
| def | baseline-resnet18-maha, cutpaste-cutpaste, cutpaste-scar | 13 | 8 |
| def | baseline-resnet18-maha, cutpaste-cutpaste, patchcore-recadrage | 19 | 5 |
| def | baseline-resnet18-maha, cutpaste-scar, patchcore-recadrage | 180 | 24 |
| def | baseline-resnet18-maha, cutpaste-cutpaste, cutpaste-scar, patchcore-recadrage | 43 | 16 |
