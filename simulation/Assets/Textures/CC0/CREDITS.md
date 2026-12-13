# Textures CC0 de la simulation

Source : ambientCG (https://ambientcg.com), téléchargées le 12 décembre 2026 en version 1K-JPG.
Licence : **Creative Commons CC0 1.0 Universal** (domaine public), d'après https://ambientcg.com/license,
qui autorise la copie, la modification et la redistribution, sans attribution obligatoire.

| Matériau ambientCG | Lien | Usage dans la scène |
| --- | --- | --- |
| Rubber004 | https://ambientcg.com/a/Rubber004 | bande du tapis |
| Concrete048 | https://ambientcg.com/a/Concrete048 | sol de l'atelier |
| Metal009 | https://ambientcg.com/a/Metal009 | acier brossé (rails, pieds, vérin, bacs, piliers) |
| Metal027 | https://ambientcg.com/a/Metal027 | métal peint (potence bleue, pièces en acier sombre) |
| PaintedPlaster017 | https://ambientcg.com/a/PaintedPlaster017 | mur du fond |

## Modifications apportées

Seules deux cartes par matériau sont conservées :

- `*_Gris.jpg` : carte de couleur convertie en niveaux de gris, luminosité moyenne recentrée (0,80 à 0,85) et
  contraste ajusté par matériau (renforcé pour le sol et le tapis, réduit pour le mur et le métal peint). La couleur finale vient de la teinte du matériau Unity (palette de la plateforme).
- `*_NormalGL.jpg` : carte de normales au format OpenGL (convention Unity), recompressée en JPEG, sans autre changement.

Les autres fichiers des archives (rugosité, déplacement, occlusion, fichiers .blend, .usdc, .mtlx, .tres) ne sont pas utilisés.
