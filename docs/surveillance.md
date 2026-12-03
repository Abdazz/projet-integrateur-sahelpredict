# Surveillance du modèle en service (jalon J7)

**Ce qui peut se dégrader.** Les prix suivent des régimes (chocs de 2022, baisses de récolte précoces), le PAM peut
interrompre ou figer des relevés (cas de Dori), et le délai de publication varie (21 à 69 jours). Le modèle peut donc
perdre son avantage sur la référence sans que rien ne casse techniquement.

**Indicateurs, calculés chaque mois dès qu'un nouveau mois de prix est publié** (les prévisions affichées sont
archivées dans `reports/previsions_prospectives/` avec la date et le commit, puis comparées aux prix publiés) :

| Indicateur | Calcul | Seuil d'alerte | Action |
|---|---|---|---|
| Erreur du modèle | MAE glissante sur les 3 derniers mois de cibles publiés | plus de 30 FCFA/kg (test 2025-2026 : 21,7 ; pire pli de validation : 33) | analyse des erreurs par région et par céréale |
| Avantage sur la référence | MAE du modèle moins MAE de la naïve corrigée, sur 3 mois | positif 3 mois de suite | le tableau de bord repasse sur la naïve corrigée (règle de décision du J6) |
| Calibration de l'intervalle | part des prix dans l'intervalle à 80 % sur 3 mois | moins de 65 % ou plus de 95 % | recalcul des quantiles sur les erreurs récentes |
| Qualité des données | valeurs répétées 4 mois ou plus, marchés sans prix depuis 2 mois, retard de publication | toute nouvelle suite figée ; retard de 5 mois ou plus | marché retiré de l'affichage ; message « données trop anciennes » (déjà automatique) |
| Dérive des entrées | part des variables hors de l'intervalle [1 % ; 99 %] de l'apprentissage | plus de 10 % des lignes d'un mois | examen manuel avant diffusion |

**Procédure de réentraînement.** Une fois par an, après la publication des prix de septembre (fin de la campagne), ou
plus tôt si l'un des seuils ci-dessus est franchi : (1) `python src/telecharger_donnees.py` puis `python src/nettoyage.py` ;
(2) `python src/amelioration.py` pour refaire la validation croisée avec un pli de plus ; (3) appliquer la règle de
décision du J6 (en moyenne et sur au moins 4 plis sur 7, sinon affichage de la référence) ; (4) avancer
`FIN_APPRENTISSAGE` dans `src/entrainer.py`, relancer `python src/entrainer.py` et `python -m pytest` ; (5) nouvelle version
(étiquette Git `v1.x`), fiche du modèle mise à jour, note dans le journal de bord. Le responsable modélisation
(H. MAHAMAT) déclenche la procédure ; la relecture est faite par un autre membre avant la mise en service.
