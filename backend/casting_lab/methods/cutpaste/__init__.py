"""CutPaste : apprentissage auto-supervisé par anomalies synthétiques, puis gaussienne + Mahalanobis.

Méthode d'origine : Li, Sohn, Yoon, Pfister, « CutPaste: Self-Supervised Learning for Anomaly Detection and
Localization », CVPR 2021 (arXiv 2104.04015).

Vérifié dans le texte principal : images 256×256 ; ResNet-18 + tête MLP sur l'average pooling + couche linéaire ;
gaussienne sur les caractéristiques poolées ; variantes CutPaste, CutPaste-Scar, 3-way.
Valeurs par défaut reprises de l'annexe A (à relire mot à mot) : patch 2–15 % de la surface, rapport (0,3 ; 3,3),
jitter 0,1 ; Scar 2–16 × 10–25 px, ±45° ; SGD 0,03, momentum 0,9, cosinus, weight decay 3e-5 ;
lot 64 (96 en 3-way) ; 256 époques de 256 pas.

Nos adaptations (décisions du 6 décembre 2026) :
  - ResNet-18 pré-entraîné ImageNet (l'article entraîne depuis zéro pour ses résultats principaux) ;
  - images en niveaux de gris : jitter de luminosité et de contraste seulement ;
  - découpe et collage à l'intérieur d'un disque centré (la pièce), jamais sur le fond ;
  - surface du patch (2–15 %) relative au disque de la pièce, et non à l'image entière (la pièce n'occupe
    qu'environ la moitié de l'image) ;
  - rotations par multiples de 90° et miroirs sur toutes les images d'entraînement ;
  - gaussienne (Ledoit-Wolf) sur la sortie de l'avgpool (512 d), comme la baseline ;
  - nombre d'époques fixé à l'avance, aucune sélection de modèle ; la courbe sur de vrais défauts
    (Val-OK + Val-DEF) n'est qu'un contrôle anti-raccourci.
"""
