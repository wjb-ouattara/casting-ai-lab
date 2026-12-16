PatchCore : explication détaillée

Code : src/patchcore/patchcore.py. Notebooks : notebooks/patchcore/1_features à 7_essais.
Article d'origine : Roth et al., « Towards Total Recall in Industrial Anomaly Detection », CVPR 2022.
Réécrit à la main, sans bibliothèque toute faite (anomalib).


1. L'idée en une phrase

On garde en mémoire des petits morceaux (patchs) de pièces saines. Une nouvelle image est suspecte si un de
ses morceaux ne ressemble à aucun morceau en mémoire.

Pourquoi des patchs et pas l'image entière : un défaut de fonderie est petit (un trou, une ébréchure). Si on
résume toute l'image par un seul vecteur (comme la baseline Mahalanobis), le défaut est noyé dans la
moyenne. En regardant zone par zone, un seul patch anormal suffit à lever l'alerte.

Pourquoi c'est sans entraînement : le ResNet18 est utilisé tel quel (pré-entraîné sur ImageNet). Il sait
déjà décrire des textures, des bords et des formes. On ne lui apprend rien, on se contente de stocker ses
descriptions de pièces saines.


2. Le déroulé complet

| étape | ce qui se passe | fonction |
|---|---|---|
| 0 | image en 224x224, normalisée comme ImageNet (option : recadrée sur la pièce) | transfo, recadrer |
| 1 | passage dans ResNet18, on garde layer2 et layer3 | extraire_features |
| 2 | 784 patchs de 384 nombres par image | construire_patchs |
| 3 | tous les patchs des pièces saines du train : la banque brute | remplir_banque |
| 4 | réduction de la banque à 1 % (coreset) | coreset_glouton |
| 5 | sauvegarde et rechargement de la banque | sauver_banque, charger_banque |
| 6 | distance de chaque patch au plus proche patch de la banque, score = pire patch | scores_patchs, score |
| 7 | carte d'anomalie (où est le défaut) | carte_anomalie |


3. Les parties de code importantes

3.1 Le réseau gelé (début du fichier)

```python
modele = models.resnet18(weights="DEFAULT")
modele.eval()
for p in modele.parameters():
    p.requires_grad = False
```

- weights="DEFAULT" charge les poids appris sur ImageNet (1,2 million de photos, 1000 classes).
- eval() fige le comportement des couches BatchNorm : elles utilisent les moyennes apprises sur ImageNet
  au lieu de les recalculer sur chaque lot.
- requires_grad = False : aucun poids ne sera modifié, et PyTorch ne garde pas en mémoire ce qu'il faut
  pour calculer des gradients (plus rapide, moins de mémoire).

La transformation transfo met chaque image en 224x224 puis la normalise avec la moyenne et l'écart-type
d'ImageNet, car le réseau a appris sur des images normalisées ainsi.

3.2 Extraire layer2 et layer3

```python
def extraire_features(x):
    with torch.no_grad():
        x = modele.conv1(x)
        x = modele.bn1(x)
        x = modele.relu(x)
        x = modele.maxpool(x)
        x = modele.layer1(x)
        f2 = modele.layer2(x)
        f3 = modele.layer3(f2)
    return f2, f3
```

- On fait passer l'image dans le réseau couche par couche et on s'arrête après layer3 : layer4 et la
  couche finale ne servent pas.
- f2 : 128 canaux sur une grille 28x28. Chaque case voit une petite zone de l'image (détails fins : bords,
  rayures).
- f3 : 256 canaux sur une grille 14x14. Chaque case voit une zone plus grande (formes, structures).
- Pourquoi pas layer4 : il est trop spécialisé pour les classes d'ImageNet (chiens, voitures...) et sa
  grille 7x7 est trop grossière pour localiser un petit défaut. Pourquoi pas layer1 : trop bas niveau,
  il ne décrit que des bords très locaux. layer2 + layer3 est le choix de l'article.

3.3 Construire les patchs

```python
def construire_patchs(f2, f3):
    f2 = F.avg_pool2d(f2, kernel_size=3, stride=1, padding=1)
    f3 = F.avg_pool2d(f3, kernel_size=3, stride=1, padding=1)
    f3 = F.interpolate(f3, size=(28, 28), mode="bilinear", align_corners=False)
    feat = torch.cat([f2, f3], dim=1)
    feat = feat.permute(0, 2, 3, 1)
    pat = feat.reshape(-1, 384)
    return pat
```

- avg_pool2d 3x3 : chaque case devient la moyenne d'elle-même et de ses 8 voisines. Le patch décrit donc
  aussi un peu son voisinage, ce qui le rend moins sensible à un petit décalage de la pièce. stride=1 et
  padding=1 gardent la taille de la grille.
- interpolate : f3 passe de 14x14 à 28x28 pour pouvoir être collé case par case avec f2.
- cat sur les canaux : 128 + 256 = 384 nombres par case.
- permute puis reshape : on passe de (images, 384, 28, 28) à une ligne par case, soit 28 x 28 = 784
  lignes de 384 nombres par image.

3.4 Remplir la banque

```python
bq_brute = np.empty((n * 784, 384), dtype=np.float16)
...
    pat = pat.half().cpu().numpy()
    bq_brute[debut * 784:fin * 784] = pat
```

- Avec les 2428 images saines du train v1 : 2428 x 784 = 1 903 552 patchs.
- En float16 (2 octets par nombre au lieu de 4) : 1,9 million x 384 x 2 = 1,46 Go. En float32 ce serait
  2,9 Go, trop pour la RAM disponible (environ 4 Go libres). Le tableau est réservé une fois avec
  np.empty puis rempli lot par lot (32 images) pour ne jamais tout avoir en double.
- Option recadrage=True : chaque image est recadrée sur la pièce avant d'être transformée (voir 3.8).

3.5 Le coreset glouton (le cœur de PatchCore)

Problème : comparer chaque patch d'une image de test (784) à 1,9 million de patchs est trop lent, et la
banque prend trop de mémoire. Il faut la réduire, mais sans perdre de variété.

Idée : choisir k patchs (1 %, soit 19 035) les plus éloignés les uns des autres, pour que chaque patch de la
banque complète ait un représentant proche. C'est l'algorithme « k-center glouton ».

```python
gen = torch.Generator().manual_seed(0)
proj = torch.randn(bq_brute.shape[1], 128, generator=gen)
...
    bq_proj[debut:fin] = lot @ proj
```

- Projection aléatoire de 384 à 128 nombres : multiplier par une matrice au hasard conserve à peu près les
  distances (lemme de Johnson-Lindenstrauss) et rend chaque calcul de distance 3 fois moins cher. Elle ne
  sert qu'à choisir les patchs : la banque finale garde les 384 nombres d'origine.

```python
dist_min = torch.full((n,), float("inf"), device=device)
rng = np.random.default_rng(0)
dernier = int(rng.integers(n))
cs = []
for i in range(k):
    cs.append(dernier)
    centre = bq_proj[dernier:dernier + 1]
    for debut in range(0, n, taille_lot):
        fin = min(debut + taille_lot, n)
        dist = torch.cdist(bq_proj[debut:fin], centre)
        dist = dist[:, 0]
        dist_min[debut:fin] = torch.minimum(dist_min[debut:fin], dist)
    dernier = int(torch.argmax(dist_min))
```

- dist_min garde, pour chaque patch, la distance au patch choisi le plus proche. Au départ, rien n'est
  choisi : tout est à l'infini.
- On part d'un patch au hasard (graine 0, pour que le résultat soit toujours le même).
- À chaque tour : on met à jour dist_min avec le dernier patch choisi, puis on choisit le patch le plus mal
  couvert (argmax de dist_min). C'est celui qui ressemble le moins à tout ce qu'on a déjà.
- Les distances sont calculées par blocs de 500 000 patchs pour tenir dans la mémoire du GPU.
- Coût : 19 035 tours, chacun sur 1,9 million de patchs. Environ 8 minutes sur le GPU, d'où la sauvegarde
  de la banque (sauver_banque) pour ne le faire qu'une fois.

À comparer avec sous_echantillonnage_aleatoire, qui tire 1 % des patchs au hasard. Le hasard garde surtout
des patchs fréquents (fond, zones lisses) et laisse des trous : des zones saines rares n'ont plus de voisin
proche et deviennent des fausses alertes.

3.6 Le score d'une image

```python
def scores_patchs(img):
    ...
    pat = construire_patchs(f2, f3)
    dist = torch.cdist(pat, bq)
    dist = torch.min(dist, dim=1).values
    dist = dist.reshape(28, 28)
    return dist

def score(img):
    dist = scores_patchs(img)
    sc = float(torch.max(dist))
    return sc
```

- cdist calcule toutes les distances euclidiennes entre les 784 patchs de l'image et les 19 035 patchs de
  la banque : un tableau 784 x 19 035.
- min sur chaque ligne : la distance de chaque patch à son plus proche voisin sain. Petite = zone normale.
- Score de l'image = le maximum, c'est-à-dire le pire patch. Un seul endroit anormal suffit.

3.7 La carte d'anomalie

```python
carte = F.interpolate(dist, size=(haut, larg), mode="bilinear", align_corners=False)
carte = carte[0, 0].cpu().numpy()
carte = cv2.GaussianBlur(carte, (0, 0), sigmaX=4)
```

- La grille 28x28 des distances est agrandie à la taille de l'image puis lissée (flou gaussien, sigma 4),
  comme dans l'article. Les zones chaudes montrent où est le défaut. Utile pour expliquer une alerte à un
  opérateur.

3.8 Le recadrage (notre amélioration)

```python
def cadre_piece(img):
    larg, haut = img.size
    g = np.array(img.convert("L"))
    g = cv2.GaussianBlur(g, (0, 0), 3)
    sombre = (g < 50).astype(np.uint8)
    cont, _ = cv2.findContours(sombre, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    ...
    x, y, w, h = cv2.boundingRect(anneau)
    cote = 2.0 * max(w, h)
    cote = min(cote, larg, haut)
    gauche = x + w / 2 - cote / 2
    ...
```

- Au centre de chaque pièce il y a un anneau très sombre, facile à trouver : on floute l'image, on garde les
  pixels de valeur inférieure à 50, et on prend le plus grand contour.
- On construit un carré centré sur cet anneau, de 2 fois sa taille : il contient toute la pièce.
- Le carré est limité aux bords de l'image (min et max) pour ne jamais sortir de l'image.
- Si aucun contour n'est trouvé, on garde l'image entière.
- Effet : sur toutes les images (300 ou 512), la pièce occupe la même place et la même taille dans
  l'image de 224x224. Le fond et le cadrage ne jouent plus.


4. Problèmes rencontrés et améliorations

4.1 Mémoire

- La banque brute en float32 ne tenait pas en RAM : passage en float16, tableau réservé une fois, remplissage
  par lots.
- Le coreset sur GPU par blocs de 500 000 patchs.

4.2 Coreset contre hasard (split officiel)

| réduction à 1 % | seuil | AUROC | rappel |
|---|---|---|---|
| coreset glouton | 1,693 | 0,9986 | 97,4 % |
| tirage au hasard | 2,184 | 0,953 | 53,9 % |

- Couverture mesurée sur 100 images : avec le hasard, le patch le plus mal couvert est à 2,97 de son
  voisin, contre 2,14 avec le coreset. Le coreset est gardé.
- Même comparaison sur le split v1, avec recadrage : coreset 0,936 contre hasard 0,896 (rappel 65,6 % contre
  39,7 %). L'écart reste net sans la fuite.

4.3 Le split officiel était trop facile

- 0,9986 sur le split officiel, mais 97,7 % des pièces saines du test avaient une photo de la même pièce
  dans la banque : PatchCore retrouvait la pièce, pas l'absence de défaut.
- Sur le split v1 (par pièce) : 0,924. C'est le vrai niveau de départ.

4.4 Diagnostic sur le split v1

| images | AUROC validation | médiane des saines | médiane des défectueuses |
|---|---|---|---|
| 300 | 0,9994 | 1,544 | 2,140 |
| 512 | 0,83 | 1,991 | 2,331 |

- Les images 512 sont les photos d'origine : fond, éclairage et cadrage différents, pièce plus petite,
  parfois prise de biais. Leurs pièces saines ont des scores aussi hauts que des défauts.
- Les 8 pires fausses alertes sont toutes des 512. Les défauts ratés sont de petites ébréchures au bord de
  pièces 300.

4.5 Essais pour corriger (notebook 7_essais)

| version | AUROC test | test 300 | test 512 | rappel | fausses alarmes |
|---|---|---|---|---|---|
| référence | 0,924 | 0,958 | 0,835 | 56,9 % | 6,7 % |
| normalisation par taille d'image | 0,927 | 0,958 | 0,835 | 92,0 % | 16,5 % |
| deux banques (300 et 512) | 0,886 | 0,955 | 0,876 | 37,9 % | 4,2 % |
| recadrage (retenu) | 0,936 | 0,969 | 0,848 | 65,6 % | 7,6 % |
| wide_resnet50_2 + recadrage | 0,885 | 0,928 | 0,786 | 48,5 % | 8,5 % |

- Passer en gris ou changer la résolution : aucun effet (toutes les images ont déjà 3 canaux identiques, et
  tout est ramené en 224).
- Normalisation : on divise le score par la médiane des saines de même taille. Très bon sur la validation
  (où on a pris les médianes), presque rien sur le test.
- Deux banques : la banque 512 n'a que 287 images, trop peu pour couvrir la variété.
- Réseau plus gros : moins bon partout. Le problème n'est pas la qualité des features, c'est la nouveauté
  des pièces.
- Recadrage : meilleur partout, version retenue. AUROC 0,936 (IC 0,784 – 0,984).

4.6 Choix du seuil selon le coût

Un défaut raté (pièce défectueuse livrée) coûte plus cher qu'une fausse alerte (pièce saine revérifiée).
Seuil fixé sur la validation, appliqué au test (995 défectueuses, 714 saines) :

| règle | défauts ratés | saines en alerte |
|---|---|---|
| 5 % de fausses alarmes sur val_ok | 342 | 54 |
| rappel 95 % sur val_def | 142 | 117 |
| rappel 99 % sur val_def | 43 | 166 |
| 1 défaut raté coûte 10 fausses alertes | 20 | 202 |


5. Limites

- PatchCore compare à ce qu'il a déjà vu. Une pièce saine différente de celles du train (autre photo, autre
  éclairage) a des patchs loin de la banque et devient une fausse alerte.
- Le train v1 ne contient que 69 pièces (11,8 effectives) : la banque manque de variété.
- À rappel égal (environ 96 %), PatchCore a 23 % de fausses alarmes contre 11 % pour CutPaste.

Points forts : aucun entraînement, aucun défaut nécessaire, une carte qui montre où est le défaut, et un
résultat reproductible (graine fixe).


6. Questions possibles

- Pourquoi le maximum et pas la moyenne des patchs ? Un défaut ne touche que quelques patchs : la moyenne sur
  784 patchs le diluerait.
- Pourquoi 1 % ? C'est le réglage de l'article. Plus de patchs donne une meilleure couverture mais un score
  plus lent. Non testé ici : 5 à 10 % est une piste.
- Pourquoi la projection aléatoire ne fausse-t-elle pas le choix ? Elle conserve à peu près les distances,
  et elle ne sert qu'à choisir les patchs : les distances du score sont calculées en 384 dimensions.
