"""PatchCore : banque de patchs sains, score = distance du patch le plus anormal à son plus proche voisin sain.

Méthode d'origine : Roth, Pemula, Zepeda, Schölkopf, Brox, Gehler, « Towards Total Recall in Industrial Anomaly
Detection », CVPR 2022 (arXiv 2106.08265).

Livré par le membre 1 (dossier runs/patchcore/patchcore-prod : patchcore.py, modeles/resnet18.pth,
modeles/banque_coreset.pt). Ce paquet reprend son calcul à l'identique, sans le modifier :
  - ResNet-18 ImageNet gelé (poids lus en local), image redimensionnée en 224×224, normalisation ImageNet ;
  - caractéristiques de layer2 (28×28) et layer3 (14×14, interpolée en 28×28), lissées par une moyenne 3×3,
    concaténées : 784 patchs de 384 dimensions ;
  - score d'image = max sur les patchs de la distance euclidienne au plus proche patch de la banque (coreset de
    18 032 patchs sains) ; carte d'anomalie = ces distances ramenées à la taille de l'image, flou gaussien σ = 4.

Ce qui change à l'intégration (règles du projet) : le seuil livré (1,6925, 99e percentile sur son val.csv) n'est pas
repris. Comme pour les autres méthodes, l'évaluateur fixe le seuil sur Val-OK v1 et mesure sur le test figé v1.
"""
