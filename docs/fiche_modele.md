# Fiche du modèle SahelPredict, version 1.0

Version lisible de `modeles/fiche_modele.json` (produite par `python src/entrainer.py`, qui fait foi pour les chiffres).

| Rubrique | Contenu |
|---|---|
| Tâche | Prix de détail (FCFA/kg) du mil, du sorgho blanc et du maïs blanc au mois o + h, o étant le dernier mois publié par le PAM ; h = 3 (cœur) ou 4 ; 40 marchés, 13 anciennes régions sauf le Sahel |
| Utilisateurs et décision | Analystes de la sécurité alimentaire (ONG, PAM, SONAGESS) : inscrire ou non un marché dans la programmation du mois suivant |
| Modèle | Moyenne à poids égaux (fixés à l'avance) d'un HistGradientBoostingRegressor résiduel (scikit-learn 1.9.1) et de la naïve corrigée de la saisonnalité |
| Entrées | Variations passées du prix (1, 3, 6, 12 mois), écarts à la moyenne régionale et nationale, variation régionale, prix relatifs des deux autres céréales, saison, écart et variation des 3 marchés voisins, céréale, région ; toutes connues au mois o |
| Données | PAM, « Burkina Faso - Food Prices » (HDX, CC BY-IGO), janvier 2015 à octobre 2026 ; `data/processed/prix_cereales_mensuels.csv`, empreinte SHA-256 dans la fiche JSON |
| Apprentissage | Cibles jusqu'à septembre 2026 ; le lot final (cibles publiées ensuite) n'est pas utilisé : réservé au rapport final |
| Choix | Règle écrite avant le J6 : battre la naïve corrigée en validation croisée (7 plis annuels), en moyenne et sur au moins 4 plis ; remplie (23,68 contre 24,09 FCFA/kg, 6 plis sur 7 ; à 4 mois 27,57 contre 28,10, 6 plis sur 7) |
| Performance sur le test (octobre 2025 à septembre 2026, seconde utilisation déclarée) | MAE à 3 mois 21,67 FCFA/kg [17,80 ; 26,88], naïve corrigée 22,91, naïve 24,43 ; gain sur la naïve corrigée 1,24 [0,42 ; 2,13] ; à 4 mois 26,75 contre 28,19 |
| Contrôle sur le lot final (cibles d'octobre 2026, lu une seule fois le 10/12/2026) | À 3 mois, 112 cas : MAE 43,22 FCFA/kg contre 42,81 pour la naïve corrigée et 39,17 pour la naïve ; le modèle ne bat pas la référence sur ce premier contrôle, marqué par une hausse des prix (mil : de 251 à 306 FCFA/kg entre juillet et octobre 2026) |
| Intervalle à 80 % | Quantiles 10 % et 90 % des erreurs log de validation, par céréale ; couverture sur le test 81,7 %, largeur moyenne 79 FCFA/kg |
| Alerte | Hausse prévue de plus de 5,5 % (h = 3) ou 6,5 % (h = 4), seuils fixés en validation ; sur le test, rappel 45 % [32 ; 60] des hausses de plus de 20 %, précision 9,8 % [6,4 ; 14,6] |
| Limites | Sahel non couvert ; chocs et baisses de récolte précoces mal anticipés ; intervalle large ; critère technique initial du J2 (MAE au plus 0,85 fois la naïve) non atteint ; aucune prévision au-delà de 4 mois |
| Usage prévu | Aide à la préparation de la réunion mensuelle ; diffusion réservée aux acteurs humanitaires ; ne remplace pas l'avis de l'analyste ni les enquêtes de terrain |
| Surveillance | `docs/surveillance.md` : erreur glissante, avantage sur la référence, calibration, qualité des données ; réentraînement annuel |
