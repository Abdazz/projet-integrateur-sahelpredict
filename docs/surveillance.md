# Surveillance du modèle en service (jalon J7)

**Ce qui peut se dégrader.** Les prix suivent des régimes (chocs de 2022, baisses de récolte précoces), le PAM peut
interrompre ou figer des relevés (cas de Dori), et le délai de publication varie (21 à 69 jours). Le modèle peut donc
perdre son avantage sur la référence sans que rien ne casse techniquement.

**Indicateurs, calculés chaque mois dès qu'un nouveau mois de prix est publié** (les prévisions affichées sont
archivées dans `reports/previsions_prospectives/` avec la date et le commit, puis comparées aux prix publiés) :

| Indicateur | Calcul | Seuil d'alerte | Action |
|---|---|---|---|
| Erreur du modèle | MAE glissante sur les 3 derniers mois de cibles publiés | plus de 30 FCFA/kg (test 2025-2026 : 21,7 ; pire pli de validation, 2021-2022 : 33,1) | examen décrit ci-dessous |
| Avantage sur la référence | MAE du modèle moins MAE de la naïve corrigée, sur 3 mois | positif 3 mois de suite | le tableau de bord repasse sur la naïve corrigée (règle de décision du J6) |
| Calibration de l'intervalle | part des prix dans l'intervalle à 80 % sur 3 mois | moins de 65 % ou plus de 95 % | recalcul des quantiles sur les erreurs récentes |
| Qualité des données | valeurs répétées 4 mois ou plus, marchés sans prix depuis 2 mois, retard de publication | toute nouvelle suite figée ; retard de 5 mois ou plus | marché retiré de l'affichage ; message « données trop anciennes » (déjà automatique) |
| Dérive des entrées | part des variables hors de l'intervalle [1 % ; 99 %] de l'apprentissage | plus de 10 % des lignes d'un mois | examen manuel avant diffusion |

**Seuil d'erreur volontairement bas (précision du 11/12/2026).** Le seuil de 30 FCFA/kg est inférieur à l'erreur du pire pli de
validation (33,1 FCFA/kg pour le modèle retenu, 34,0 pour la naïve corrigée, cibles d'octobre 2021 à septembre 2022 ;
`reports/amelioration/resultats_j6.json`) : il se déclenchera lors d'une année de choc comme 2021-2022. C'est voulu : une
année de choc doit déclencher un examen, même si le modèle n'y est pas en faute. Sur le seul mois du lot final (cibles d'octobre
2026), l'erreur atteint déjà 43,2 FCFA/kg. L'analyste fait alors, dans l'ordre : (1) vérifier les données du mois (valeurs figées, ruptures,
relevés manquants, retard de publication) avant de mettre en cause le modèle ; (2) comparer l'erreur du modèle à celle de la
naïve corrigée sur les mêmes mois : si les deux montent ensemble, c'est le marché qui a changé, pas le modèle ; (3) laisser
jouer la règle automatique de l'avantage sur la référence (retour à la naïve corrigée si le modèle fait moins bien 3 mois de
suite) ; (4) ne pas réentraîner dans l'urgence sur quelques mois de choc : le réentraînement suit la procédure ci-dessous et
la règle de décision du J6 ; (5) noter l'épisode dans le journal de bord et le signaler aux utilisateurs, en rappelant que
l'intervalle à 80 % ne couvre pas un choc (44,6 % sur le lot final).

**Procédure de réentraînement.** Une fois par an, après la publication des prix de septembre (fin de la campagne), ou
plus tôt si l'un des seuils ci-dessus est franchi : (1) `python src/telecharger_donnees.py` puis `python src/nettoyage.py` ;
(2) `python src/amelioration.py` pour refaire la validation croisée avec un pli de plus ; (3) appliquer la règle de
décision du J6 (en moyenne et sur au moins 4 plis sur 7, sinon affichage de la référence) ; (4) avancer
`FIN_APPRENTISSAGE` dans `src/entrainer.py`, relancer `python src/entrainer.py` et `python -m pytest` ; (5) nouvelle version
(étiquette Git `v1.x`), fiche du modèle mise à jour, note dans le journal de bord. Le responsable modélisation
(H. MAHAMAT) déclenche la procédure ; la relecture est faite par un autre membre avant la mise en service.
