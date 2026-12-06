"""Baseline sans entraînement : ResNet18 ImageNet gelé (avgpool, 512 d) + distance de Mahalanobis.

Méthode d'origine : Rippel, Mertens, Merhof, « Modeling the Distribution of Normal Data in Pre-Trained Deep
Features for Anomaly Detection », ICPR 2020 (EfficientNet, plusieurs couches). Notre adaptation : ResNet18,
une seule couche (avgpool), la même représentation que celle utilisée pour le score de CutPaste.
Covariance : Ledoit & Wolf (2004), shrinkage vers une matrice scalaire.
"""
