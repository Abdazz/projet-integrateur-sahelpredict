# Identité visuelle de SahelPredict

Décidée avec l'équipe le 10/12/2026, lors du cadrage de la plateforme web (voir
`docs/superpowers/specs/2026-12-10-plateforme-web-design.md`).

## Logo : le soleil-histogramme

Un soleil se lève sur la ligne d'horizon plate du Sahel. Ses rayons indigo, de longueurs inégales, sont les prix
relevés mois après mois, comme les barres d'un graphique ; la ligne d'horizon est aujourd'hui, le dernier mois publié ;
le dernier rayon, plus long et ocre, dépasse ce qui a été mesuré : c'est la prévision.

Phrase de présentation : « Sur l'horizon du Sahel, les données d'hier éclairent les prix de demain. »

Les rayons restent courts, peu nombreux et de longueurs inégales, pour se lire comme des barres de graphique et non
comme le motif à seize bandes du drapeau japonais du « soleil levant ».

## Fichiers (`logo/`)

| Fichier | Usage |
|---|---|
| `logo_horizontal_clair.svg` / `_sombre.svg` | en-tête du site, documents, diapositives (fond clair / fond sombre) |
| `logo_horizontal_noir.svg` / `_blanc.svg` | impression en une couleur, fonds photographiques |
| `symbole_clair.svg` / `_sombre.svg` / `_noir.svg` / `_blanc.svg` | symbole seul, à partir de 40 px de large |
| `symbole_petit_clair.svg` / `_sombre.svg` | symbole simplifié (3 rayons épais), en dessous de 40 px |
| `icone_app.svg`, `icone_app_1024.png` | icône d'application (carré plein, l'arrondi est appliqué par le système) |
| `icone_app_arrondie.svg`, `icone_app_512.png`, `icone_app_192.png` | icône web (manifeste, écran d'accueil) |
| `icone_app_android_premier_plan.svg` | premier plan de l'icône adaptative Android (fond : indigo #2E3A87) |
| `icone_petite_arrondie.svg`, `favicon_32.png`, `favicon_16.png` | onglet du navigateur |

Régénérer : `python docs/identite/generer_logo.py docs/identite/logo` (dépendance : fontTools). Le nom est converti en
contours à partir de Noto Sans (licence SIL OFL 1.1) : « Sahel » en gras, « Predict » en normal. Les PNG sont exportés
à partir des SVG. Planche de contrôle : `planche_logo.png`.

Règles : ne pas déformer, ne pas changer les couleurs, ne pas ajouter d'ombre ; laisser autour du logo une marge au
moins égale à la hauteur du disque du soleil.

## Couleurs de l'interface

| Rôle | Mode clair | Mode sombre |
|---|---|---|
| Marque (logo, boutons, liens, éléments actifs) | indigo #2E3A87 | indigo clair #9AA6FF |
| Prévision (accent du logo, trait de la courbe prévue) | ocre #D08A1E | ocre #F0B04A |
| Texte principal | #1B1F33 | #E7E9F3 |
| Fond | #FFFFFF | #12141D |

Contrastes mesurés (norme WCAG) : indigo sur blanc 10,1 ; texte sur blanc 16,3 ; indigo clair sur fond sombre 8,1 ;
texte sur fond sombre 15,2 ; ocre sur fond sombre 9,6. **L'ocre sur fond blanc n'atteint que 2,9 : en mode clair, il
ne porte jamais de texte** et reste réservé aux éléments graphiques épais (rayon du logo, trait de prévision).

## Couleurs des données

La couleur de marque ne code jamais une donnée, et l'échelle des prix n'emprunte pas les couleurs du Cadre Harmonisé
(vert, jaune, orange, rouge), que les analystes associent aux phases d'insécurité alimentaire.

| Variation prévue | Couleur (clair) | Couleur (sombre) |
|---|---|---|
| baisse (moins de -2 %) | gris #8A949B | gris #8A949B |
| stable (de -2 % à +2 %) | gris clair #C9CED2 | gris #4A5160 |
| hausse sans alerte | sable #EBCB8B | sable #C9A766 |
| alerte | brique #A63A1E | brique claire #E0745A |

L'alerte suit la règle du modèle en service (`modeles/fiche_modele.json`) : hausse prévue, entre le dernier prix publié
et la prévision, de plus de 5,5 % à 3 mois et de plus de 6,5 % à 4 mois (seuils fixés en validation pour repérer les
hausses réelles de plus de 20 %). Le sens de la variation est toujours aussi donné par ▲ ou ▼ et par le pourcentage :
aucune information ne repose sur la couleur seule.
