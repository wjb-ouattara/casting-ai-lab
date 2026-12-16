Matière de la présentation : détection d'anomalies sur pièces de fonderie

Ce fichier contient tous les chiffres de la présentation. Ils viennent des fichiers du projet
(RESULTATS.md, scores/, figures/15_benchmark.csv, figures/16_mesures.csv). Ne rien inventer : ce qui n'est
pas ici est [à compléter].
Les images citées sont dans le dossier images/. Les courbes et barres peuvent aussi être redessinées à
partir des tableaux ci-dessous (utile pour les animations).

Vocabulaire
- split v1 = découpage par pièce physique : une pièce n'est jamais à la fois dans l'entraînement et le test.
- seuil : fixé sur les pièces saines de validation (val_ok) pour 5 % de fausses alarmes, puis appliqué au test.
- test v1 : 714 pièces saines + 995 défectueuses (images 300 et 512 mélangées).
- IC 95 % : intervalle de confiance par bootstrap en tirant des pièces (pas des images), 1000 tirages.


Slide 3, exploration des données

- 8648 images en gris, vues de dessus de roues de pompe en fonte.
- 512x512 = photos d'origine ; 300x300 = versions augmentées des mêmes pièces (tournées, recadrées).
- Photos regroupées par pièce physique (points ORB) : 569 groupes.
- Split officiel Kaggle : train 6633 images, test 715 (262 saines, 453 défectueuses), images 300 seulement.
- Fuite du split officiel : 98,1 % des images saines et 95,4 % des défectueuses du test viennent d'une
  pièce déjà présente dans le train.
- Effet de la fuite (même méthode, mêmes images) : Mahalanobis 0,998 (split officiel) → 0,877 (split par
  pièce) ; PatchCore version de base 0,9986 → 0,924.
- Le 0,877 de Mahalanobis vient d'une expérience de l'équipe limitée aux images 300 (entraînement et test),
  pour comparer à mêmes images que le split officiel. Sur le test v1 complet (300 + 512), Mahalanobis fait
  0,824 (slide 8) : les deux chiffres sont justes, ils ne portent pas sur les mêmes images.
- Split v1 de l'équipe : train_ok 2428 saines, val_ok 428, val_def 398, pool_def 3585 défauts (réservés au
  supervisé), test 714 saines + 995 défectueuses, 100 images exclues (4 groupes à étiquettes mélangées).
- Peu de pièces saines indépendantes : val_ok = 2,2 pièces « effectives », test sain = 4,2.
Images : 03_exemples.png (2 saines, 2 défectueuses), 03_meme_piece.png (une même pièce : photo 512,
version 300 dans le train officiel, version 300 dans le test officiel).


Slide 4, comment on mesure

- AUROC : probabilité qu'une pièce défectueuse ait un score plus haut qu'une pièce saine (1 = parfait,
  0,5 = hasard). Ne dépend pas du seuil.
- Rappel : part des pièces défectueuses détectées.
- Taux de fausses alarmes : part des pièces saines mises en alerte. Seuil visé : 5 % sur val_ok.
- Le seuil est fixé sur la validation, donc le taux réel sur le test varie : de 3,5 % (Mahalanobis) à
  11,1 % (CutPaste). val_ok ne contient que 2,2 pièces saines « effectives » et représente mal le test.
- Précision : parmi les alertes, part de vrais défauts. F-score : moyenne harmonique précision / rappel.
- Un défaut raté coûte plus cher qu'une fausse alerte (pièce défectueuse livrée contre pièce revérifiée).


Slides 5 à 7, PatchCore (sans entraînement, sans défaut)

Principe (slide 5, animation par étapes)
1. Image redimensionnée en 224x224, ResNet18 pré-entraîné ImageNet, gelé (aucun entraînement).
2. Sorties de layer2 : 128 cartes de 28x28 ; layer3 : 256 cartes de 14x14, agrandies à 28x28.
   Moyenne locale 3x3, puis collage : un bloc 28x28x384.
3. Chaque case du bloc = un patch = un vecteur de 384 nombres ; 784 patchs par image.
4. Banque mémoire : tous les patchs des 2428 images saines = 1 903 552 patchs, réduits à 1 % (19 035) par
   coreset glouton (on garde les patchs les plus différents les uns des autres).
5. Score d'un patch = distance au patch le plus proche de la banque. Score de l'image = pire patch.
6. Heatmap : les 784 distances, agrandies à la taille de l'image et lissées.

Problèmes rencontrés et corrections (slide 6)
- Split officiel trop facile : 0,9986 → 0,924 sur le split par pièce.
- Les photos 512 (fond, éclairage, cadrage différents) font les fausses alertes : AUROC validation 0,9994
  sur les 300, 0,83 sur les 512.
- Mémoire : banque brute 1,46 Go en float16 (2,9 Go en float32, trop pour la RAM).
- Essais sur le split v1 :

| version | AUROC test | photos 300 | photos 512 | rappel | fausses alarmes |
|---|---|---|---|---|---|
| référence | 0,924 | 0,958 | 0,835 | 56,9 % | 6,7 % |
| normalisation par taille | 0,927 | 0,958 | 0,835 | 92,0 % | 16,5 % |
| deux banques (300 / 512) | 0,886 | 0,955 | 0,876 | 37,9 % | 4,2 % |
| wide_resnet50_2 + recadrage | 0,885 | 0,928 | 0,786 | 48,5 % | 8,5 % |
| recadrage + hasard 1 % au lieu du coreset | 0,896 | 0,943 | 0,771 | 39,7 % | 4,5 % |
| recadrage sur la pièce (retenu) | 0,936 | 0,969 | 0,848 | 65,6 % | 7,6 % |

- Recadrage : on détecte l'anneau sombre central et on prend un carré de 2 fois sa taille.
- Coreset contre tirage au hasard (réduction à 1 %) : split officiel 0,9986 contre 0,953 (rappel 97,4 %
  contre 53,9 %). Split v1 avec recadrage : coreset 0,936 contre hasard 0,896 (rappel 65,6 % contre
  39,7 %, photos 512 : 0,848 contre 0,771). Le hasard garde surtout des patchs fréquents et laisse des
  trous : des zones saines rares n'ont plus de voisin proche.
Image : 06_versions_patchcore.png (sans recadrage + coreset, recadrage + hasard, recadrage + coreset).

Analyse (slide 7)
- Défaut trouvé (photo 300) : score 3,36 pour un seuil de 2,022, la heatmap s'allume sur la bavure.
- Fausse alerte (pièce saine, photo 300) : score 2,364, la heatmap s'allume sur le fond dans un coin.
- Défaut raté (photo 512) : score 1,551.
- Message : PatchCore compare à des pièces saines déjà vues ; une pièce saine différente (fond, cadrage)
  devient suspecte.
Images : 07_defaut_trouve_brute.png puis 07_defaut_trouve_heatmap.png ; 07_fausse_alerte_brute.png puis
07_fausse_alerte_heatmap.png (même cadrage, pour l'animation brute → heatmap).


Slide 8, baseline Mahalanobis (sans entraînement, sans défaut)

- Même ResNet18 gelé, mais un seul vecteur de 512 nombres pour toute l'image (avgpool).
- Gaussienne (covariance Ledoit-Wolf) sur les pièces saines ; score = distance de Mahalanobis.
- AUROC 0,824 (IC 0,519 – 0,935) sur le test v1 complet (300 + 512), rappel 21,1 %, fausses alarmes 3,5 % ;
  785 défauts ratés sur 995. (Le 0,877 de la slide 3 porte sur les seules images 300.)
- Limite : un petit défaut est noyé dans la moyenne de toute l'image.


Slides 9 à 11, CutPaste (entraîné, sans vrai défaut)

Principe (slide 9)
- On fabrique de faux défauts sur les pièces saines : un rectangle (2 à 15 % de la pièce) découpé et
  recollé ailleurs, ou une fine « cicatrice » tournée.
- Un ResNet18 apprend à classer « normale » ou « modifiée ».
- Ensuite on garde ses features (512) : gaussienne sur les pièces saines + distance de Mahalanobis.
Image : 09_augmentations.png (normale, couper_coller, cicatrice).

Problèmes et adaptations (slide 10)
- Le collage tombait sur le fond blanc (rien ne changeait) : collage limité au disque de la pièce.
- Surface du morceau relative à la pièce, pas à l'image.
- Images en gris : seulement luminosité et contraste modifiés.
- Symétries aléatoires pour que l'orientation ne serve pas d'indice.
- Risque de « raccourci » : contrôle sur val pendant l'entraînement, sans choisir le modèle
  (AUROC de contrôle entre 0,987 et 0,999 pour CutPaste, entre 0,969 et 0,999 pour la cicatrice).
- Entraînement long : 256 époques, 44 s en moyenne (55 s pour celles avec le contrôle) sur GPU Colab T4,
  soit environ 3 h 10 de calcul ; 3 coupures de Colab,
  reprise depuis des sauvegardes toutes les 8 époques.

Analyse (slide 11)
- CutPaste : AUROC 0,983 (IC 0,956 – 0,993), rappel 96,2 %, fausses alarmes 11,1 %.
- Cicatrice seule : 0,933.
- Robuste aux photos 512 : 0,989 sur les 300, 0,978 sur les 512 (PatchCore : 0,969 et 0,848).
- 318 défauts ratés par PatchCore sont vus par CutPaste.
- Hypothèse : CutPaste apprend l'irrégularité locale, PatchCore mémorise des pièces saines.
Images : 11_300_512.png, 11_controle.png, cas_2.png (un défaut raté par PatchCore, vu par CutPaste).


Slides 12 à 14, ResNet18 fine-tuné (supervisé, avec vrais défauts)

Principe (slide 12)
- ResNet18 ImageNet ; dernière couche remplacée par 2 sorties (saine / défectueuse).
- Tout est gelé sauf la dernière couche (1026 poids) ; Adam, 10 époques.
- Expériences : toutes les pièces saines + 10, 50, 200 ou tous (3585) les défauts.
- EAll_FT : repart de EAll et dégèle aussi layer4 (taux d'apprentissage plus petits).
- Score = sortie défaut − sortie saine.

Problèmes et améliorations (slide 13)
- Première version sur le split officiel : 99,6 % de bonnes réponses sur le test, mais 95 % des défauts
  du test venaient de pièces déjà vues ; validation tirée au hasard, avec la même fuite.
- Nouvelle version : split v1, défauts tirés dans pool_def, époque choisie sur val_ok + val_def.
- Score continu au lieu d'une classe (pour l'AUROC et le même seuil que les autres méthodes).
- 6 scripts presque identiques remplacés par une fonction ; un script évaluait la mauvaise expérience.

Analyse (slide 14), split v1

| défauts vus | AUROC | IC 95 % | rappel | fausses alarmes |
|---|---|---|---|---|
| 10 | 0,910 | 0,839 – 0,948 | 74,9 % | 9,0 % |
| 50 | 0,963 | 0,916 – 0,985 | 87,1 % | 9,0 % |
| 200 | 0,982 | 0,951 – 0,993 | 94,6 % | 9,0 % |
| 3585 | 0,992 | 0,972 – 0,998 | 95,0 % | 3,6 % |
| 3585, layer4 dégelé | 1,000 | 0,998 – 1,000 | 100 % | 9,9 % |

- Référence CutPaste (aucun défaut) : AUROC 0,983, rappel 96,2 %.
- Il faut environ 200 vrais défauts étiquetés pour égaler CutPaste.
Image : 14_nombre_defauts.png (AUROC et rappel selon le nombre de défauts, échelle log, ligne CutPaste).


Slide 15, benchmark (test v1, seuil à 5 % de fausses alarmes sur val_ok)

| méthode | défauts utilisés | précision | rappel | F-score | AUROC | IC 95 % | défauts ratés / 995 | saines en alerte / 714 |
|---|---|---|---|---|---|---|---|---|
| Mahalanobis | aucun | 0,894 | 0,211 | 0,341 | 0,824 | 0,519 – 0,935 | 785 | 25 |
| PatchCore (recadrage) | aucun | 0,924 | 0,656 | 0,767 | 0,936 | 0,784 – 0,984 | 342 | 54 |
| CutPaste scar | aucun | 0,933 | 0,848 | 0,888 | 0,933 | 0,809 – 0,979 | 151 | 61 |
| CutPaste | aucun | 0,924 | 0,962 | 0,942 | 0,983 | 0,956 – 0,993 | 38 | 79 |
| ResNet fine-tuné (EAll_FT) | 3585 | 0,933 | 1,000 | 0,966 | 1,000 | 0,998 – 1,000 | 0 | 71 |

- Intervalles larges : le test ne contient que 4,2 pièces saines « effectives ».
Images : 15_benchmark.png, 15_roc.png, 15_confusion.png, 15_auroc_intervalles.png.


Slide 16, temps d'inférence et mémoire (une image à la fois, prétraitement compris)

| méthode | CPU ms / image | GPU ms / image | GPU lots de 32, ms / image | mémoire Mo | préparation | vrais défauts |
|---|---|---|---|---|---|---|
| Mahalanobis | 14 | 5 | 1,8 | 47 | environ 3 min | non |
| PatchCore | 76 | 10 | 9,4 | 40 (11 réseau + 29 banque) | environ 10 min | non |
| CutPaste | 17 | 4,5 | 2,1 | 47 | environ 3 h 10 (Colab T4) | non |
| ResNet fine-tuné | 15 | 4,8 | 2,0 | 45 | environ 10 min | oui |

- Machine : CPU 8 threads, GPU RTX 5060 portable (8 Go).
- PatchCore est le plus lent : 784 patchs comparés à 19 035 patchs, plus le recadrage.
Image : 16_temps_memoire.png.


Slide 17, conclusion

- Meilleure méthode sans vrai défaut : CutPaste (0,983, 96 % des défauts trouvés).
- Avec beaucoup de défauts étiquetés, le supervisé fait mieux (1,000), mais il en faut environ 200 pour
  égaler CutPaste, et il ne reconnaît que les types de défauts déjà vus.
- Leçon principale : le split officiel avait une fuite ; sur un split par pièce, PatchCore (version de base,
  sans recadrage) passe de 0,9986 à 0,924, puis 0,936 avec le recadrage.
- Limites : peu de pièces saines indépendantes (intervalles larges), une seule graine d'entraînement,
  photos 512 difficiles pour PatchCore.


Questions probables du jury (pour préparer l'oral)

- « 1,000 d'AUROC pour le ResNet fine-tuné, ce n'est pas trop beau ? »
  Réponse : c'est la seule méthode qui a vu de vrais défauts, 3585 images de 327 pièces, des mêmes types que
  ceux du test. Aucune pièce du test n'a été vue (split par pièce). Mais le test ne contient que 4,2 pièces
  saines « effectives » : l'intervalle (0,998 – 1,000) mesure la variation sur ces pièces-là, pas la garantie
  sur d'autres pièces. Et l'époque a été choisie sur val_def (F1 = 1,0), ce qui favorise un peu ce modèle.
  Le résultat solide n'est pas le 1,000, c'est la courbe : il faut environ 200 défauts pour égaler CutPaste.
- « Pourquoi le taux de fausses alarmes n'est pas 5 % sur le test ? »
  Réponse : le seuil est fixé sur val_ok (2,2 pièces effectives), le test a d'autres pièces saines.
- « Pourquoi le fine-tuning ne s'est pas effondré sur le nouveau split, contrairement à PatchCore ? »
  Réponse : la fuite gonflait les méthodes qui comparent à des pièces saines déjà vues. Le supervisé apprend
  à quoi ressemble un défaut (trou, ébréchure, bavure), qui se retrouve d'une pièce à l'autre.
