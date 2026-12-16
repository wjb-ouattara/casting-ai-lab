ResNet18 fine-tuné : explication détaillée

Code : src/resnet_finetune/finetune.py. Notebooks : notebooks/resnet_finetune/1_entrainement, 2_scores.
Méthode codée par un membre de l'équipe (dossier Fine-Tuning), reprise ici sur le split par pièce.


1. L'idée en une phrase

On prend un ResNet18 qui sait déjà reconnaître des images (ImageNet) et on lui apprend à classer nos pièces
en saines ou défectueuses, avec de vrais exemples des deux.

C'est la seule méthode supervisée du projet : elle a besoin de vrais défauts étiquetés. Elle sert de point
de comparaison. Si un classifieur avec quelques défauts fait aussi bien que CutPaste ou PatchCore, les
méthodes sans défauts n'ont pas d'intérêt. Sinon, elles sont utiles quand les défauts sont rares.

Fine-tuning (ou apprentissage par transfert) : au lieu d'entraîner un réseau depuis zéro, on part d'un
réseau déjà entraîné sur autre chose et on n'ajuste que la fin. Ça demande beaucoup moins d'images et de
temps.


2. Le déroulé complet

| étape | ce qui se passe | fonction |
|---|---|---|
| 1 | train = toutes les pièces saines + N défauts de pool_def | choisir_train |
| 2 | ResNet18 ImageNet, dernière couche remplacée par 2 sorties | creer_modele |
| 3 | entraînement de la dernière couche (10 époques) | entrainer |
| 4 | à chaque époque : F1 sur la validation, on garde la meilleure | entrainer, predire |
| 5 | EAll_FT : on repart de EAll et on entraîne aussi layer4 | entrainer(degeler_layer4=True) |
| 6 | score = sortie défaut - sortie saine | scores |

Les expériences :

| nom | pièces saines | défauts | couches entraînées |
|---|---|---|---|
| E10 | 2428 | 10 | dernière couche |
| E50 | 2428 | 50 | dernière couche |
| E200 | 2428 | 200 | dernière couche |
| EAll | 2428 | 3585 | dernière couche |
| EAll_FT | 2428 | 3585 | layer4 + dernière couche, en partant de EAll |


3. Les parties de code importantes

3.1 Choisir les images du train

```python
def choisir_train(manifeste, nombre_defauts=None, graine=0):
    saines = sous_ensemble(manifeste, "train_ok")
    defauts = sous_ensemble(manifeste, "pool_def")
    if nombre_defauts is not None:
        defauts = defauts.sample(n=nombre_defauts, random_state=graine)
    return pd.concat([saines, defauts]).reset_index(drop=True)
```

- Toutes les pièces saines de train_ok (2428), plus nombre_defauts images tirées au hasard dans pool_def,
  la réserve de défauts du split v1 (3585). Avec None, on prend tous les défauts.
- pool_def ne contient aucune pièce du test : le réseau ne voit jamais une pièce qu'on lui demandera de
  juger.
- random_state=graine : le même tirage à chaque lancement.

3.2 Le modèle

```python
def creer_modele():
    modele = resnet18(weights=ResNet18_Weights.IMAGENET1K_V1)
    modele.fc = nn.Linear(512, 2)
    return modele
```

- Le ResNet18 se termine par une couche fc de 512 vers 1000 (les 1000 classes d'ImageNet). On la remplace
  par une couche de 512 vers 2 : sortie 0 = saine, sortie 1 = défectueuse.
- Cette nouvelle couche part de valeurs au hasard ; tout le reste garde les poids d'ImageNet.

3.3 Geler ou dégeler

```python
for parametre in modele.parameters():
    parametre.requires_grad = False
for parametre in modele.fc.parameters():
    parametre.requires_grad = True
if degeler_layer4:
    for parametre in modele.layer4.parameters():
        parametre.requires_grad = True
    optimiseur = torch.optim.Adam([
        {"params": modele.layer4.parameters(), "lr": 1e-5},
        {"params": modele.fc.parameters(), "lr": 1e-4},
    ])
else:
    optimiseur = torch.optim.Adam(modele.fc.parameters(), lr=1e-3)
```

- requires_grad = False gèle une couche : ses poids ne bougent plus.
- E10 à EAll : seule fc est entraînée (1026 nombres : 512 x 2 poids + 2 biais). Le réseau garde sa façon
  de décrire les images et apprend seulement à séparer les deux classes à partir de ses 512 features.
  Adam avec un taux de 0,001.
- EAll_FT : on dégèle aussi layer4, le dernier bloc du ResNet (environ 8 millions de poids). Les features
  elles-mêmes s'adaptent un peu aux pièces de fonderie. Taux d'apprentissage différents : très petit pour
  layer4 (0,00001), pour ne pas détruire ce qu'il a appris sur ImageNet, plus grand pour fc (0,0001).

3.4 La boucle d'entraînement

```python
for epoque in range(1, epoques + 1):
    modele.eval()
    modele.fc.train()
    if degeler_layer4:
        modele.layer4.train()
    ordre = generateur.permutation(len(chemins))
    for debut in range(0, len(ordre), taille_lot):
        indices = ordre[debut:debut + taille_lot]
        entrees = charger_lot(chemins[indices]).to(appareil)
        cibles = torch.from_numpy(classes[indices]).to(appareil)
        sorties = modele(entrees)
        perte = perte_fonction(sorties, cibles)
        optimiseur.zero_grad()
        perte.backward()
        optimiseur.step()
```

- modele.eval() puis fc.train() : les couches gelées restent en mode évaluation. C'est important pour les
  BatchNorm : en mode entraînement, elles recalculeraient leurs moyennes sur chaque lot de 16 images et
  changeraient les features, même gelées.
- permutation : les images sont mélangées à chaque époque, pour que les lots ne soient jamais les mêmes.
- Lots de 16 images, lues sur le disque au fur et à mesure (toutes les images ensemble ne tiennent pas en
  mémoire : 6013 images x 600 Ko).
- Une étape classique : calcul des sorties, perte (entropie croisée), gradients (backward), mise à jour des
  poids (step).

3.5 Choisir la meilleure époque

```python
predictions = predire(modele, list(validation["path"]))
f1 = f1_score(vrai_validation, predictions, zero_division=0)
...
if f1 > meilleur_f1:
    meilleur_f1 = f1
    torch.save(modele.state_dict(), fichier)
```

- Après chaque époque, on classe les images de validation (val_ok + val_def : 428 saines et 398
  défectueuses) et on calcule le F1 de la classe défaut.
- F1 = moyenne harmonique de la précision (parmi les alertes, combien sont de vrais défauts) et du rappel
  (parmi les défauts, combien sont trouvés). Il est bas si l'un des deux est bas.
- On sauve le modèle seulement quand le F1 s'améliore : à la fin, le fichier contient la meilleure époque.
- Ici c'est permis : la méthode est supervisée, elle a le droit de voir des défauts de validation. Le test,
  lui, n'est jamais utilisé.

3.6 Le score

```python
sorties = modele(entrees)
ecart = sorties[:, 1] - sorties[:, 0]
```

- Le modèle sort deux nombres par image (logits) : un pour « saine », un pour « défectueuse ».
- La probabilité de défaut (softmax) vaut 1 / (1 + exp(-(sortie défaut - sortie saine))). Elle grandit
  avec l'écart : classer les images par écart ou par probabilité donne le même ordre, donc la même AUROC.
- On prend l'écart plutôt que la probabilité car la probabilité arrive vite à 1,0000 pour beaucoup
  d'images : ces images deviennent ex aequo et on perd de l'information pour l'AUROC et le seuil.
- Avec ce score continu, le fine-tuning est évalué exactement comme les autres méthodes : seuil à 5 % de
  fausses alarmes sur val_ok, AUROC et intervalle de confiance sur le test.


4. Problèmes rencontrés et améliorations

4.1 La première version avait une fuite

La version d'origine (dossier Fine-Tuning) utilisait le split officiel de Kaggle :

- train et test officiels, images 300 seulement ;
- validation = 20 % du train, tirés au hasard image par image ;
- résultat sur le test officiel : EAll 98,9 % de bonnes réponses, EAll_FT 99,6 % (3 erreurs sur 715).

Mais on a mesuré que 98,1 % des images saines et 95,4 % des images défectueuses du test officiel viennent
d'une pièce déjà présente dans le train (autres photos de la même pièce). La validation avait la même fuite,
et elle servait à choisir l'époque. Ces chiffres mesurent surtout la capacité à reconnaître des pièces déjà
vues.

4.2 Ce qui a changé

| avant | maintenant |
|---|---|
| split officiel, images 300 seulement | split v1 par pièce, images 300 et 512 |
| validation tirée au hasard dans le train | val_ok + val_def, d'autres pièces |
| défauts du train officiel | défauts de pool_def, aucune pièce du test |
| la sortie est une classe (pas d'AUROC) | la sortie est un score continu |
| 6 scripts d'entraînement presque identiques | une seule fonction entrainer |
| évaluation propre à la méthode | évaluation commune (src/commun/evaluation.py) |

- Dans le code d'origine, evaluate_E10.py évaluait en fait E50 (mauvais nom d'expérience). Ça disparaît
  avec la fonction unique.
- Pour EAll_FT, le code d'origine passait tout le réseau en mode entraînement (BatchNorm comprises). Ici,
  seul layer4 passe en mode entraînement, les couches gelées restent vraiment gelées.


5. Résultats

Première version (split officiel, avec fuite), F1 et rappel des défauts sur la validation :

| expérience | rappel des défauts | F1 |
|---|---|---|
| E10 | 27,8 % | 0,435 |
| E50 | 60,9 % | 0,757 |
| E200 | 88,2 % | 0,937 |
| EAll | 98,9 % | 0,991 |

- Même avec la fuite, 10 défauts ne suffisent pas : le réseau dit presque toujours « saine ». Avec 10
  défauts pour 2300 saines, il a intérêt à toujours répondre « saine ».

Split v1 (seuil à 5 % de fausses alarmes sur val_ok, environ 10 minutes d'entraînement pour les 5 expériences) :

| expérience | défauts vus | AUROC test | IC 95 % | rappel | fausses alarmes |
|---|---|---|---|---|---|
| E10 | 10 | 0,910 | 0,839 – 0,948 | 74,9 % | 9,0 % |
| E50 | 50 | 0,963 | 0,916 – 0,985 | 87,1 % | 9,0 % |
| E200 | 200 | 0,982 | 0,951 – 0,993 | 94,6 % | 9,0 % |
| EAll | 3585 | 0,992 | 0,972 – 0,998 | 95,0 % | 3,6 % |
| EAll_FT | 3585 | 1,000 | 0,998 – 1,000 | 100 % | 9,9 % |

- Il faut environ 200 vrais défauts pour égaler CutPaste (0,983), qui n'en voit aucun.
- Avec 10 défauts : 0,910, sous PatchCore (0,936) et nettement sous CutPaste.
- Avec tous les défauts et layer4 dégelé : séparation parfaite du test. C'est possible parce que le réseau a vu
  3585 défauts de 327 pièces, des mêmes types que ceux du test.



6. Limites

- Il faut des défauts étiquetés, ce qui est rare et cher en usine. Le réseau ne reconnaît bien que les
  types de défauts qu'il a vus : un nouveau type de défaut peut passer inaperçu.
- Pas de rééquilibrage des classes : avec 10 défauts pour 2428 saines, la perte est dominée par les saines.
  Un poids plus fort sur la classe défaut serait une piste.
- Les défauts sont tirés image par image dans pool_def. Avec 10 images, on peut avoir plusieurs photos de
  la même pièce. Un tirage par pièce donnerait plus de variété.
- Une seule graine : la variation d'un tirage de défauts à l'autre n'est pas mesurée, alors qu'elle doit
  être forte pour E10.
- Pas d'augmentation des images (rotations, miroirs) pendant l'entraînement, contrairement à CutPaste.


7. Questions possibles

- Pourquoi geler presque tout le réseau ? Avec peu de défauts (E10, E50), entraîner 11 millions de poids
  ferait apprendre par cœur les quelques exemples. N'entraîner que fc limite ce risque.
- Pourquoi choisir l'époque sur la validation et pas le test ? Le test doit rester jamais vu ; sinon on
  choisit le modèle qui a de la chance sur le test et le chiffre final est trop optimiste.
- Pourquoi comparer une méthode supervisée à des méthodes sans défauts ? Pour savoir à partir de combien de
  défauts étiquetés il vaut mieux entraîner un classifieur que d'utiliser une méthode sans défauts.
