# SahelPredict : plateforme web (lots 1 à 3)

Plateforme de consultation des prévisions à un horizon de 3 à 4 mois du prix de détail du mil, du sorgho et du maïs sur 40 marchés du Burkina Faso, destinée aux analystes de la sécurité alimentaire qui préparent la réunion de programmation du mois. Le lot 1 reprend le modèle du prototype J7 (Gradient Boosting résiduel combiné à la naïve corrigée de la saisonnalité, à poids égaux) derrière une API, une base de données et un site web. Démonstration locale seulement.

## Lancer la pile

Prérequis : Docker avec Compose. Depuis la racine du dépôt :

```bash
SAHELPREDICT_COMMIT=$(git rev-parse --short HEAD) docker compose -f plateforme/docker-compose.yml up -d --build
docker compose -f plateforme/docker-compose.yml exec -T api python -m taches.initialiser   # migrations comprises
docker compose -f plateforme/docker-compose.yml exec api python -m taches.comptes creer prenom.nom@exemple.org \
  --nom "Prénom Nom" --organisation "Organisation" --fonction "Analyste"
```

Le mot de passe est demandé en saisie masquée (12 caractères au moins). Ouvrir ensuite http://localhost:3000 et se connecter. Les courriels envoyés par la plateforme (demandes d'accès, réinitialisation) ne partent pas : ils sont capturés par Mailpit, consultable sur http://localhost:8025.

| Service | Adresse locale | Rôle |
|---|---|---|
| `caddy` | http://localhost:3000 | point d'entrée unique (Caddy 2.11.1) : `/api/*` vers l'API, le reste vers le site ; en-têtes de sécurité |
| `web` | (interne, port 3000) | site Next.js (construction `standalone`, Node 24), joignable seulement par Caddy |
| `api` | http://127.0.0.1:8000 | API FastAPI (documentation sur `/docs`) |
| `db` | 127.0.0.1:5434 | PostgreSQL 17 (le port 5433 est laissé libre pour d'autres projets) |
| `mailpit` | http://127.0.0.1:8025 | boîte de réception de développement (SMTP sur 127.0.0.1:1025) |

Tous les ports publiés sont liés à la boucle locale (127.0.0.1) : depuis le réseau, personne ne lit les liens de réinitialisation ni les liens d'accès de Mailpit, ni ne se connecte à PostgreSQL. Contrôle : `ss -ltn` ne doit montrer 5434, 1025, 8025, 3000 et 8000 que sur 127.0.0.1.

**Adresse du client.** Caddy (`plateforme/caddy/Caddyfile`) réécrit `X-Forwarded-For` avec l'adresse réelle de la connexion (une valeur envoyée par le client est écrasée) et a une adresse fixe, 172.30.41.10, sur le réseau `relais`. Les adresses dynamiques de ce réseau sont prises dans `ip_range: 172.30.41.128/25` (passerelle fixée à 172.30.41.1) : aucun autre conteneur ne peut recevoir l'adresse de Caddy. Après une modification du réseau dans la composition, relancer avec `up -d --force-recreate api web caddy` (un conteneur seulement redémarré peut recevoir une adresse dynamique) et contrôler par `docker network inspect plateforme_relais` que Caddy a bien 172.30.41.10. L'API est lancée avec `uvicorn --proxy-headers --forwarded-allow-ips=172.30.41.10` : elle ne croit `X-Forwarded-For` que lorsqu'il vient de Caddy. La limitation des tentatives porte donc sur l'appareil du client (adresse de la passerelle Docker, 172.30.41.1, pour un navigateur de la machine hôte), et non plus sur le conteneur du site. Le relais `/api` de `next.config.ts` ne sert qu'au développement sans Docker (`npm run dev`). Caddy ajoute `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin` (sauf `/reinitialiser`, qui garde `no-referrer`) et retire `Server` et `Via` ; Next n'envoie plus `X-Powered-By`.

La variable `SAHELPREDICT_COMMIT` n'est lue qu'à la construction de l'image de l'API : Git est absent de l'image, et le commit enregistré avec chaque publication calculée provient de cet argument (valeur « inconnu » si elle est omise). Les identifiants de la base et de Mailpit dans `docker-compose.yml` sont des identifiants de développement, à remplacer avant toute mise en ligne.

Gestion des comptes (depuis le conteneur de l'API, ou depuis l'espace d'administration du site, voir plus bas) : `python -m taches.comptes lister|valider|refuser|desactiver|reactiver|role|supprimer|creer`. Purge mensuelle (à planifier) : `python -m taches.purger` supprime les demandes d'accès refusées depuis plus de 30 jours (par la même logique que « Supprimer le compte »), les tentatives et les entrées du journal d'audit de plus de 12 mois et les sessions expirées ; les comptes dont la suppression a été demandée ne sont jamais supprimés automatiquement (un administrateur décide). Publication : `python -m taches.publier [AAAA-MM]` ne sert qu'à amorcer une base sans publication calculée (c'est ce que fait `taches.initialiser`) ; il refuse toute origine déjà publiée et toute base qui contient déjà une publication calculée, et n'accepte que le dernier mois publié (une origine passée n'est jamais recalculée). La publication mensuelle passe uniquement par la préparation (voir « Lot 2 » ci-dessous). Une demande d'accès faite sur le site reste « en attente » jusqu'à `valider`, qui envoie à l'intéressé un lien de 72 heures pour choisir son mot de passe.

## Lot 2 : administration et suivi

L'espace d'administration (`/admin`) n'est visible que des comptes administrateurs : l'entrée « Administration » de l'en-tête n'apparaît que pour eux, et toute page `/admin` renvoie 404 (et non 403) à un autre compte, comme une adresse inconnue ; les routes d'API `/api/v1/admin/*` exigent le rôle administrateur et le contrôle de l'en-tête `Origin`. Créer un administrateur : `python -m taches.comptes creer COURRIEL --nom ... --organisation ... --fonction ... --admin` (ou « Rendre administrateur » dans `/admin/comptes`).

**Préparer une publication.** Dans `/admin/publications`, « Préparer une publication » lance la préparation du mois, en téléchargeant les deux fichiers du PAM sur HDX, ou à partir du fichier du PAM déposé (CSV, 50 Mo au plus, recours quand HDX est injoignable). En ligne de commande (depuis le conteneur de l'API) : `python -m taches.preparer_publication [--fichier CHEMIN]` (inscrit au journal d'audit avec l'origine « ligne de commande »). C'est le seul chemin de publication mensuelle : `taches.publier` refuse de publier une seconde fois, car il contournerait la relecture, les contrôles, le verrou et le journal. La préparation tourne dans un sous-processus et passe par six étapes affichées en direct : téléchargement (empreintes SHA-256), nettoyage (restreint aux 40 marchés retenus), contrôles de qualité, calcul des prévisions à 3 et 4 mois, relecture par l'administrateur, publication. Tout est écrit dans `plateforme/donnees/travail/<numéro>/`, jamais dans `data/raw` ni `data/processed` ; dans la pile Docker, ce dossier est le volume `sahelpredict_travail` (conservé entre deux reconstructions de l'image, exclu de l'image et ignoré par Git). Une seule préparation à la fois, et un seul brouillon : une préparation est refusée tant qu'un brouillon attend sa relecture.

**Contrôles de qualité.** Chaque contrôle (nouveau mois de données, marchés retenus présents, nouvelles valeurs figées, marchés sans prix récent, retard de publication, dérive des entrées, prix révisés, critères de sélection) a un niveau : « Conforme », « À examiner » ou « Bloquant ». Un contrôle bloquant arrête la préparation (par exemple des données sans aucun mois plus récent que le dernier publié : « Nouveau mois de données »). Un contrôle « À examiner » laisse publier, mais seulement après avoir coché « J'ai pris connaissance des contrôles à examiner ».

**Publier ou abandonner.** La page du brouillon (`/admin/publications/<numéro>`) montre les étapes, le rapport de qualité et l'aperçu des prévisions (avec leur intervalle à 80 % et l'autre méthode), invisible des analystes. « Publier » charge à ce moment les prix nouveaux et révisés, rend la publication visible de tous et la fige (aucune modification possible ensuite) ; « Abandonner » la retire sans rien charger. Les deux actions demandent une confirmation et sont inscrites au journal d'audit. Une publication publiée n'est jamais modifiée.

**Suivi de la fiabilité.** La page `/suivi` (tous les utilisateurs) compare, pour chaque mois cible arrivé depuis novembre 2026, les prévisions publiées avant l'arrivée des prix à ce qui s'est passé : erreur moyenne (MAE) du modèle et de la règle de référence (naïve corrigée de la saisonnalité), avantage, couverture de l'intervalle à 80 %, risques de hausse justes, manqués et fausses alertes, ventilation par région et par céréale, à 3 ou à 4 mois (`?horizon=4`). Un mois cible sans publication archivée avant l'arrivée de ses prix n'est pas compté. Le bandeau de confiance suit la règle « 3 mois consécutifs » : il s'agit de 3 mois évalués consécutifs (un mois sans publication archivée est sauté, pas compté comme un mois favorable), et l'erreur affichée est celle à 3 mois. Le lot final d'octobre 2026 n'entre pas dans le suivi : il est présenté dans la page Méthode. Aujourd'hui, la page affiche « Aucun mois de suivi pour l'instant : les prix de novembre 2026 sont attendus entre mi-décembre et fin janvier. »

**Surveillance et journal.** `/admin/surveillance` présente les cinq indicateurs de `docs/surveillance.md` (erreur du modèle, avantage sur la référence, calibration de l'intervalle, qualité des données, dérive des entrées), avec leur seuil et leur statut, et l'état courant du bandeau. `/admin/journal` liste le journal d'audit (connexions, gestion des comptes, préparations et publications), filtrable par action, période et acteur ; il ne contient ni mot de passe ni secret, et ses entrées sont purgées après 12 mois. `/admin/comptes` permet de valider une demande d'accès (lien de 72 h envoyé), de la refuser avec un motif (envoyé par courriel et conservé), de désactiver, réactiver, changer de rôle et supprimer un compte ; un administrateur ne peut ni se désactiver ni retirer son propre rôle, et au moins un administrateur actif doit rester. Limite : les colonnes `auteur_id` et `publiee_par` des publications sont en `ON DELETE SET NULL` ; supprimer un compte administrateur qui a préparé ou publié des prévisions efface donc son nom de ces publications (elles affichent alors « système »), alors que le journal d'audit garde son identifiant. Pour conserver la provenance, préférer la désactivation à la suppression d'un administrateur.

**Limite de taille des dépôts.** Caddy refuse (413) toute requête de plus de 51 Mio sur `/api/v1/admin/publications/preparations` avant qu'elle n'atteigne l'API ; l'API applique sa propre limite de 50 Mio au fichier, avec son message.

**Test de bout en bout qui publie.** `e2e/publication.spec.ts` et, depuis le lot 3, `e2e/notifications.spec.ts` sont les seuls tests qui écrivent dans la base de démonstration (prix fabriqués de novembre 2026, publication ; marchés suivis, préférence et lignes d'envoi de courriel pour le second). Leurs outils communs sont dans `e2e/publication-commune.ts`. Chacun sauvegarde la base avant (`pg_dump -Fc` vers `plateforme/web/e2e/.tmp/sauvegarde.dump`, ou `sauvegarde-notifications.dump`), la restaure après (`pg_restore --clean --if-exists`), supprime les dossiers de travail créés, puis contrôle que `GET /api/v1/reunions` est identique et qu'aucun prix de 2026-11 ne reste. Il refuse de démarrer si la base contient déjà des prix de 2026-11 ou un brouillon, ou si une sauvegarde précédente (n'importe quel fichier `.dump`) est restée dans `e2e/.tmp/` ; il ne restaure jamais que la sauvegarde écrite par l'exécution en cours. Si la restauration échoue, la sauvegarde reste dans `e2e/.tmp/` (ignoré par Git) ; restauration à la main depuis la racine du dépôt, puis suppression du fichier :

```bash
docker compose -f plateforme/docker-compose.yml exec -T db pg_restore --clean --if-exists -U sahelpredict -d sahelpredict \
  < plateforme/web/e2e/.tmp/sauvegarde.dump   # ou sauvegarde-notifications.dump
```

Le fichier déposé est fabriqué par `python -m tests.fabrique_pam --mois-en-plus 1` (depuis `plateforme/api`, avec `SAHELPREDICT_PYTHON`, par défaut `~/.venvs/sahelpredict-plateforme/bin/python`) : données réelles plus un mois synthétique, sans accès au réseau.

## Lot 3 : marchés suivis et notifications

**Suivre un marché.** Sur la fiche d'un marché, « Suivre ce marché » l'ajoute aux marchés suivis du compte (les trois céréales ensemble) ; le même bouton devient « Ne plus suivre ce marché ». Seuls les 40 marchés retenus peuvent être suivis. Les marchés suivis apparaissent sur l'accueil (carte « Vos marchés suivis » : nombre de risques de hausse de la réunion affichée sur ces marchés, selon la règle d'alerte de la plateforme, et lien vers la liste filtrée), dans la liste des prévisions (étoile sur leurs lignes, case « Seulement mes marchés suivis », adresse `/marches?suivis=1` ; le nom de chaque marché mène à sa fiche) et dans « Mon compte », section « Notifications et marchés suivis » (`/compte#notifications`), où chacun peut être retiré. C'est une préférence personnelle : elle n'est pas inscrite au journal d'audit et disparaît avec le compte. Routes : `GET /api/v1/favoris`, `PUT` et `DELETE /api/v1/favoris/{market_id}` (idempotents).

**Préférence de notification, désactivée par défaut.** « Recevoir un courriel à chaque nouvelle publication » (page Compte, `PATCH /api/v1/moi`) est décochée pour tout compte, existant ou nouveau : aucun courriel n'est envoyé sans ce consentement explicite. L'accueil et la page Compte invitent à l'activer tant qu'elle est désactivée.

**Contenu du courriel.** Texte brut, sujet « SahelPredict : prévisions publiées pour la réunion de janvier 2027 » (par exemple). Le corps reprend la réunion, l'horizon et le dernier mois publié, le message du bandeau de confiance de la réunion et le seuil du risque de hausse, puis, si le compte suit des marchés, le nombre de risques de hausse sur ces marchés et une ligne par risque (« Boromo (Boucle du Mouhoun), maïs : +11,5 % prévu à 3 mois »), triées par variation décroissante, ou « Aucun risque de hausse sur vos marchés suivis. » ; sans marché suivi, le nombre de risques de hausse sur l'ensemble des marchés et une invitation à en suivre. Il rappelle que chaque prévision est affichée sur la plateforme avec son intervalle à 80 %, donne le lien de la réunion, « L'outil éclaire la décision, il ne la prend pas. », la source (PAM, licence CC BY-IGO) et le lien de désabonnement. Les lignes viennent du même calcul que la page (grandeur affichée, mode « règle de référence », règle d'alerte) : le courriel ne paraît jamais plus sûr que la page. En état « données trop anciennes », aucun courriel n'est préparé.

**Envoi différé et relance.** « Publier » crée, dans la même transaction que la publication, une ligne d'envoi par compte actif dont la préférence est activée (table `notifications`, une seule ligne par publication et par compte). L'envoi se fait après la validation, en tâche de fond : une panne du serveur de courriel ne touche jamais la publication, la ligne passe « en échec » avec le seul type de l'erreur. La relance se fait depuis le conteneur de l'API :

```bash
docker compose -f plateforme/docker-compose.yml exec -T api python -m taches.envoyer_notifications
```

Elle traite les lignes en attente et celles en échec à moins de 3 tentatives (verrou `FOR UPDATE SKIP LOCKED` : deux envois simultanés ne prennent jamais la même ligne) et imprime le bilan. À l'envoi, le compte est relu (désactivé, refusé ou désabonné entre-temps : ligne « ignorée ») ainsi que la publication servie (remplacée entre-temps : « ignorée »). La vue d'ensemble de l'administration (`/admin`) montre, pour la dernière publication, les courriels envoyés, en attente, en échec et ignorés, avec la commande de relance s'il en reste. Remise « au moins une fois » : un arrêt entre l'acceptation du courriel par le serveur SMTP et la validation peut produire un second courriel (le lien du premier devient alors invalide). En démonstration, tout courriel arrive dans Mailpit (`http://localhost:8025`) ; rien n'est envoyé au dehors.

**Désabonnement.** Chaque courriel contient un lien `/desabonnement?jeton=...`. La page est publique (aucune session) et n'envoie rien à son ouverture : un antivirus ou l'aperçu d'une messagerie qui ouvre le lien ne désabonne pas. Seul le clic sur « Ne plus recevoir ces courriels » envoie le jeton (`POST /api/v1/notifications/desabonnement`, contrôle de l'origine et limitation des tentatives) ; la préférence passe alors à faux et le jeton est retiré de l'adresse. La page n'envoie pas d'en-tête `Referer` (`Referrer-Policy: no-referrer`). Un lien inconnu ou remplacé répond « Lien invalide ou expiré. ». La préférence se réactive depuis la page Compte.

**Conservation.** Le contenu d'un courriel n'est ni journalisé ni stocké ; le jeton de désabonnement n'est conservé que haché (SHA-256). Les lignes d'envoi (statut, nombre de tentatives, type d'erreur, dates) sont supprimées par `python -m taches.purger` au-delà de 12 mois, et avec le compte. La page de confidentialité décrit les marchés suivis, la préférence et ce journal d'envoi.

**Hors lot 3.** WhatsApp (aucun service retenu) ; notifications « push » ; mode hors ligne et jetons d'authentification de l'application mobile (projet suivant) ; courriel mis en forme en HTML (texte brut seulement) ; envoi réel de courriel (Mailpit seulement en démonstration).

## Architecture

- `plateforme/api` : FastAPI, SQLAlchemy 2, Alembic, sessions par cookie `HttpOnly` (Argon2id), limitation des tentatives, contrôle de l'en-tête `Origin`, exports PDF (WeasyPrint) et Excel. Les prévisions sont calculées par `src/predire.py` du prototype, sans en modifier la logique.
- `plateforme/taches` : initialisation idempotente de la base (migrations, 40 marchés, prix, archives de prévisions, publication calculée), gestion des comptes, calibration de la règle de référence, purge.
- `plateforme/caddy` : configuration du point d'entrée (routage, adresse du client, en-têtes de sécurité).
- `plateforme/web` : Next.js 16 (composants serveur ; relais `/api/*` pour le développement sans Docker), Tailwind v4, carte MapLibre chargée à la demande, polices locales (aucun appel à un service tiers), modes clair et sombre.
- `plateforme/donnees` : contour simplifié du Burkina et calibration de la règle de référence.

Les images de l'API et du site se construisent depuis la racine du dépôt avec leur propre `Dockerfile.dockerignore` (tout est exclu, puis seul le nécessaire est rouvert).

## Tests

| Niveau | Commande | Résultat au 11/12/2026 |
|---|---|---|
| API (pytest, base PostgreSQL de test sur le port 5434, nom finissant obligatoirement par `_test` ; tests lents de préparation compris, exclus par `-m "not lent"`) | `cd plateforme/api && pytest` | 386 réussis |
| Site (Vitest) | `cd plateforme/web && npm run test` | 476 réussis (52 fichiers) |
| Site (ESLint, TypeScript, construction) | `npm run lint`, `npm run typecheck`, `npm run build` | sans erreur |
| Prototype J7 (racine) | `python -m pytest tests` | 13 réussis |
| Bout en bout (Playwright, pile Docker lancée, à travers Caddy) | `cd plateforme/web && npm run e2e` | 80 réussis, deux exécutions consécutives (base de démonstration identique avant et après : aucun prix de 2026-11, aucune ligne d'envoi ni marché suivi restant) |

Les tests de bout en bout (`plateforme/web/e2e`) couvrent le parcours de l'analyste (connexion, accueil, carte, fiche de Boromo, sélection avec note, note PDF, thème, déconnexion ; mois de réunion lu dans l'API et l'horloge, jamais codé en dur), le renvoi vers la connexion avec une session invalide (8 pages), l'état « données trop anciennes » sur 6 pages, l'accessibilité (axe-core, WCAG 2.2 A et AA, 18 pages en mode clair et en mode sombre, dont l'accueil en état « données trop anciennes », `/suivi` et les cinq pages d'administration ; aucune exclusion nécessaire), l'absence de débordement horizontal à 360 × 740 (11 pages, dont `/suivi` et l'administration), l'en-tête à 1 280 × 800 pour l'analyste et l'administrateur (libellé de la réunion lisible en entier, y compris le plus long, « septembre AAAA (mois en cours) », et navigation sur une ligne) et l'affichage du bandeau de fiabilité en moins de 3 secondes avec un réseau limité à 1,6 Mbit/s en réception, 750 kbit/s en émission et 300 ms de latence (environ 1,1 s mesuré). Le lot 2 ajoute l'administration (404 et absence de l'entrée « Administration » pour un utilisateur sur les cinq pages `/admin` ; validation d'une demande d'accès avec le lien `/reinitialiser?jeton=` reçu dans Mailpit ; refus avec le motif « Organisation inconnue » repris dans le courriel ; journal filtré sur « Compte refusé » ; dépôt de plus de 51 Mio refusé par Caddy), la publication de bout en bout (voir plus haut) et le suivi (message de l'état vide, lien vers `/methode#lot-final`, bascule « à 4 mois » dans l'adresse). Le lot 3 ajoute `e2e/notifications.spec.ts` (deux marchés suivis depuis leur fiche, retrouvés dans « Mon compte », dans la liste filtrée `suivis=1` et sur la carte de l'accueil ; préférence activée ; publication d'un fichier fabriqué ; courriel reçu dans Mailpit avec le sujet exact, autant de lignes de risque que la page en montre pour les marchés suivis et le lien `/desabonnement?jeton=` ; lien ouvert sans session et sans clic : préférence inchangée ; clic : préférence désactivée ; vue d'ensemble de l'administration : au moins un courriel envoyé), la page `/desabonnement` sans session (axe en clair et en sombre, avec et sans jeton, aucun renvoi vers `/connexion`, 360 px) et `/compte` à 360 px ; l'analyse axe contrôle aussi la présence de la carte « Vos marchés suivis » (accueil), du bouton « Suivre ce marché » (fiche) et de la section « Notifications et marchés suivis » (compte). Le parcours de l'analyste choisit une réunion qui a des prévisions (le mois courant s'il en a, sinon la plus récente publiée) : il ne dépend plus du mois où il est lancé.

La préparation globale initialise la base (insertion seule : aucun prix existant n'est réécrit), crée ou remet à zéro le compte `e2e@sahelpredict.local` et le compte administrateur `e2e-admin@sahelpredict.local`, supprime les restes de demandes d'accès des tests (domaine `e2e.sahelpredict.local`) et ouvre une session pour chacun (`e2e/.auth/`, ignoré par Git). Les mots de passe viennent de `SAHELPREDICT_E2E_MDP` et `SAHELPREDICT_E2E_MDP_ADMIN` ; s'ils sont absents, ils sont tirés au hasard à chaque exécution (jamais affichés ni enregistrés). La sélection du compte est vidée avant et après le parcours ; ses marchés suivis et ses lignes d'envoi de courriel sont supprimés, et sa préférence de notification désactivée, à la préparation et au nettoyage global ; les demandes d'accès créées par les tests sont supprimées à la fin. Après la dernière série, le nettoyage global (`e2e/nettoyage.ts`) ferme toutes les sessions des deux comptes de test, désactive le compte administrateur e2e (aucun administrateur de test ne reste actif entre deux exécutions ; la préparation suivante le réactive) et supprime les deux fichiers de session de `e2e/.auth/`.

### Lighthouse (mobile, accueil et suivi, session ouverte, à travers Caddy)

```bash
# Ouvrir une session (cookie sp_session) puis écrire, hors du dépôt, entetes.json : {"Cookie": "sp_session=<valeur>"}
CHROME_PATH=<chromium de Playwright> node node_modules/lighthouse/cli/index.js http://localhost:3000/ \
  --only-categories=performance,accessibility --extra-headers=entetes.json --output=json
```

`cookies.txt` et `entetes.json` sont ignorés par Git dans `plateforme/web` (ils contiennent un cookie de session).

Même commande pour `http://localhost:3000/suivi`.

| Mesure (11/12/2026, à travers Caddy) | Performance | Accessibilité |
|---|---|---|
| Accueil, lot 1 (une exécution) | 99 | 100 |
| Accueil, lot 2 (trois exécutions) | 100, 100, 100 | 100, 100, 100 |
| `/suivi`, lot 2 (trois exécutions) | 100, 100, 100 | 100, 100, 100 |
| Accueil, lot 3, carte « Vos marchés suivis » (trois exécutions) | 99, 99, 97 | 100, 100, 100 |
| `/suivi`, lot 3 (trois exécutions) | 100, 99, 100 | 100, 100, 100 |

Cibles : performance d'au moins 90, accessibilité d'au moins 95. Lot 2 : FCP et LCP de 0,6 s, TBT de 70 à 90 ms sur l'accueil et de 20 à 30 ms sur `/suivi`, CLS de 0. Lot 3 : FCP et LCP de 0,6 à 0,7 s, TBT de 150 à 190 ms sur l'accueil et de 30 à 110 ms sur `/suivi`, CLS de 0. Mesure faite sur une machine de développement avec l'émulation mobile et le ralentissement simulé par défaut de Lighthouse ; elle varie d'une exécution à l'autre (trois exécutions avant Caddy : 100, 100 et 99).

## Limites connues

- Démonstration locale seulement : aucun hébergement, aucun envoi de courriel réel. Avant toute ouverture réelle, la formalité légale auprès de l'ARCOD (protection des données personnelles collectées par les demandes d'accès) reste à accomplir, et les identifiants de développement sont à remplacer.
- Le découpage géographique reprend les 13 anciennes régions du fichier de prix (pas les 17 régions actuelles) ; la région du Sahel n'est pas couverte (prix figés à Dori).
- Le mode « règle de référence » (affiché lorsque le modèle ne bat pas la référence en suivi réel) n'a jamais été observé en situation réelle : il est couvert par des tests (dont un test de bout en bout sur la base, trois mois défavorables), pas par des données vécues. Son seuil d'alerte (hausse prévue de plus de 3,5 %, calibré sur la naïve corrigée) est annoncé dans le bandeau, la note PDF, l'export Excel et la page Méthode. Le bandeau d'une réunion est celui de sa publication : seuls comptent les mois de suivi arrivés avant elle, à partir de novembre 2026 (le lot final d'octobre 2026 n'y entre jamais). Le suivi de la fiabilité en est à ses débuts (état « fiabilité récente en cours de mesure »).
- Les prévisions reposent sur des prix publiés avec trois à quatre mois de retard : à partir de cinq mois, la plateforme affiche « données trop anciennes » et aucune prévision. La réunion par défaut est le mois en cours (heure de Ouagadougou, UTC) dès que l'API le sert, y compris dans cet état.
- La purge (`python -m taches.purger`) existe mais n'est pas planifiée automatiquement : à mettre en place avant toute ouverture.
- Source des données : PAM, Burkina Faso - Food Prices (HDX), licence CC BY-IGO.
