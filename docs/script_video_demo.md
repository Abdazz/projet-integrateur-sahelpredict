# Script de la vidéo de démonstration (2 minutes au plus)

À enregistrer par un membre de l'équipe (capture d'écran avec voix), après `streamlit run app/interface.py`
et `uvicorn src.api:app --port 8000` (variable `SAHELPREDICT_CLE_API` définie) lancés dans deux terminaux.

| Temps | À l'écran | À dire |
|---|---|---|
| 0:00 à 0:15 | Page de connexion | « SahelPredict aide l'analyste de la sécurité alimentaire à préparer la réunion mensuelle de programmation. L'accès est protégé par mot de passe. » |
| 0:15 à 0:40 | Tableau de bord : mois programmé, horizon, alertes, tableau | « La réunion de décembre programme janvier. Le dernier mois publié par le PAM est octobre : la prévision porte donc à 3 mois. Pour chacun des 40 marchés et des 3 céréales : dernier prix, prévision, intervalle à 80 %, alerte. » |
| 0:40 à 1:05 | Détail d'une série (graphique, losange orange) | « Pour une série, on voit l'historique, la prévision et son intervalle, et le repère de la naïve corrigée de la saisonnalité, que le modèle bat en validation et sur le test : 21,7 contre 22,9 FCFA/kg. » |
| 1:05 à 1:20 | Saisir un mois de réunion trop éloigné (5 mois après le dernier mois publié) | « Si les données sont trop anciennes, aucune prévision n'est affichée. » |
| 1:20 à 1:40 | Navigateur sur http://localhost:8000/docs, bouton Authorize (clé d'API), requête /predire, puis requête avec le marché Dori | « La même prévision est disponible par API. Une demande invalide, ici un marché non couvert, est refusée avec un message clair. » |
| 1:40 à 2:00 | Terminal : `python -m pytest` (13 tests verts) | « Le modèle se reconstruit avec une commande, et 13 tests vérifient les entrées, la cohérence des variables et l'absence de fuite. Limites : pas de couverture du Sahel, intervalle large, alertes à confirmer par l'analyste. » |
