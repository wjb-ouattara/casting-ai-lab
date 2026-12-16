Résultats

Sauf mention contraire : ResNet18 ImageNet gelé, layer2 + layer3, moyenne 3x3, patchs de 384 nombres,
coreset glouton 1 %, score = pire patch.

1. Split officiel Kaggle (patchcore/5_eval_officiel)

Banque : bank.csv (2300 saines de train). Seuil : 99e percentile des scores de val.csv (575 saines).
Test : test/ok_front (262) + test/def_front (453).

| essai | seuil | AUROC | rappel | matrice [[ok ok, ok alerte], [def raté, def trouvé]] |
|---|---|---|---|---|
| rapide (50 images banque, 20/20/20) | — | 0,915 | 0,85 | [[16, 4], [3, 17]] |
| coreset 1 % | 1,693 | 0,9986 | 0,9735 | [[261, 1], [12, 441]] |
| sous-échantillonnage aléatoire 1 % | 2,184 | 0,9528 | 0,5386 | [[259, 3], [209, 244]] |
| wide_resnet50_2 (banque de 1245 images) | — | 0,977 | 0,722 | — |

- Construction de la banque : environ 9 min (dont 8 min de coreset), puis 20 s une fois rechargée.
- Couverture sur 100 images (distance de chaque patch au plus proche patch gardé) :
  coreset moyenne 1,513 / max 2,142 ; aléatoire moyenne 1,397 / max 2,967.

2. Fuite dans le split officiel

- Le dataset a 8648 images pour 569 groupes (photos d'une même pièce physique, regroupées par l'équipe).
  Les 512x512 sont les photos d'origine, les 300x300 des versions augmentées.
- 97,7 % des pièces saines du test officiel ont une photo de la même pièce dans bank.csv ; 0 % des défectueuses.
- Une baseline simple (ResNet18 + Mahalanobis) fait aussi 0,998 sur ce split : il ne départage rien.

3. Split v1 par pièce (patchcore/6_eval_v1 et comparaison)

Split de l'équipe : chaque pièce dans un seul ensemble. train_ok 2428, val_ok 428, val_def 398,
test 714 saines + 995 défectueuses. Seuil à 5 % de fausses alarmes sur val_ok.

| méthode | AUROC test | test 300 | test 512 | rappel | fausses alarmes |
|---|---|---|---|---|---|
| Mahalanobis (équipe) | 0,824 | 0,874 | 0,758 | 21,1 % | 3,5 % |
| PatchCore référence | 0,924 | 0,958 | 0,835 | 56,9 % | 6,7 % |
| CutPaste scar (équipe) | 0,933 | 0,958 | 0,935 | 84,8 % | 8,5 % |
| PatchCore + recadrage | 0,936 | 0,969 | 0,848 | 65,6 % | 7,6 % |
| CutPaste (équipe) | 0,983 | 0,989 | 0,978 | 96,2 % | 11,1 % |

- Même PatchCore, deux splits : officiel 0,9986, v1 0,924.
- Intervalles de confiance (bootstrap par groupe, calculés par l'évaluateur de l'équipe) : PatchCore
  référence 0,749 – 0,980, recadrage 0,784 – 0,984. Bootstrap apparié : PatchCore meilleur que Mahalanobis,
  à égalité avec CutPaste scar, moins bon que CutPaste.

4. Essais de versions (patchcore/7_essais)

Diagnostic sur la validation (version référence) :

| images | AUROC val | médiane saines | médiane défectueuses |
|---|---|---|---|
| 300 | 0,9994 | 1,544 | 2,140 |
| 512 | 0,83 | 1,991 | 2,331 |

Les fausses alertes les plus fortes sont toutes des images 512 (fond, éclairage et cadrage différents,
pièces prises de biais). Les défauts ratés sont de petites ébréchures au bord de pièces 300.

| version | AUROC val | AUROC test | test 300 | test 512 | rappel | fausses alarmes |
|---|---|---|---|---|---|---|
| référence | 0,950 | 0,924 | 0,958 | 0,835 | 56,9 % | 6,7 % |
| normalisation par taille | 0,974 | 0,927 | 0,958 | 0,835 | 92,0 % | 16,5 % |
| deux banques (300 et 512) | 0,913 | 0,886 | 0,955 | 0,876 | 37,9 % | 4,2 % |
| recadrage (version retenue) | 0,963 | 0,936 | 0,969 | 0,848 | 65,6 % | 7,6 % |
| recadrage + hasard 1 % (patchcore/6_eval_v1) | — | 0,896 | 0,943 | 0,771 | 39,7 % | 4,5 % |
| wide_resnet50_2 + recadrage | 0,931 | 0,885 | 0,928 | 0,786 | 48,5 % | 8,5 % |

- Normalisation : AUROC val flatteuse (médianes prises sur val), presque rien sur le test.
- Deux banques : la banque 512 (287 images) est trop petite.
- Recadrage : meilleur partout.
- wide_resnet50_2 (patchs réduits à 512 nombres pour la RAM) : moins bon partout. Un réseau plus gros ne
  règle pas la nouveauté des pièces.

5. Seuil selon le coût des erreurs (comparaison, PatchCore recadrage)

Un défaut raté coûte plus cher qu'une fausse alerte. Seuil fixé sur la validation, appliqué au test.

| règle (fixée sur val) | seuil | défauts ratés / 995 | saines en alerte / 714 | rappel | fausses alarmes |
|---|---|---|---|---|---|
| 5 % de fausses alarmes | 2,022 | 342 | 54 | 65,6 % | 7,6 % |
| rappel 95 % sur val_def | 1,842 | 142 | 117 | 85,7 % | 16,4 % |
| rappel 99 % sur val_def | 1,738 | 43 | 166 | 95,7 % | 23,2 % |
| coût : 1 défaut raté = 10 fausses alertes | 1,692 | 20 | 202 | 98,0 % | 28,3 % |

À rappel égal (environ 96 %), CutPaste a 11 % de fausses alarmes, PatchCore 23 %.

6. ResNet18 fine-tuné, supervisé (notebooks/resnet_finetune)

Toutes les pièces saines de train_ok plus N défauts de pool_def. Époque choisie sur val_ok + val_def.

| expérience | défauts vus | AUROC test | IC 95 % | rappel | fausses alarmes |
|---|---|---|---|---|---|
| E10 | 10 | 0,910 | 0,839 – 0,948 | 74,9 % | 9,0 % |
| E50 | 50 | 0,963 | 0,916 – 0,985 | 87,1 % | 9,0 % |
| E200 | 200 | 0,982 | 0,951 – 0,993 | 94,6 % | 9,0 % |
| EAll | 3585 | 0,992 | 0,972 – 0,998 | 95,0 % | 3,6 % |
| EAll_FT | 3585 | 1,000 | 0,998 – 1,000 | 100 % | 9,9 % |

- Il faut environ 200 vrais défauts pour égaler CutPaste (0,983), qui n'en utilise aucun.

7. Temps et mémoire (notebooks/mesures, figures/16_mesures.csv)

| méthode | CPU ms par image | GPU ms par image | mémoire Mo | préparation |
|---|---|---|---|---|
| Mahalanobis | 14 | 5 | 47 | environ 3 min |
| PatchCore | 76 | 10 | 40 | environ 10 min |
| CutPaste | 17 | 4,5 | 47 | environ 3 h 10 (Colab T4) |
| ResNet fine-tuné | 15 | 4,8 | 45 | environ 10 min |

8. Conclusions

- Sur le split officiel, PatchCore atteint 0,9986, mais ce split a une fuite.
- Sur le split par pièce : 0,936 avec recadrage, mieux que Mahalanobis, au niveau de CutPaste scar,
  derrière CutPaste (0,983).
- Les erreurs viennent des pièces saines nouvelles, surtout des images 512 prises autrement.
- Les ensembles de validation et de test reposent sur peu de pièces indépendantes : les taux de fausses
  alarmes sont des ordres de grandeur.
- Hypothèse possible : PatchCore mémorise des patchs sains et dépend donc de la variété des pièces vues ;
  CutPaste apprend à repérer l'irrégularité locale et en dépend moins.

Pistes non faites

- Courbe d'apprentissage : AUROC en fonction du nombre de pièces dans la banque, avec un plafond
  d'images par pièce.
- Banque sans coreset sur un échantillon du test, pour savoir si le coreset à 1 % coûte des performances.
- Validation croisée par groupe sur train_ok pour choisir les réglages.
- Coreset 5 à 10 %, résolution 320, wide_resnet50_2 en 1024 nombres, rotations dans la banque.
