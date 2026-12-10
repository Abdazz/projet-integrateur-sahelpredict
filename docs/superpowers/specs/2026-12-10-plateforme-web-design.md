# Plateforme SahelPredict : refonte de l'interface web, mise en ligne, application mobile

Document de cadrage, rédigé le 10/12/2026 à partir des échanges avec A. A. ZOROM (chef de projet). Il fait suite au
prototype du jalon J7 (étiquette Git `v1.0` : tableau de bord Streamlit `app/interface.py`, API FastAPI `src/api.py`).
Statut : **à approuver** avant tout développement.

## 1. Intention

Le prototype J7 prouve que la chaîne fonctionne (données PAM, modèle, prévision, alerte), mais son interface est une
page Streamlit unique : une barre latérale, quatre chiffres, un grand tableau et un graphique. L'équipe veut passer à
une **plateforme aboutie**, en visant la perfection : moderne, captivante, intuitive et très belle, offrant le plus de
fonctionnalités utiles possible, accessible en ligne aux seuls acteurs humanitaires, puis déclinée en application mobile.

Le travail se découpe en trois projets, menés dans cet ordre :

1. **la refonte de l'interface web** (objet principal de ce document) ;
2. **la mise en ligne** (hébergement, nom de domaine, courriels, sauvegardes, formalités) ;
3. **l'application mobile**, qui réutilise l'API et la charte de la plateforme web.

Les projets 2 et 3 feront chacun l'objet d'un court cadrage complémentaire ; leurs contraintes connues sont fixées ici
(sections 9 et 10) pour que la refonte ne les ferme pas.

**Décisions du 10/12/2026** : la plateforme n'est **pas** destinée à la soutenance (le prototype J7 reste le livrable
présenté) ; il n'y a donc pas d'échéance imposée, et les lots 1 à 3 sont menés dans l'ordre, sans en sacrifier la
qualité. Pendant les lots 1 à 3, la plateforme tourne en **démonstration locale** (Docker Compose sur la machine de
l'équipe) ; aucun hébergement avant le projet 2. La carte et les filtres utilisent d'abord les **13 anciennes régions**
des données du PAM.

## 2. Utilisateurs

| Profil | Qui | Ce qu'il vient faire |
|---|---|---|
| Analyste (utilisateur principal) | analyste sécurité alimentaire au PAM, dans une ONG, à la SONAGESS | préparer chaque mois la réunion de programmation : quels marchés inscrire pour le mois suivant |
| Responsable de programme | chef de programme, coordinateur | vue d'ensemble par région, document à présenter en réunion |
| Administrateur | l'équipe SahelPredict | valider les comptes, publier chaque mois les données et prévisions, surveiller la fiabilité |

Décision de l'équipe (J2, confirmée le 10/12/2026) : la diffusion est réservée aux acteurs humanitaires. Elle est assurée
par un **système d'authentification** avec validation des comptes par un administrateur.

## 3. Parcours de référence : l'analyste, le lundi avant la réunion

1. Il se connecte et arrive sur la page **« Réunion de décembre : prévisions pour janvier 2027 »**, qui indique le dernier
   mois publié, l'horizon de prévision (3 ou 4 mois) et, dans un bandeau, si l'outil affiche le modèle ou la règle de
   référence (section 7).
2. Il voit une **carte du Burkina** : les 40 marchés colorés selon la variation prévue, les alertes mises en avant.
3. Il parcourt la **liste des marchés à surveiller**, triée par priorité, filtrable par région et par céréale.
4. Il ouvre la **fiche d'un marché** : historique des prix, prévision avec son intervalle et la référence, les trois
   céréales côte à côte, les marchés voisins, la qualité des données (valeurs figées, trous).
5. Il **coche les marchés à inscrire** dans la programmation, avec une note s'il le souhaite.
6. Il **repart avec une note de réunion** en PDF et un tableau Excel.
7. S'il veut savoir s'il peut faire confiance à l'outil, il consulte **le suivi des prévisions passées** : ce qui avait été
   prévu, ce qui s'est réalisé.

## 4. Fonctionnalités, par lots

### Lot 1 : le parcours de l'analyste et l'authentification

**Comptes et accès**
- Demande d'accès : nom, organisation, fonction, courriel professionnel, motif ; le compte reste inactif tant qu'un
  administrateur ne l'a pas validé. Aucune inscription libre.
- Connexion par courriel et mot de passe ; réinitialisation du mot de passe par courriel ; déconnexion de toutes les
  sessions ; limitation des tentatives de connexion.
- Rôles : **utilisateur** (analyste et responsable de programme, mêmes droits) et **administrateur**.
- Page « Mon compte » : modifier ses informations, son mot de passe, sa préférence de thème ; demander la suppression
  de son compte.

**Accueil « Ma réunion du mois »**
- Mois de la réunion (le mois courant par défaut, modifiable), mois cible, dernier mois publié, horizon (3 ou 4 mois) ;
  si l'horizon dépasse 4 mois : message « données trop anciennes » et aucune prévision affichée (règle du J2).
- Chiffres clés : nombre d'alertes, marchés suivis, variation moyenne prévue par céréale.
- Bandeau de confiance (section 7).
- Carte et liste « À surveiller » (ci-dessous), en aperçu.

**Carte**
- Contours du Burkina et des régions ; 40 marchés en points colorés selon l'échelle des données (section 8) ; anneau
  pour les alertes ; survol ou toucher : marché, céréale, dernier prix, prévision, variation ; clic : fiche.
- Choix de la céréale affichée ; mention explicite que la région du Sahel n'est pas couverte (Dori écarté pour prix
  figés).

**Liste des marchés**
- Tableau de toutes les prévisions du mois : marché, région, céréale, dernier prix, prévision, intervalle à 80 %,
  variation, alerte, qualité des données.
- Tri (variation, alerte, largeur de l'intervalle, nom), filtres (région, céréale, alertes seulement), recherche.

**Fiche d'un marché**
- Graphique de l'historique (2015 à aujourd'hui, avec zoom sur les 24 derniers mois) prolongé par la prévision, son
  intervalle à 80 % et la référence (naïve corrigée de la saisonnalité).
- Les trois céréales du marché côte à côte ; horizons 3 et 4 mois.
- Marchés voisins (les plus proches géographiquement) et leur variation prévue.
- Qualité des données : valeurs figées neutralisées, mois manquants, variations suspectes signalées au J3.
- Prévisions passées pour ce marché : prévu, réalisé, erreur (dès que des prévisions archivées existent).

**Sélection et note de réunion**
- Ajouter ou retirer un marché (et une céréale) de « Ma sélection du mois », avec une note libre par ligne.
- Export **PDF** de la note de réunion : en-tête SahelPredict, mois, horizon, bandeau de confiance, carte, tableau des
  marchés sélectionnés avec prévisions et intervalles, notes, avertissement sur les limites, sources.
- Export **Excel** de la sélection et de la liste complète.
- La sélection est personnelle et conservée d'un mois sur l'autre (historique des sélections passées).

**Synthèse régionale**
- Par région et par céréale : nombre d'alertes, variation moyenne prévue, marchés concernés ; c'est la vue du
  responsable de programme, accessible à tous les utilisateurs.

**Méthode et limites**
- Page de transparence : source des données (PAM, licence CC BY-IGO, attribution obligatoire), marchés retenus,
  horizon et calendrier de publication, modèle (Gradient Boosting résiduel combiné à la naïve corrigée), performances
  (validation, test, lot final d'octobre 2026, y compris son résultat négatif), signification de l'intervalle et de
  l'alerte, ce que l'outil ne fait pas.
- Mentions légales et politique de confidentialité (section 9).

**Thème**
- Modes clair et sombre, bouton ☀ / ☾ dans l'en-tête ; au premier passage, le mode suit le réglage du système ; le
  choix est mémorisé.

### Lot 2 : administration et suivi de la fiabilité

**Suivi des prévisions (pour tous les utilisateurs)**
- Prévisions archivées de chaque publication comparées aux prix publiés ensuite : erreur par mois, par région, par
  céréale ; comparaison avec la référence ; couverture de l'intervalle ; alertes justes et manquées.
- Ce suivi reprend les indicateurs de `docs/surveillance.md` et alimente le bandeau de confiance.

**Administration**
- Demandes d'accès : valider, refuser (avec motif) ; comptes : désactiver, réactiver, changer de rôle.
- **Publication mensuelle** en étapes contrôlées : (1) télécharger les données du PAM ; (2) nettoyer ; (3) contrôles de
  qualité (valeurs figées, marchés sans prix, retard, dérive des entrées, selon `docs/surveillance.md`) ; (4) calculer
  les prévisions ; (5) relecture par l'administrateur ; (6) publication. Une publication est datée, versionnée,
  immuable, et liée au commit et aux empreintes du modèle et des données.
- Tableau de surveillance : les cinq indicateurs de `docs/surveillance.md` et leurs seuils.
- Journal d'audit : connexions, validations de comptes, publications, changements de rôle.

### Lot 3 : notifications et confort

- Notification par courriel (puis WhatsApp si un service adapté est retenu) quand une nouvelle publication est en ligne,
  avec le nombre d'alertes sur les marchés suivis.
- Marchés « favoris » suivis par l'utilisateur.
- Mode hors ligne partiel (dernière publication consultable sans connexion), d'abord dans l'application mobile.

## 5. Objectifs, non-objectifs, anti-objectifs

**Objectifs**
- Un analyste prépare sa réunion (de la connexion au PDF) en moins de 15 minutes, sans formation.
- Une interface belle et soignée dans les deux modes, utilisable dès 360 px de large (téléphone).
- Rapide avec une connexion lente : page d'accueil utilisable en moins de 3 secondes sur une connexion 3G simulée ;
  score Lighthouse mobile d'au moins 90 en performance et 95 en accessibilité (mesurés en local pendant les lots 1 à 3,
  puis sur l'hébergement au projet 2).
- Accessibilité WCAG 2.2 niveau AA.

**Non-objectifs**
- Accès public ou inscription libre.
- Décision automatique : l'outil éclaire, l'analyste décide.
- Prévisions au-delà de 4 mois, autres céréales, prix de gros.
- La région du Sahel tant qu'aucune donnée fiable n'existe.
- Langues nationales (mooré, dioula, fulfuldé) dans les lots 1 à 3 : le français seul.

**Anti-objectifs : ce qui serait un échec même si tout fonctionne**
- Une interface si séduisante qu'elle masque l'incertitude ou fait paraître le modèle plus fiable qu'il ne l'est.
- Une alerte présentée comme une certitude, ou une prévision affichée sans son intervalle et sa référence.
- Des couleurs qui se lisent comme les phases du Cadre Harmonisé.
- Une plateforme lente ou lourde au point d'être inutilisable sur le terrain.

## 6. Contraintes

- **Modèle et évaluation** : l'interface consomme le modèle existant (`src/predire.py`, `modeles/`) sans en changer la
  logique (seules des modifications additives et rétrocompatibles sont permises, section 12).
  Ne jamais relancer `src/evaluation.py`, `src/evaluation_j6.py`, `entrainement.main()` ni `src/bilan_final.py`
  (ils réécrivent le journal ou relisent des données d'évaluation à usage unique).
- **Honnêteté** : la règle de décision du J6 et la procédure de `docs/surveillance.md` s'appliquent (section 7).
- **Données** : PAM, licence CC BY-IGO ; attribution affichée sur la plateforme et dans les exports.
- **Découpage administratif** : depuis le Conseil des ministres du 2 juillet 2025, le Burkina compte 17 régions (et non
  plus 13), avec de nouveaux noms ; les données du PAM utilisent encore les 13 anciennes régions. Décision : les 13
  anciennes régions d'abord ; les 17 régions viendront plus tard comme couche d'affichage, après vérification du
  rattachement de chaque marché dans le texte officiel. Le modèle garde les 13 régions en entrée.
- **Données personnelles** : avec des comptes nominatifs, la plateforme traite des données personnelles au sens de la
  loi n° 037-2026/ALP du 3 août 2026 ; l'autorité de contrôle est l'ARCOD. Formalité à accomplir avant l'ouverture
  réelle des comptes ; conditions d'un hébergement hors du Burkina à vérifier dans la loi (section 9).
- **Langue et rédaction** : français ; noms de modèles en anglais (Random Forest, Gradient Boosting, Ridge) ; aucun
  tiret cadratin ni demi-cadratin dans les textes, le code et la documentation.
- **Dépôt** : la nouvelle plateforme vit dans le même dépôt ; le prototype J7 (`app/`, `src/api.py`, ses 13 tests)
  reste intact et fonctionnel, c'est le livrable noté du J7.
- **Équipe** : travail sur branches et pull requests ; ne jamais créer de commit au nom de S. KINDO ou H. MAHAMAT.

## 7. Bandeau de confiance et règles d'affichage

Le bandeau est permanent sur l'accueil, la liste, la fiche et la note PDF. Il est calculé à chaque publication, à
partir du suivi des prévisions archivées.

**Définitions** (proposition, à valider) :
- **Mois de suivi** : un mois cible dont le prix est publié et pour lequel une prévision avait été **archivée avant**
  cette publication. Le suivi commence avec les prévisions archivées le 03/12/2026 (`reports/previsions_prospectives/`,
  origines août à octobre 2026, cibles novembre 2026 à janvier 2027). Le lot final (cibles d'octobre 2026) est une
  évaluation unique : il figure sur la page Méthode mais ne compte pas dans le suivi.
- **Avantage du mois** : MAE du modèle moins MAE de la naïve corrigée, sur tous les marchés et céréales de ce mois cible,
  **à 3 mois** (horizon principal). Le suivi de l'horizon 4 mois est affiché sur la page de suivi mais ne pilote pas le
  bandeau.

**États et grandeur affichée** :

| État | Condition | Prévision affichée | Message (à affiner) |
|---|---|---|---|
| Suivi insuffisant | moins de 3 mois de suivi | modèle (règle de décision du J6) | « Fiabilité récente en cours de mesure. Au premier contrôle (octobre 2026), le modèle a fait légèrement moins bien que la référence : voir la page Méthode. » |
| Modèle affiché | 3 mois de suivi ou plus, et pas 3 avantages positifs consécutifs | modèle | « Prévisions du modèle SahelPredict. Erreur moyenne sur les 3 derniers mois : X FCFA/kg (référence : Y). » ; si le dernier ou les deux derniers mois sont défavorables : « sous surveillance ». |
| Référence affichée | avantage positif 3 mois de suite (`docs/surveillance.md`) | naïve corrigée de la saisonnalité | « Le modèle fait moins bien que la règle de référence depuis 3 mois : la plateforme affiche la référence. » |
| Retour au modèle | depuis l'état « Référence affichée », avantage négatif 3 mois de suite, ou après un réentraînement validé (procédure de `docs/surveillance.md`) | modèle | message de l'état « Modèle affiché » |
| Données trop anciennes | horizon de 5 mois ou plus | aucune | « Les derniers prix publiés datent de trop longtemps : aucune prévision n'est affichée. » |

Toute prévision affichée l'est avec son intervalle à 80 % et la valeur de l'autre méthode (référence ou modèle). En
mode modèle, l'alerte suit la règle de `modeles/fiche_modele.json` (hausse prévue de plus de 5,5 % à 3 mois, de plus de
6,5 % à 4 mois, seuils fixés pour repérer les hausses réelles de plus de 20 %). **En mode référence**, l'intervalle et
le seuil d'alerte sont ceux de la naïve corrigée : quantiles à 10 % et 90 % de ses erreurs relatives et seuil choisi
par la même règle qu'au J5, calculés une fois, en lecture seule, à partir des prédictions de validation déjà
enregistrées (`reports/amelioration/predictions_validation_j6_h3.csv` et `_h4.csv`), sans relancer aucun script
d'évaluation. Le libellé de l'alerte dit « risque de hausse », jamais « hausse ».

## 8. Charte visuelle

Décidée par l'équipe le 10/12/2026 à partir de maquettes comparées. Détail et fichiers : `docs/identite/README.md`.

- **Structure** : maquette « institutionnel épuré » : navigation en haut, cartes sobres, beaucoup de blanc.
- **Modes clair et sombre**, bouton ☀ / ☾ ; le mode sombre reprend la même identité sur fond foncé.
- **Couleur de marque : indigo et ocre** (indigo #2E3A87, #9AA6FF en sombre ; ocre #D08A1E, #F0B04A en sombre). Le vert
  a été écarté : il évoque la verdure, en contradiction avec le Sahel, et rappelle les codes du Cadre Harmonisé.
- **Échelle des données**, indépendante de la marque : baisse et stabilité en gris, hausse sans alerte en sable, alerte
  en brique ; toujours doublée de ▲ ▼ et du pourcentage.
- **Logo : le soleil-histogramme** (soleil levant dont les rayons sont des barres ; le dernier, ocre, est la prévision).
  Fichiers SVG et PNG dans `docs/identite/logo/`, avec une version simplifiée pour les petites tailles.
- **Typographie** : Noto Sans (celle du logo), chiffres tabulaires dans les tableaux ; graisse forte pour les chiffres
  clés.
- **Règle de contraste** : l'ocre ne porte jamais de texte sur fond clair (contraste 2,9).
- **Mouvement** : animations courtes et utiles (apparition des chiffres, transitions de carte), désactivées si
  l'utilisateur a demandé à réduire les animations.

## 9. Mise en ligne (projet 2 : contraintes à respecter dès la refonte)

- Hébergement de l'interface, de l'API, de la base et des tâches mensuelles ; nom de domaine ; HTTPS ; envoi de
  courriels ; sauvegardes chiffrées de la base ; surveillance de disponibilité.
- **Choix de l'hébergeur à faire avec la loi n° 037-2026/ALP** : vérifier les conditions de transfert de données
  personnelles hors du Burkina ; selon la réponse, hébergement local, ou à l'étranger avec les garanties requises.
- Formalité auprès de l'ARCOD avant l'ouverture des comptes réels ; registre des traitements ; durée de conservation
  des comptes inactifs ; droits d'accès, de rectification, de suppression et de portabilité.
- Tant que ces points ne sont pas réglés, la plateforme tourne en démonstration (comptes de l'équipe et de l'enseignant
  seulement).

## 10. Application mobile (projet 3 : contraintes à respecter dès la refonte)

- Même API, même authentification (jetons), même charte : l'API doit donc être pensée pour deux clients dès le lot 1.
- Priorités mobiles : consultation de la réunion du mois, carte, fiche marché, alertes ; consultation hors ligne de la
  dernière publication ; notifications.
- Distribution (Play Store, App Store, ou fichier installable pour un public restreint) à décider au cadrage du projet 3.

## 11. Approches envisagées

| Approche | Ce que c'est | Avantages | Inconvénients |
|---|---|---|---|
| **A. Interface web séparée, branchée sur l'API (retenue)** | Next.js (React, TypeScript) + Tailwind + composants accessibles ; API FastAPI étendue ; PostgreSQL ; application mobile plus tard avec Expo (React Native) sur la même API | seule voie qui permet la finition visée (carte, animations, graphiques soignés) ; pages rendues côté serveur, légères ; même langage pour le web et le mobile | le plus gros chantier ; deux langages (Python, TypeScript) |
| B. Flutter pour le web et le mobile | un seul code pour les deux | une seule base de code | sur le web, gros moteur à charger avant le premier affichage (pénible en 3G), rendu moins « web », cartes et graphiques moins aboutis |
| Écartée : Streamlit retouché | garder `app/interface.py` et l'embellir | rapide | plafonne vite (mise en page, interactions, mobile) : n'atteint pas l'objectif |

L'équipe a retenu l'approche A (10/12/2026).

## 12. Architecture retenue

```
plateforme/
  api/      FastAPI : authentification, publications, prévisions, sélections, exports, administration
  web/      Next.js : interface (rendu serveur), thèmes clair et sombre
  taches/   publication mensuelle (téléchargement, nettoyage, contrôles, prévisions), lancée par l'administrateur
src/        code du modèle, inchangé (predire.py est importé par l'API)
modeles/    modèles entraînés, inchangés
```

- **Les prévisions sont calculées une fois par publication** et stockées en base, pas à chaque visite : l'affichage
  est rapide, et chaque publication reste figée et traçable. La traçabilité est en base (commit du code, empreintes
  SHA-256 du modèle et des données, date, auteur) : une publication ne crée pas de commit Git. Un export CSV de chaque
  publication est conservé avec les sauvegardes. (proposition, à valider)
- **Données de la tâche mensuelle** : la tâche travaille dans son propre dossier de données, jamais sur les fichiers
  suivis par Git (`data/processed/`). Pour cela, des **modifications additives et rétrocompatibles** de `src/` sont
  autorisées (par exemple un chemin de données optionnel dans `predire.py` et `nettoyage.py`, avec le comportement
  actuel par défaut) ; la logique du modèle n'est ni copiée ni modifiée, et les 13 tests du prototype restent verts.
  (proposition, à valider)
- **Historique au premier jour** : les prévisions déjà archivées (`reports/previsions_prospectives/` : naïves du
  24/11/2026, modèle du 03/12/2026) sont importées comme premières publications, avec leur vraie date d'archivage. Les
  origines passées ne sont jamais recalculées et présentées comme des prévisions archivées ; seuls les mois ayant une
  publication peuvent être choisis comme « mois de la réunion ». L'historique des prix, lui, est complet depuis 2015.
  (proposition, à valider)
- **Base PostgreSQL** : comptes, organisations, demandes d'accès, sessions, publications, prévisions, prix publiés
  (pour le suivi), sélections, journal d'audit. Migrations versionnées.
- **Authentification portée par l'API**, pour servir le web et le mobile : mots de passe hachés (Argon2), sessions
  côté web dans un cookie sécurisé (HttpOnly, Secure, SameSite), jetons pour le mobile ; limitation des tentatives.
- **Contrat d'API décrit par OpenAPI**, d'où est généré le client TypeScript de l'interface (et plus tard du mobile).
- **Carte** : MapLibre GL avec les contours du Burkina et des régions servis par la plateforme elle-même (GeoJSON
  simplifié), sans dépendre d'un fond de carte externe : plus léger et utilisable sur une connexion faible.
- **Exports** : PDF et Excel générés côté serveur.
- **Tests** : tests de l'API (pytest), des composants, et de bout en bout du parcours de l'analyste (Playwright),
  contrôles d'accessibilité automatiques ; les 13 tests du prototype J7 restent verts.

## 13. Laissé au constructeur

- Bibliothèque de graphiques (elle doit gérer la bande d'intervalle, les deux thèmes et le rendu pour le PDF).
- Bibliothèque de composants (accessible, compatible avec les deux thèmes) et outil de génération du PDF.
- Découpage précis des routes de l'API et du schéma de base, dans le respect des sections 4, 7 et 12.
- Simplification des contours administratifs : la source est déjà dans le dépôt (limites COD-AB, HDX, CC BY-IGO,
  téléchargées par `src/telecharger_donnees.py`, voir `data/raw/README.md`), à citer sur la carte.
- Service d'envoi de courriels (choisi avec la mise en ligne ; en développement, un faux serveur de courriel).

## 14. Questions ouvertes

Réglées le 10/12/2026 : échéance (pas de soutenance), démonstration locale, 13 régions d'abord (section 1). Restent :

1. Les points marqués « proposition, à valider » (sections 7 et 12).
2. Le contenu exact de la page Méthode et des messages du bandeau, à relire par l'équipe avant la mise en ligne.
