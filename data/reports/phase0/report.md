# Phase 0 — Rapport de vérification du dataset

Généré le 2026-12-06 00:35 par `casting_lab.data.verify_dataset`. Chiffres calculés sur les fichiers de `data/raw` ; rien n'est estimé.

## Paramètres

```json
{
  "raw": "C:/Users/lenovo/Desktop/casting-ai-lab/data/raw",
  "k_candidats": 10,
  "min_inliers": 82,
  "min_inliers_auto": true,
  "orb": "500 points, image ramenée à 300×300, masque circulaire r = 0,47, ratio de Lowe 0,75, similitude RANSAC (seuil 4 px), image j testée aussi en miroir",
  "embeddings": "torchvision resnet18 IMAGENET1K_V1, avgpool, gris répliqué sur 3 canaux",
  "paires_de_controle": 2000,
  "graine": 0,
  "python": "3.11.0",
  "numpy": "2.2.1",
  "pandas": "3.1.2",
  "opencv": "5.1.0"
}
```

## 1. Inventaire

| collection | split | étiquette | images |
|---|---|---|---|
| 300 | test | def | 453 |
| 300 | test | ok | 262 |
| 300 | train | def | 3758 |
| 300 | train | ok | 2875 |
| 512 | — | def | 781 |
| 512 | — | ok | 519 |

- Fichiers illisibles : **0**
- Tailles : 300×300 (7348), 512×512 (1300)
- Modes : RGB (8648)
- Images RGB dont les 3 canaux sont identiques : **8648** sur 8648

## 2. Doublons exacts

- Fichiers ayant au moins un doublon octet pour octet : **128**
- Empreintes MD5 (collection 300) présentes à la fois en train et en test : **64**
- Images partageant leurs pixels exacts avec une autre : 128

## 3. Pourquoi pHash et embeddings ne suffisent pas

Toutes les photos montrent le même modèle de pièce, centré, sous le même éclairage : deux pièces différentes ont souvent des pHash proches. Ces mesures servent uniquement à choisir les paires candidates.

Distances pHash sur **toutes** les paires (0 à 20 ; elles sont toujours paires car chaque pHash a 32 bits à 1) : 0: 3722, 2: 20663, 4: 67289, 6: 212685, 8: 601415, 10: 1412666, 12: 2811288, 14: 4869746, 16: 7183240, 18: 8129603, 20: 6467039

## 4. Vérification géométrique (ORB + RANSAC)

- Paires candidates vérifiées : **258358** (300-512 : 143196, 300-300 : 99083, 512-512 : 16079)
- Paires de contrôle « certainement différentes » (plus proche voisin d'étiquette opposée) : **2000**
  - inliers : médiane 11 · p90 21 · p99 54 · p99,9 80 · max 88
- Paires candidates : inliers médiane 19 · p90 123 · p99 205 · p99,9 272 · max 431
- **Seuil retenu : 82 inliers** (automatique : p99,9 des paires de contrôle + 1, au minimum 15)
- Paires acceptées : 300-300 : 43126, 300-512 : 9676, 512-512 : 3361

| inliers | paires candidates | paires de contrôle |
|---|---|---|
| 0–4 | 4010 | 60 |
| 5–9 | 48077 | 649 |
| 10–14 | 51573 | 704 |
| 15–19 | 28808 | 348 |
| 20–29 | 22625 | 171 |
| 30–49 | 18948 | 41 |
| 50–99 | 43203 | 27 |
| ≥ 100 | 41114 | 0 |

## 5. Groupes (pièces physiques supposées)

- Nombre de groupes : **569** pour 8648 images ; plus grand groupe : **318** images
- Taille des groupes : 1 : 193, 2 : 58, 3 : 38, 4 : 17, 5 : 17, 6 : 22, 7 : 16, 8 : 10, 9 : 8, 10 : 2, 11 : 9, 12 : 5, 13 : 10, 14 : 3, 15 : 5, 16 : 3, 17 : 8, 18 : 5, 19 : 5, 20 : 7, 21 : 8, 22 : 7, 23 : 3, 24 : 8, 25 : 3, 26 : 10, 27 : 6, 28 : 10, 29 : 5, 30 : 4, 31 : 2, 32 : 2, 33 : 2, 34 : 2, 35 : 2, 37 : 5, 38 : 5, 39 : 2, 40 : 3, 41 : 3, 42 : 1, 43 : 1, 44 : 2, 45 : 1, 47 : 2, 48 : 1, 50 : 1, 54 : 1, 55 : 2, 57 : 1, 58 : 2, 59 : 2, 61 : 1, 62 : 1, 63 : 1, 68 : 2, 80 : 1, 99 : 1, 112 : 1, 115 : 1, 138 : 1, 187 : 1, 195 : 1, 227 : 1, 254 : 1, 280 : 1, 282 : 1, 300 : 1, 316 : 1, 318 : 1

## 6. Fuite

- Groupes présents à la fois en train et en test (collection 300) : **196**
- Images de test dont le groupe a un membre dans le train : **257 / 262** ok, **432 / 453** def
- Images 300×300 rattachées à un original 512×512 : **3693 / 7348** (122 groupes communs)
- Groupes à étiquettes mixtes (OK et défectueux) : **4** — group_id : [323, 335, 341, 344]

## 7. Sensibilité au seuil (limite de la méthode)

Sous ~100 inliers, la structure commune du moule (aubes, anneaux) produit des correspondances entre pièces différentes : les paires de contrôle (une pièce saine contre une défectueuse) montent jusqu'à 88 inliers. L'identité exacte des pièces ne peut donc pas être reconstruite de façon fiable, et l'ampleur mesurée de la fuite dépend de la règle choisie :

| règle | groupes | plus grand | images 300 rattachées | test OK contaminées | test déf. contaminées | groupes mixtes |
|---|---|---|---|---|---|---|
| original ≥ 82, marge ×1, liens directs ≥ 82 | 569 | 318 | 3693 | 257 / 262 | 432 / 453 | 4 |
| original ≥ 100, marge ×1.5, liens directs ≥ 150 | 3630 | 307 | 501 | 191 / 262 | 341 / 453 | 0 |
| original ≥ 100, marge ×1.5, liens directs ≥ 200 | 6403 | 38 | 501 | 106 / 262 | 198 / 453 | 0 |
| original ≥ 150, marge ×1.5, liens directs ≥ 200 | 6572 | 38 | 122 | 107 / 262 | 192 / 453 | 0 |
| original ≥ 100, marge ×2, liens directs ≥ 250 | 7908 | 27 | 286 | 65 / 262 | 86 / 453 | 0 |

Conséquences pour le protocole :

- **Le split officiel est contaminé quelle que soit la règle** : au minimum 64 copies exactes, et des paires de la même pièce vérifiées à l'œil entre train et test.
- Fusionner à tort deux pièces est sans danger pour la validité (groupes plus gros) ; séparer à tort deux photos d'une même pièce crée une fuite. Le split par groupe utilise donc la règle la plus **permissive** (première ligne).
- Il reste une fuite résiduelle non mesurable : paires d'une même pièce sous le seuil ou absentes des candidats.

## Durées

- inventaire + empreintes + pHash : 74.0 s
- pHash (histogrammes) + embeddings : 6.5 s
- sélection des candidats : 8.4 s
- vérification ORB + RANSAC des candidats : 526.5 s
- paires de contrôle : 4.9 s

Inspection visuelle : ouvrir `review.html` depuis le dépôt (les images sont lues dans `data/raw`).
