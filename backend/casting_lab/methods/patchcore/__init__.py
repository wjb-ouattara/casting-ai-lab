"""PatchCore : banque de patchs sains, score = distance du patch le plus anormal à son plus proche voisin sain.

Méthode d'origine : Roth, Pemula, Zepeda, Schölkopf, Brox, Gehler, « Towards Total Recall in Industrial Anomaly
Detection », CVPR 2022 (arXiv 2106.08265).

Travail du membre 1. Ce paquet reprend son calcul à l'identique, sans le modifier :
  - ResNet-18 ImageNet gelé (poids lus en local), image redimensionnée en 224×224, normalisation ImageNet ;
  - caractéristiques de layer2 (28×28) et layer3 (14×14, interpolée en 28×28), lissées par une moyenne 3×3,
    concaténées : 784 patchs de 384 dimensions ;
  - score d'image = max sur les patchs de la distance euclidienne au plus proche patch de la banque (coreset glouton
    de 1 % des patchs sains) ; carte d'anomalie = ces distances ramenées à la taille de l'image, flou gaussien σ = 4.

Version en service : recadrage (option crop). Chaque image est recadrée sur la pièce (carré de deux fois l'anneau
sombre central) avant l'extraction, ce qui neutralise le fond et le cadrage différents des photos 512×512. Banque du
membre 1 construite ainsi sur Train-OK v1 (detec_anomalie/outputs/v1/banque_recadrage.pt, 19 035 patchs) ; ses
scores sont reproduits à 5e-4 près et la banque ne contient aucune image de validation ni de test.

Historique : la première livraison (runs/patchcore/patchcore-prod, sans recadrage) avait une banque construite sur
le split officiel, qui contenait des patchs d'images du test v1 ; elle a été reconstruite sur Train-OK v1
(fit.py), puis remplacée par la version avec recadrage.

Règle du projet : le seuil livré (1,6925, 99e percentile sur son val.csv) n'est pas repris. Comme pour les autres
méthodes, l'évaluateur fixe le seuil sur Val-OK v1 et mesure sur le test figé v1.
"""
