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
| patchcore | 34 / 7 | 449 / 39 |

- Bien jugées par toutes les méthodes : 783 images.
- Désaccord (au moins une méthode se trompe, pas toutes) : 905 images (73 pièces).
- Fausses alarmes de toutes les méthodes : 4 images (1 pièce).
- Défauts manqués par toutes les méthodes : 17 images (8 pièces).

| vraie classe | méthodes qui se trompent | images | pièces |
|---|---|---|---|
| ok | baseline-resnet18-maha | 5 | 1 |
| ok | cutpaste-cutpaste | 45 | 6 |
| ok | cutpaste-scar | 22 | 6 |
| ok | patchcore | 13 | 5 |
| ok | baseline-resnet18-maha, cutpaste-cutpaste | 3 | 2 |
| ok | baseline-resnet18-maha, cutpaste-scar | 2 | 2 |
| ok | baseline-resnet18-maha, patchcore | 5 | 1 |
| ok | cutpaste-cutpaste, cutpaste-scar | 18 | 4 |
| ok | cutpaste-cutpaste, patchcore | 2 | 2 |
| ok | cutpaste-scar, patchcore | 7 | 1 |
| ok | baseline-resnet18-maha, cutpaste-cutpaste, cutpaste-scar | 5 | 1 |
| ok | baseline-resnet18-maha, cutpaste-scar, patchcore | 1 | 1 |
| ok | cutpaste-cutpaste, cutpaste-scar, patchcore | 2 | 1 |
| ok | baseline-resnet18-maha, cutpaste-cutpaste, cutpaste-scar, patchcore | 4 | 1 |
| def | baseline-resnet18-maha | 304 | 40 |
| def | cutpaste-scar | 2 | 2 |
| def | patchcore | 4 | 4 |
| def | baseline-resnet18-maha, cutpaste-cutpaste | 5 | 1 |
| def | baseline-resnet18-maha, cutpaste-scar | 29 | 13 |
| def | baseline-resnet18-maha, patchcore | 315 | 29 |
| def | cutpaste-scar, patchcore | 1 | 1 |
| def | baseline-resnet18-maha, cutpaste-cutpaste, cutpaste-scar | 3 | 3 |
| def | baseline-resnet18-maha, cutpaste-cutpaste, patchcore | 13 | 6 |
| def | baseline-resnet18-maha, cutpaste-scar, patchcore | 99 | 20 |
| def | baseline-resnet18-maha, cutpaste-cutpaste, cutpaste-scar, patchcore | 17 | 8 |

## Seuil visant 1 % de fausses alarmes sur Val-OK

| méthode | faux positifs (images / pièces) | faux négatifs (images / pièces) |
|---|---|---|
| baseline-resnet18-maha | 1 / 1 | 870 / 69 |
| cutpaste-cutpaste | 42 / 6 | 97 / 28 |
| cutpaste-scar | 35 / 2 | 373 / 52 |
| patchcore | 20 / 3 | 545 / 46 |

- Bien jugées par toutes les méthodes : 737 images.
- Désaccord (au moins une méthode se trompe, pas toutes) : 923 images (76 pièces).
- Fausses alarmes de toutes les méthodes : 0 image (0 pièce).
- Défauts manqués par toutes les méthodes : 49 images (16 pièces).

| vraie classe | méthodes qui se trompent | images | pièces |
|---|---|---|---|
| ok | cutpaste-cutpaste | 29 | 5 |
| ok | cutpaste-scar | 18 | 2 |
| ok | patchcore | 14 | 2 |
| ok | baseline-resnet18-maha, patchcore | 1 | 1 |
| ok | cutpaste-cutpaste, cutpaste-scar | 12 | 1 |
| ok | cutpaste-scar, patchcore | 4 | 2 |
| ok | cutpaste-cutpaste, cutpaste-scar, patchcore | 1 | 1 |
| def | baseline-resnet18-maha | 228 | 39 |
| def | cutpaste-cutpaste | 1 | 1 |
| def | cutpaste-scar | 17 | 8 |
| def | patchcore | 3 | 3 |
| def | baseline-resnet18-maha, cutpaste-cutpaste | 15 | 5 |
| def | baseline-resnet18-maha, cutpaste-scar | 79 | 26 |
| def | baseline-resnet18-maha, patchcore | 249 | 30 |
| def | cutpaste-cutpaste, cutpaste-scar | 1 | 1 |
| def | cutpaste-scar, patchcore | 1 | 1 |
| def | baseline-resnet18-maha, cutpaste-cutpaste, cutpaste-scar | 7 | 5 |
| def | baseline-resnet18-maha, cutpaste-cutpaste, patchcore | 24 | 6 |
| def | baseline-resnet18-maha, cutpaste-scar, patchcore | 219 | 29 |
| def | baseline-resnet18-maha, cutpaste-cutpaste, cutpaste-scar, patchcore | 49 | 16 |
