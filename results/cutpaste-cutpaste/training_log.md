# Journal d'entraînement — cutpaste-cutpaste (note)

`training_log.csv` est une version **nettoyée** du journal brut produit sur Google Colab (GPU Tesla T4, commit `a89c996`, anciennement `414753b` avant réécriture de l'historique ; `console.log` cite l'ancien numéro).
Le journal brut et `console.log` restent hors de Git, dans `runs/cutpaste-cutpaste-s2026/`.

## Déroulement

L'entraînement a été interrompu trois fois par Colab gratuit et repris depuis le dernier checkpoint (écrit toutes les 8 époques) :

| session | début | reprise depuis l'époque | dernière époque journalisée |
|---|---|---|---|
| 1 | 2026-12-08 18:50 | — | 111 |
| 2 | 2026-12-08 20:34 | 104 | 127 |
| 3 | 2026-12-08 20:53 | 120 | 168 (voir ci-dessous) |
| 4 | 2026-12-12 08:51 | 200 | 256 |

Le modèle final (`weights.pt`) est celui de l'époque 256, comme le prévoit la règle « dernière époque, aucune sélection ».

## Nettoyage appliqué

- **Doublons** (époques 105–111 et 121–127) : le code de ce commit ajoutait au journal sans retirer les époques postérieures
  au checkpoint (défaut corrigé ensuite dans `train.py`). Seule la **dernière** occurrence de chaque époque est conservée :
  c'est celle du parcours réellement suivi par le modèle final ; les autres ont été annulées par la reprise.
- **Époques 169 à 200 absentes** : le checkpoint de l'époque 200 existe, mais ces lignes ne figurent ni dans le journal ni
  dans `console.log`. Supposition : la session 3 a été coupée avant que Google Drive n'enregistre la fin de ces fichiers.
  Le trou est laissé tel quel ; les contrôles des époques 176 et 192 sont donc perdus.

Le journal n'est qu'un contrôle anti-raccourci : aucune métrique de `metrics.md` n'en dépend.

## Limite connue

À chaque reprise, le générateur aléatoire des augmentations repart de la graine : cet entraînement n'est pas reproductible
au bit près.
