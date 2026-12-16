Détection d'anomalies sur le dataset Casting Product

Détection de défauts sur des roues de pompe en fonderie (dataset Kaggle « Real-Life Industrial Dataset of
Casting Product »), en apprenant surtout à partir de pièces saines.

Méthodes comparées :
- PatchCore : ResNet18 ImageNet gelé, banque mémoire de patchs sains, plus proche voisin (sans entraînement) ;
- CutPaste : ResNet18 entraîné sur une tâche prétexte (faux défauts collés), puis distance de Mahalanobis ;
- Mahalanobis : baseline, ResNet18 gelé + une gaussienne sur les images saines ;
- ResNet18 fine-tuné : classifieur supervisé, appris avec 10, 50, 200 ou tous les défauts du pool.

Organisation

```
notebooks/
  explo.ipynb              données, tailles, découpage du split officiel (commun)
  comparaison.ipynb        toutes les méthodes avec les mêmes outils (commun)
  figures.ipynb            figures de la présentation (dans figures/)
  mesures.ipynb            temps d'inférence et mémoire, sur CPU
  patchcore/               1_features, 2_patchs, 3_banque, 4_scores, 5_eval_officiel, 6_eval_v1, 7_essais
  cutpaste/                1_augmentations, 2_entrainement, 3_scores
  mahalanobis/             1_baseline
  resnet_finetune/         1_entrainement, 2_scores
src/
  commun/                  donnees.py (split, images), evaluation.py (AUROC, seuils, IC), gaussienne.py
  patchcore/patchcore.py  cutpaste/cutpaste.py  mahalanobis/mahalanobis.py
  resnet_finetune/finetune.py
figures/                   figures et tableaux de la présentation
scores/                    un fichier par méthode : path, split, label, collection, group_id, score
data/
  splits/v1/manifest.csv   split par pièce (une pièce physique dans un seul ensemble)
  csv/                     bank.csv, val.csv (split officiel, pour PatchCore)
  raw/                     images Kaggle (non fournies)
outputs/                   banques, figures, heatmaps (générés)
RESULTATS.md               tous les résultats
EXPLICATION.md             vue d'ensemble : méthodes, problèmes rencontrés, améliorations
explications/              une explication détaillée par méthode, avec le code important
```

Règle commune : chaque méthode écrit scores/<méthode>.csv au format ci-dessus, avec au moins les
ensembles val_ok et test. Le notebook comparaison.ipynb les lit tous et les évalue de la même façon.

Installation

```
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu128   (ou la version CPU)
pip install -r requirements.txt
```

Images : télécharger le dataset Kaggle et le placer ainsi (même structure que l'archive) :

```
data/raw/casting_data/casting_data/train/ok_front, def_front
data/raw/casting_data/casting_data/test/ok_front, def_front
data/raw/casting_512x512/casting_512x512/ok_front, def_front
```

Lancer

- notebooks/explo.ipynb, puis comparaison.ipynb (les scores sont déjà dans scores/).
- PatchCore : notebooks/patchcore/ dans l'ordre. Le 5 construit la banque du split officiel (environ 9 min
  sur GPU) et le 4 l'utilise ; le 6 construit les banques du split v1 (environ 10 min chacune) et écrit
  scores/patchcore*.csv. Les banques sont sauvegardées dans outputs/ et rechargées ensuite.
- CutPaste : notebooks/cutpaste/ dans l'ordre. Le 2 entraîne le réseau (plusieurs heures sur GPU, rapide = True
  pour un essai), le 3 écrit scores/cutpaste.csv. Les poids weights.pt d'origine de l'équipe se chargent aussi.
- Mahalanobis : notebooks/mahalanobis/1_baseline (quelques minutes), écrit scores/mahalanobis.csv.
- ResNet fine-tuné : notebooks/resnet_finetune/ dans l'ordre (GPU conseillé), écrit scores/resnet_finetune_<exp>.csv.
- Les notebooks se lancent depuis n'importe quel dossier du projet.

Résultats (split par pièce, test : 714 saines, 995 défectueuses)

| méthode | AUROC | IC 95 % |
|---|---|---|
| Mahalanobis | 0,824 | 0,519 – 0,935 |
| PatchCore | 0,924 | 0,749 – 0,980 |
| CutPaste scar | 0,933 | 0,809 – 0,979 |
| PatchCore + recadrage | 0,936 | 0,784 – 0,984 |
| CutPaste | 0,983 | 0,956 – 0,993 |

Sur le split officiel Kaggle, PatchCore atteint 0,9986, mais ce split a une fuite (photos des mêmes pièces
dans l'entraînement et dans le test). Détails, diagnostic et choix du seuil : RESULTATS.md.
