CutPaste : explication détaillée

Code : src/cutpaste/cutpaste.py et src/commun/gaussienne.py. Notebooks : notebooks/cutpaste/1_augmentations,
2_entrainement, 3_scores.
Article d'origine : Li, Sohn, Yoon, Pfister, « CutPaste: Self-Supervised Learning for Anomaly Detection and
Localization », CVPR 2021.
Méthode codée par un membre de l'équipe (plateforme casting-ai-lab), réécrite ici plus simplement.


1. L'idée en une phrase

On n'a pas de vrais défauts pour entraîner un réseau, alors on en fabrique des faux : on découpe un morceau
de la pièce et on le recolle ailleurs. Un réseau qui apprend à repérer ces collages devient sensible aux
irrégularités locales, donc aussi aux vrais défauts.

C'est de l'apprentissage auto-supervisé : les étiquettes (normale ou modifiée) sont créées par le programme,
personne ne les annote. La tâche de reconnaître les collages s'appelle la tâche prétexte : elle ne nous
intéresse pas en elle-même, elle sert à apprendre de bonnes features.

Différence avec PatchCore : PatchCore utilise un ResNet18 tel quel (appris sur ImageNet) et mémorise des
pièces saines. CutPaste réentraîne le ResNet18 pour qu'il comprenne ce qui est anormal sur ces pièces-là.


2. Le déroulé complet

| étape | ce qui se passe | fonction |
|---|---|---|
| 1 | images saines du train, en gris, 256x256 | charger_images |
| 2 | fabriquer des fausses anomalies dans le disque de la pièce | couper_coller, cicatrice |
| 3 | des lots : chaque image normale suivie de ses versions modifiées | faire_lot |
| 4 | ResNet18 + petite tête + classifieur | creer_modele |
| 5 | entraînement : reconnaître normale / modifiée (256 époques) | entrainer |
| 6 | on jette la tête, on garde les features 512 du ResNet entraîné | extraire_features |
| 7 | gaussienne sur les features des pièces saines du train | ajuster_gaussienne |
| 8 | score = distance de Mahalanobis à cette gaussienne | scores, distance_mahalanobis |


3. Les parties de code importantes

3.1 Placer un morceau dans la pièce

```python
def dans_le_disque(x, y, largeur, hauteur, taille):
    centre = taille / 2
    rayon = RAYON * taille
    coins = [(x, y), (x + largeur, y), (x, y + hauteur), (x + largeur, y + hauteur)]
    for coin_x, coin_y in coins:
        if math.hypot(coin_x - centre, coin_y - centre) > rayon:
            return False
    return True

def placer(largeur, hauteur, taille, generateur):
    for _ in range(100):
        x = generateur.randint(0, taille - largeur)
        y = generateur.randint(0, taille - hauteur)
        if dans_le_disque(x, y, largeur, hauteur, taille):
            return x, y
    centre = taille // 2
    return centre - largeur // 2, centre - hauteur // 2
```

- La pièce est un disque au centre de l'image. RAYON = 0,4 : un disque de rayon 0,4 x 256 = 102 pixels.
- dans_le_disque vérifie que les 4 coins du rectangle sont dans ce disque (math.hypot = distance au centre).
- placer tire une position au hasard, jusqu'à 100 fois, jusqu'à en trouver une dans le disque. Si aucune ne
  marche, il centre le rectangle.
- Pourquoi : dans l'article, le morceau peut tomber n'importe où. Ici, un morceau de fond blanc collé sur du
  fond blanc ne change rien à l'image, et le réseau recevrait une image « modifiée » identique à la normale.

3.2 Couper-coller

```python
def couper_coller(image, generateur):
    taille = image.width
    surface_disque = math.pi * (RAYON * taille) ** 2
    surface = generateur.uniform(0.02, 0.15) * surface_disque
    bornes = generateur.choice([(0.3, 1.0), (1.0, 3.3)])
    rapport = generateur.uniform(bornes[0], bornes[1])
    largeur = int(round(math.sqrt(surface * rapport)))
    largeur = max(2, min(largeur, taille // 2))
    hauteur = int(round(math.sqrt(surface / rapport)))
    hauteur = max(2, min(hauteur, taille // 2))
    source_x, source_y = placer(largeur, hauteur, taille, generateur)
    cible_x, cible_y = placer(largeur, hauteur, taille, generateur)
    morceau = image.crop((source_x, source_y, source_x + largeur, source_y + hauteur))
    morceau = modifier_couleurs(morceau, generateur)
    resultat = image.copy()
    resultat.paste(morceau, (cible_x, cible_y))
    return resultat
```

- Surface du morceau : entre 2 et 15 % de la surface de la pièce (le disque), pas de l'image entière. Sinon
  les gros morceaux débordaient de la pièce.
- rapport = largeur / hauteur : soit plutôt haut (0,3 à 1), soit plutôt large (1 à 3,3), une chance sur
  deux. On retrouve largeur et hauteur à partir de surface = largeur x hauteur et rapport = largeur / hauteur.
- Les tailles sont bornées entre 2 pixels et la moitié de l'image.
- On choisit une position source et une position cible, on découpe (crop), on change un peu les couleurs,
  et on colle (paste) sur une copie de l'image.

```python
def modifier_couleurs(morceau, generateur, force=0.1):
    operations = [ImageEnhance.Brightness, ImageEnhance.Contrast]
    generateur.shuffle(operations)
    for operation in operations:
        facteur = generateur.uniform(1 - force, 1 + force)
        morceau = operation(morceau).enhance(facteur)
    return morceau
```

- Luminosité et contraste multipliés par un facteur entre 0,9 et 1,1, dans un ordre au hasard. L'article
  modifie aussi la couleur ; ici les images sont en gris, donc seulement ces deux-là.
- Sans ça, le morceau collé serait parfaitement identique à une autre zone de la pièce, et le réseau ne
  pourrait le repérer qu'à ses bords.

3.3 Cicatrice (variante scar)

```python
def cicatrice(image, generateur):
    taille = image.width
    largeur = generateur.randint(2, 16)
    hauteur = generateur.randint(10, 25)
    source_x, source_y = placer(largeur, hauteur, taille, generateur)
    morceau = image.crop((source_x, source_y, source_x + largeur, source_y + hauteur))
    morceau = modifier_couleurs(morceau, generateur)
    morceau = morceau.convert("RGBA")
    angle = generateur.uniform(-45, 45)
    morceau = morceau.rotate(angle, expand=True, resample=Image.Resampling.BILINEAR)
    cible_x, cible_y = placer(morceau.width, morceau.height, taille, generateur)
    masque = morceau.getchannel("A")
    resultat = image.copy()
    resultat.paste(morceau.convert(image.mode), (cible_x, cible_y), mask=masque)
    return resultat
```

- Une fine bande (2 à 16 pixels de large, 10 à 25 de haut), tournée de -45 à 45 degrés : ça ressemble à une
  rayure ou une fissure.
- convert("RGBA") ajoute un canal de transparence. Après la rotation, les coins ajoutés autour de la bande
  sont transparents. Au collage, le masque (canal A) ne colle que la bande elle-même, pas ces coins.

3.4 Les lots d'entraînement

```python
def faire_lot(images, augmentations, taille_lot, generateur):
    nombre_images = max(1, taille_lot // (1 + len(augmentations)))
    ...
    for _ in range(nombre_images):
        base = generateur.choice(images)
        base = symetrie_aleatoire(base, generateur)
        entrees.append(pretraitement(gris(base)))
        classes.append(0)
        for numero, augmentation in enumerate(augmentations, start=1):
            modifiee = augmentation(base, generateur)
            entrees.append(pretraitement(gris(modifiee)))
            classes.append(numero)
    return torch.stack(entrees), torch.tensor(classes)
```

- Pour un lot de 64 en variante cutpaste : 32 images normales (classe 0) et leurs 32 versions modifiées
  (classe 1). En 3way (lot de 96) : 32 normales, 32 couper_coller (classe 1), 32 cicatrices (classe 2).
- La version modifiée vient de la même image que la normale : le réseau ne peut pas tricher en reconnaissant
  l'image, il doit trouver le collage.
- symetrie_aleatoire applique une des 8 symétries du carré (rotations de 90 degrés, miroirs) à toutes les
  images, normales comme modifiées. Ainsi l'orientation de la pièce ne peut pas servir d'indice.
- Les lots sont fabriqués à la volée : chaque lot est nouveau, le réseau ne voit jamais deux fois le même
  collage.

3.5 Le modèle

```python
def creer_modele(nombre_classes, imagenet=True):
    ...
    reseau = resnet18(weights=poids)
    reseau.fc = nn.Identity()
    tete = nn.Sequential(
        nn.Linear(512, 512), nn.BatchNorm1d(512), nn.ReLU(inplace=True),
        nn.Linear(512, 128), nn.BatchNorm1d(128), nn.ReLU(inplace=True),
    )
    classifieur = nn.Linear(128, nombre_classes)
    return nn.Sequential(reseau, tete, classifieur)
```

- reseau : ResNet18 pré-entraîné ImageNet. Sa dernière couche (fc) est remplacée par Identity : il sort
  directement le vecteur de 512 nombres de l'avgpool. Ce sont ces 512 nombres qu'on utilisera ensuite.
- tete : un petit réseau 512 vers 512 vers 128 (projection), comme dans l'article.
- classifieur : 128 vers le nombre de classes (2 pour cutpaste et scar, 3 pour 3way).
- nn.Sequential met les trois à la suite : modele(x) donne les sorties du classifieur, et modele[0](x)
  donne seulement les 512 features du ResNet.

3.6 L'entraînement

```python
optimiseur = torch.optim.SGD(modele.parameters(), lr=0.03, momentum=0.9, weight_decay=3e-5)
planning = torch.optim.lr_scheduler.CosineAnnealingLR(optimiseur, T_max=epoques * pas_par_epoque)
echelle = torch.amp.GradScaler("cuda", enabled=appareil == "cuda")
...
        with torch.autocast(device_type=appareil, dtype=torch.float16, enabled=appareil == "cuda"):
            sorties = modele(entrees)
            perte = perte_fonction(sorties, classes)
        optimiseur.zero_grad(set_to_none=True)
        echelle.scale(perte).backward()
        echelle.step(optimiseur)
        echelle.update()
        planning.step()
```

- Réglages de l'article : SGD, taux d'apprentissage 0,03, momentum 0,9, weight decay 3e-5, 256 époques de
  256 pas (65 536 lots en tout).
- CosineAnnealingLR : le taux d'apprentissage descend doucement de 0,03 à 0 en suivant un cosinus. Grands
  pas au début, petits réglages à la fin.
- Tout le réseau est entraîné (pas seulement la fin), y compris le ResNet18.
- autocast et GradScaler : calculs en float16 sur le GPU (environ 2 fois plus rapide). Le GradScaler
  multiplie la perte avant le calcul des gradients pour que les petits gradients ne tombent pas à zéro en
  float16, puis divise à nouveau avant la mise à jour.
- Perte : entropie croisée, comme pour toute classification.
- Les poids sont sauvés toutes les 8 époques. On garde la dernière époque, sans choisir « la meilleure » :
  choisir sur de vrais défauts serait tricher, puisque la méthode n'est pas censée en voir.
- Environ 44 secondes par époque en moyenne sur GPU (55 s pour les époques avec le contrôle), donc environ
  3 h 10 en tout.

3.7 Le score : gaussienne et Mahalanobis

```python
def ajuster_gaussienne(features):
    features = np.asarray(features, dtype=np.float64)
    estimateur = LedoitWolf(assume_centered=False)
    estimateur.fit(features)
    return estimateur.location_, estimateur.precision_

def distance_mahalanobis(moyenne, precision, features):
    ecart = np.asarray(features, dtype=np.float64) - moyenne
    carre = np.einsum("ij,jk,ik->i", ecart, precision, ecart)
    carre = np.clip(carre, 0.0, None)
    return np.sqrt(carre)
```

- Après l'entraînement, on ne se sert plus du classifieur. On calcule les 512 features de toutes les pièces
  saines du train, et on les résume par une gaussienne : une moyenne (512) et une covariance (512 x 512).
- Ledoit-Wolf : avec 2428 images pour 512 dimensions, la covariance calculée directement est instable
  (difficile à inverser). Ledoit-Wolf la rapproche un peu d'une matrice simple (diagonale), juste assez
  pour la stabiliser.
- precision = inverse de la covariance.
- Distance de Mahalanobis : racine de ecart x precision x ecart. C'est une distance qui tient compte des
  directions où les pièces saines varient beaucoup (un écart y compte peu) et de celles où elles varient
  peu (un écart y compte beaucoup). einsum fait ce calcul pour toutes les images d'un coup.
- clip à 0 : évite une racine de nombre négatif à cause d'arrondis.

3.8 Charger les poids d'origine

```python
def charger_poids(modele, chemin):
    ...
        cle = cle.replace("backbone.", "0.", 1)
        cle = cle.replace("head.", "1.", 1)
        cle = cle.replace("classifier.", "2.", 1)
```

- Le code d'origine rangeait les poids sous les noms backbone, head et classifier. Notre modèle est un
  nn.Sequential dont les parties s'appellent 0, 1 et 2. On renomme les clés pour pouvoir recharger les
  poids entraînés par l'équipe sur Colab, sans réentraîner 3 heures.


4. Problèmes rencontrés et adaptations

| problème | adaptation |
|---|---|
| le morceau tombait sur le fond blanc, image « modifiée » identique | découpe et collage seulement dans le disque de la pièce |
| surface prise sur l'image entière, gros morceaux qui débordaient | surface relative au disque |
| images en gris | seulement luminosité et contraste |
| l'orientation pouvait devenir un indice | symétries aléatoires sur toutes les images |
| entraîner depuis zéro comme l'article est long | ResNet18 pré-entraîné ImageNet |
| risque de raccourci : apprendre un détail du collage | contrôle sur val_ok + val_def toutes les 16 époques, sans choisir le modèle |
| Colab gratuit coupe les sessions | sauvegarde toutes les 8 époques et reprise (3 coupures) |

- Le contrôle anti-raccourci (AUROC sur val_ok + val_def) est resté entre 0,987 et 0,999 pour cutpaste et
  entre 0,969 et 0,999 pour scar : le réseau n'a pas appris un raccourci qui le rendrait aveugle aux vrais
  défauts. Ce contrôle n'a servi à aucune décision.
- La précision sur la tâche prétexte atteint 99,99 % (cutpaste) et 99,8 % (scar) : reconnaître les collages
  devient facile, mais les features restent utiles pour les vrais défauts.

Réécriture dans ce projet

- Le code d'origine était fait pour une plateforme (classes, DataLoader, fichiers d'export, reprise).
  Il est réécrit en fonctions, dans un seul fichier.
- Vérifié identique à l'original : mêmes images modifiées au pixel près (600 essais, même graine), mêmes
  lots, même modèle, et l'évaluation donne exactement les mêmes chiffres.
- Retirés pour simplifier : la reprise après coupure, le contrôle anti-raccourci, le chargement en
  parallèle des lots (l'entraînement est donc un peu plus lent).


5. Résultats (split v1)

| variante | AUROC | IC 95 % | rappel à 5 % de fausses alarmes sur val_ok | fausses alarmes réelles sur le test |
|---|---|---|---|---|
| cutpaste | 0,983 | 0,956 – 0,993 | 96,2 % | 11,1 % |
| scar | 0,933 | 0,809 – 0,979 | 84,8 % | 8,5 % |

- Meilleure méthode du projet sans vrais défauts. AUROC 0,989 sur les images 300 et 0,978 sur les 512 :
  contrairement à PatchCore, les photos 512 ne la gênent presque pas.
- La comparaison appariée de l'équipe (bootstrap par groupe) montre que cutpaste est significativement
  meilleure que scar et que la baseline.
- scar est moins bon : une fine bande est un faux défaut moins varié qu'un rectangle.


6. Limites

- Environ 3 h 10 de GPU pour l'entraînement (contre 10 minutes sans entraînement pour PatchCore).
- Pas de carte d'anomalie dans notre version : le score vient d'un seul vecteur par image.
- Un seul entraînement (graine 2026) : on ne sait pas de combien le résultat varie d'un entraînement à
  l'autre.
- Les fausses alarmes réelles (11 %) dépassent les 5 % visés : val_ok ne contient que 2,2 pièces
  effectives et représente mal les pièces saines du test.


7. Questions possibles

- Pourquoi apprendre à reconnaître des faux défauts aide pour les vrais ? Pour repérer un collage, le
  réseau doit apprendre à quoi ressemble une pièce cohérente (bords continus, texture régulière). Un vrai
  défaut casse aussi cette cohérence.
- Pourquoi jeter le classifieur ? Il sait seulement dire « collage ou pas ». Les features du ResNet sont
  plus générales, et la gaussienne sur les pièces saines mesure tout écart, pas seulement les collages.
- Pourquoi garder la dernière époque ? La méthode ne doit pas voir de vrais défauts. Choisir l'époque sur
  val_def reviendrait à utiliser des défauts.
