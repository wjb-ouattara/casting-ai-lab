Explication du projet : méthodes, problèmes rencontrés, améliorations

Ce document explique chaque méthode du projet : comment elle marche, quels problèmes on a rencontrés et
ce qu'on a changé pour les régler. Les chiffres détaillés sont dans RESULTATS.md.


1. Le problème

Le dataset Kaggle Casting Product contient des photos de roues de pompe en fonte, vues de dessus, en gris.
Chaque photo est saine (ok) ou défectueuse (def : trous, ébréchures, bavures). Le but est de repérer les
pièces défectueuses en apprenant surtout à partir de pièces saines, comme en usine où les défauts sont rares
et variés.

Trois méthodes n'utilisent que des pièces saines (Mahalanobis, PatchCore, CutPaste). La quatrième (ResNet
fine-tuné) est supervisée : elle apprend avec de vrais défauts, et sert de point de comparaison.


2. Partie commune : données, split et évaluation

Le dataset

- 8648 images. Les 512x512 sont les photos d'origine, les 300x300 des versions augmentées (tournées,
  retournées, recadrées) des mêmes pièces.
- Plusieurs photos montrent la même pièce physique. L'équipe a regroupé les photos par pièce en comparant
  leurs points caractéristiques (ORB) : 569 groupes.

Problème 1 : le split officiel Kaggle a une fuite

- 98,1 % des images saines et 95,4 % des images défectueuses du test officiel viennent d'une pièce qui a
  déjà une photo dans le train.
- Conséquence : toutes les méthodes ont l'air excellentes. Une baseline simple fait 0,998 d'AUROC, PatchCore
  0,9986, le ResNet fine-tuné 99,6 % de bonnes réponses. Le test mesure surtout la capacité à reconnaître
  des pièces déjà vues.
- Preuve : avec la même méthode (Mahalanobis) et les mêmes images, l'AUROC passe de 0,983 avec une
  répartition au hasard par image à 0,877 avec une répartition par pièce.

Amélioration : le split v1 par pièce (data/splits/v1/manifest.csv)

- Chaque pièce est dans un seul ensemble : train_ok (2428 saines), val_ok (428), val_def (398),
  pool_def (3585 défauts réservés aux méthodes supervisées), test (714 saines, 995 défectueuses).
- 100 images sont exclues (4 groupes qui mélangent ok et def, erreurs d'étiquette possibles).
- Les 300 et 512 sont mélangées dans tous les ensembles.

Problème 2 : peu de pièces saines indépendantes

- Les pièces saines se ressemblent tellement qu'elles forment quelques très gros groupes. val_ok ne compte
  que 2,2 pièces "effectives", la partie saine du test 4,2.
- Conséquence : les chiffres bougent beaucoup selon les pièces tirées.

Amélioration : une évaluation commune pour toutes les méthodes (src/commun/evaluation.py)

- Chaque méthode écrit ses scores dans scores/<méthode>.csv. Plus le score est haut, plus l'image est
  suspecte.
- AUROC et PR-AUC sur le test.
- Seuil fixé sur val_ok pour 1 % et 5 % de fausses alarmes, puis appliqué au test : rappel et taux de
  fausses alarmes réels.
- Intervalle de confiance à 95 % par bootstrap par groupe : on tire des pièces (pas des images) au hasard,
  1000 fois, et on regarde la variation des résultats.


3. Baseline : ResNet18 gelé + Mahalanobis (src/mahalanobis, notebooks/mahalanobis)

Principe

- Chaque image passe dans un ResNet18 pré-entraîné sur ImageNet, sans entraînement. On garde un vecteur de
  512 nombres (sortie de l'avgpool), qui résume toute l'image.
- On ajuste une gaussienne sur les vecteurs des pièces saines du train : une moyenne et une covariance.
  La covariance est estimée avec Ledoit-Wolf, qui la stabilise quand il y a peu d'images par rapport aux
  512 dimensions.
- Score = distance de Mahalanobis à cette gaussienne : à quel point l'image s'écarte des pièces saines,
  en tenant compte des directions où les pièces saines varient naturellement.

Résultat

- Split v1 : AUROC 0,824 (IC 0,519 – 0,935), rappel 21 % à 5 % de fausses alarmes.

Problèmes et limites

- Un seul vecteur pour toute l'image : un petit défaut change à peine la moyenne globale, il est noyé.
- Le réseau n'a jamais appris ce qu'est un défaut de fonderie.
- Elle sert de point de départ : une méthode utile doit faire mieux.


4. PatchCore (src/patchcore, notebooks/patchcore)

Principe

- Même ResNet18 gelé, mais on regarde l'image par petites zones (patchs) au lieu d'un seul vecteur.
- On prend les sorties de layer2 (28x28) et layer3 (14x14, agrandie à 28x28), lissées par une moyenne 3x3
  et collées : 784 patchs de 384 nombres par image.
- Banque mémoire : tous les patchs des pièces saines du train, réduits à 1 % par un coreset glouton
  (on garde les patchs les plus différents les uns des autres, pour couvrir toute la variété avec peu de
  points).
- Score d'un patch = distance au patch le plus proche dans la banque. Score de l'image = son pire patch.
- Carte d'anomalie : les scores des 784 patchs, agrandis et lissés, montrent où est le défaut.

Problèmes rencontrés et améliorations

- Coreset contre tirage au hasard : à taille égale (1 %), un tirage au hasard donne 0,953 d'AUROC contre
  0,9986 pour le coreset sur le split officiel. Le hasard laisse des trous : certaines zones saines n'ont
  plus de voisin proche dans la banque. Le coreset est gardé.
- Split officiel trop facile : 0,9986 sur le split officiel, 0,924 sur le split v1. 97,7 % des pièces
  saines du test officiel avaient leur pièce dans la banque.
- Diagnostic sur le split v1 : les fausses alertes viennent presque toutes des images 512 (AUROC 0,83 sur
  les 512, 0,999 sur les 300). Ces photos d'origine ont un fond, un éclairage et un cadrage différents :
  la pièce y est plus petite et parfois prise de biais.
- Essais pour corriger :
  - passer les images en gris ou changer la taille d'entrée : aucun effet (les images sont déjà en gris,
    et tout est ramené en 224) ;
  - normaliser les scores par taille d'image : bel effet sur la validation, presque rien sur le test ;
  - deux banques séparées (300 et 512) : la banque 512 a trop peu d'images (287), c'est moins bon ;
  - wide_resnet50_2, un réseau plus gros : moins bon partout ;
  - recadrage autour de la pièce (détection de l'anneau sombre central, puis carré de deux fois sa
    taille) : meilleur partout. Version retenue : AUROC 0,936 (IC 0,784 – 0,984).
- Choix du seuil selon le coût : un défaut raté coûte plus cher qu'une fausse alerte. Avec un seuil à 5 %
  de fausses alarmes, PatchCore rate 342 défauts sur 995. En visant 99 % de rappel sur val_def, il n'en rate
  plus que 43, mais 23 % des pièces saines sont mises en alerte.

Limite qui reste

- PatchCore compare à des patchs déjà vus. Une pièce saine nouvelle, différente de celles du train, a des
  patchs loin de la banque et devient une fausse alerte. Il dépend donc beaucoup de la variété des pièces
  saines du train (69 groupes, 11,8 effectifs).


5. CutPaste (src/cutpaste, notebooks/cutpaste)

Principe

- On fabrique de fausses anomalies à partir des pièces saines :
  - couper_coller : un rectangle (2 à 15 % de la pièce) découpé puis recollé ailleurs, avec un léger
    changement de luminosité et de contraste ;
  - cicatrice : une fine bande (2-16 x 10-25 pixels) tournée de -45 à 45 degrés puis recollée.
- Un ResNet18 apprend à reconnaître l'image normale des images modifiées (tâche "prétexte").
  256 époques de 256 lots, SGD, environ 3 h 10 sur GPU (44 s par époque en moyenne).
- Ensuite on jette le classifieur et on garde le réseau entraîné : gaussienne + distance de Mahalanobis
  sur ses vecteurs de 512, comme la baseline.
- En apprenant à repérer une irrégularité locale (bord coupé, texture qui ne raccorde pas), le réseau
  devient sensible aux vrais défauts, sans en avoir jamais vu.

Problèmes rencontrés et adaptations (par rapport à l'article de Li et al., 2021)

- Le collage tombait sur le fond blanc : un morceau de fond collé sur du fond ne change rien, le réseau ne
  peut pas apprendre. Le découpage et le collage sont limités au disque de la pièce (rayon 0,4 de l'image).
- La surface du morceau est calculée par rapport à la pièce et non à l'image entière, sinon le morceau
  débordait de la pièce.
- Images en gris : seuls la luminosité et le contraste sont modifiés (pas de couleur).
- Symétries aléatoires (rotations de 90 degrés, miroirs) sur toutes les images, pour que l'orientation ne
  devienne pas un indice.
- ResNet18 pré-entraîné ImageNet au lieu d'un entraînement depuis zéro.
- Risque de raccourci : le réseau pourrait apprendre un détail du collage (un bord trop net par exemple) au
  lieu d'une vraie notion de défaut. Pendant l'entraînement, un contrôle sur val_ok + val_def a été suivi
  sans servir à choisir le modèle : il reste entre 0,987 et 0,999 (0,969 et 0,999 pour la cicatrice). On garde toujours la dernière époque.
- Coupures de Colab : l'entraînement a été interrompu trois fois et repris depuis des sauvegardes toutes
  les 8 époques.

Résultats

- CutPaste : AUROC 0,983 (IC 0,956 – 0,993), rappel 96 % pour 11 % de fausses alarmes. Meilleure méthode.
- Cicatrice seule : 0,933. Les cicatrices seules sont moins variées que les rectangles collés.
- À rappel égal (environ 96 %), CutPaste a 11 % de fausses alarmes, PatchCore 23 %.
- Hypothèse : CutPaste apprend à repérer une irrégularité locale, alors que PatchCore mémorise des pièces
  saines. CutPaste dépend donc moins de la variété des pièces vues.

Réécriture dans ce projet

- Le code d'origine de l'équipe (plateforme casting-ai-lab) a été réécrit plus simplement : fonctions au
  lieu de classes, un seul fichier.
- On a vérifié qu'il donne exactement le même résultat : mêmes images modifiées au pixel près avec la même
  graine, mêmes lots, même modèle, mêmes chiffres d'évaluation.


6. ResNet18 fine-tuné (src/resnet_finetune, notebooks/resnet_finetune)

Principe

- Classifieur supervisé : ResNet18 ImageNet dont la dernière couche est remplacée par 2 sorties (saine,
  défectueuse), entraînée avec de vrais défauts.
- Expériences E10, E50, E200, EAll : toutes les pièces saines du train plus 10, 50, 200 ou tous les
  défauts. On voit ainsi combien de défauts il faut pour battre les méthodes sans défauts.
- Seule la dernière couche est entraînée (Adam, 10 époques). EAll_FT repart de EAll et dégèle aussi
  layer4, avec un taux d'apprentissage plus petit.
- Score = sortie défaut moins sortie saine (même ordre que la probabilité de défaut, mais sans bloquer à 1),
  pour être évalué comme les autres méthodes.

Problèmes rencontrés et améliorations

- Première version sur le split officiel : 99,6 % de bonnes réponses sur le test, mais 95 % des défauts
  du test venaient de pièces déjà vues à l'entraînement. La validation était aussi tirée au hasard dans le
  train, donc elle avait la même fuite, et elle servait à choisir la meilleure époque.
- Version de ce projet : entraînement sur le split v1, défauts pris dans pool_def, époque choisie sur
  val_ok + val_def (d'autres pièces), test jamais vu.
- Le code d'origine avait 6 scripts d'entraînement presque identiques (seul le nom de l'expérience
  changeait). Ils sont remplacés par une seule fonction.
- Le classifieur rendait une classe, sans score continu : pas d'AUROC possible. Il rend maintenant un score.

Résultats

- Première version, split officiel (avec fuite), rappel des défauts sur la validation : E10 28 %, E50 61 %,
  E200 88 %, EAll 99 %.
- Split v1 : E10 0,910, E50 0,963, E200 0,982, EAll 0,992, EAll_FT 1,000. Il faut environ 200 vrais défauts
  pour égaler CutPaste, qui n'en utilise aucun.


7. Bilan

| méthode | défauts utilisés | AUROC split v1 | IC 95 % |
|---|---|---|---|
| Mahalanobis | aucun | 0,824 | 0,519 – 0,935 |
| PatchCore + recadrage | aucun | 0,936 | 0,784 – 0,984 |
| CutPaste cicatrice | aucun (faux défauts) | 0,933 | 0,809 – 0,979 |
| CutPaste | aucun (faux défauts) | 0,983 | 0,956 – 0,993 |
| ResNet fine-tuné (10 défauts) | 10 | 0,910 | 0,839 – 0,948 |
| ResNet fine-tuné (200 défauts) | 200 | 0,982 | 0,951 – 0,993 |
| ResNet fine-tuné (tous, layer4) | 3585 | 1,000 | 0,998 – 1,000 |

- La première leçon du projet est la fuite : sur le split officiel, tout le monde est à 99 %. Il faut un
  split par pièce pour voir des différences.
- Sans aucun vrai défaut, CutPaste est la meilleure méthode. Avec beaucoup de défauts étiquetés, le
  classifieur supervisé fait mieux, mais il faut environ 200 défauts pour l'égaler.
- PatchCore souffre des pièces saines nouvelles, surtout des photos prises autrement (512).
- Les intervalles restent larges : le test ne contient que peu de pièces saines indépendantes.
