# Splits v1 — figés

Générés par `python -m casting_lab.data.make_splits` à partir de `data/reports/phase0/inventory.csv`
(MD5 `9398a473a16d32aba19ff8c926d1468b`), graine **2026**. Ne pas modifier à la main : une nouvelle version = un nouveau dossier.

## Règles

- Les groupes viennent de la phase 0 (règle permissive : fusionner à tort deux pièces est sans danger, les séparer crée une fuite).
- Un groupe n'appartient qu'à un seul ensemble. Contrôle : **0** groupe(s) dans plusieurs ensembles.
- Test ≈ 20 % des images de chaque étiquette ; Val-OK ≈ 15 % des OK restantes ; Val-DEF ≈ 10 % des défectueuses restantes.
- Test contient toutes les images de ses groupes, collections 300 et 512 confondues.
- Les groupes trop gros pour tenir dans Test ou Val sont restés dans Train-OK / Pool-DEF (biais de sélection documenté).
- Exclus : 100 images (4 groupes à étiquettes mixtes, erreurs d'étiquette possibles) :
  group_id [323, 335, 341, 344].

## Effectifs

| ensemble | images | groupes | groupes effectifs | plus grand groupe | OK | déf. | 300×300 | 512×512 |
|---|---|---|---|---|---|---|---|---|
| train_ok | 2428 | 69 | 11.8 | 316 | 2428 | 0 | 2141 | 287 |
| val_ok | 428 | 12 | 2.2 | 280 | 428 | 0 | 355 | 73 |
| pool_def | 3585 | 327 | 113.4 | 138 | 0 | 3585 | 2998 | 587 |
| val_def | 398 | 29 | 12.2 | 59 | 0 | 398 | 344 | 54 |
| test | 1709 | 128 | 19.2 | 318 | 714 | 995 | 1410 | 299 |

**Limite importante.** « Groupes effectifs » = (Σ tailles)² / Σ tailles². Les images saines se concentrent dans quelques
très gros groupes (pièces sans défaut, que la structure commune du moule fait fusionner) : Val-OK et la partie OK du test
reposent sur très peu de pièces indépendantes. Le seuil à FPR cible et l'AUROC doivent donc être accompagnés d'intervalles
de confiance par bootstrap **par groupe**. Forcer les gros groupes en entraînement a été testé (plafonds 50, 100, 150 images) :
le test OK reste autour de 5 à 6 groupes effectifs, en perdant des images ; la règle n'a donc pas été retenue.

## Usage

- **Test** : évaluateur seulement, à la fin, avec des seuils déjà fixés. Personne ne le regarde pour régler quoi que ce soit.
- **Val-OK** : seuils à FPR cible (1 % et 5 %) et early stopping des méthodes sans défaut.
- **Val-DEF** : early stopping du ResNet18 supervisé uniquement (ces défauts comptent dans k s'ils servent au seuil).
- **Pool-DEF** : tirages des k défauts réels, **par groupe**.
- Les intervalles de confiance sur le test sont calculés par **bootstrap par groupe** (peu de pièces indépendantes, surtout pour les OK).
