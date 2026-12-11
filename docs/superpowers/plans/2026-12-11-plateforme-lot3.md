# Plateforme SahelPredict, lot 3 : marchés suivis et notification des publications. Plan d'implémentation

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Construire le lot 3 de la plateforme (spec, section 4) : marchés « suivis » par chaque utilisateur, et notification par courriel à chaque nouvelle publication, avec le nombre de risques de hausse sur les marchés suivis, en démonstration locale (Mailpit).

**Architecture:** L'API gagne une table `favoris` (compte, marché), une préférence `comptes.notifications_publication` (désactivée par défaut) et une table d'envoi `notifications` (une ligne par publication et par compte abonné), remplie **dans la même transaction** que « Publier ». L'envoi a lieu après la validation, en tâche de fond de la route « Publier », et peut être relancé par `python -m taches.envoyer_notifications`. Le contenu du courriel est calculé au moment de l'envoi par la grille de la réunion (`affichage._reunion` et `affichage.lignes`), donc avec la grandeur affichée, le bandeau et la règle d'alerte de la plateforme. Chaque courriel porte un lien de désabonnement à jeton unique (haché en base). L'interface ajoute le bouton « Suivre ce marché » sur la fiche, le filtre « Marchés suivis » de la liste, la carte « Vos marchés suivis » de l'accueil, la section « Notifications et marchés suivis » de la page Compte, la page publique `/desabonnement` et le décompte des envois dans la vue d'ensemble de l'administration.

**Tech Stack:** inchangée (lots 1 et 2) ; aucune dépendance nouvelle.

**Spec:** docs/superpowers/specs/2026-12-10-plateforme-web-design.md

## Global Constraints

- Toutes les contraintes globales du lot 2 (`docs/superpowers/plans/2026-12-11-plateforme-lot2.md`, section « Global Constraints ») s'appliquent, à deux adaptations près : la branche est `zorom/plateforme-lot-3` (créée depuis `zorom/plateforme-lot-2`), et la base de vérification visuelle des tâches web s'appelle `sahelpredict_lot3` (même procédure que `sahelpredict_lot2`).
- Rappel des plus importantes : `src/`, `modeles/`, `data/`, `reports/`, `tests/` (racine), `Dockerfile` et `.dockerignore` racine intouchés ; jamais d'exécution des scripts d'évaluation ; aucun U+2013 ni U+2014 ; typographie française (U+00A0 avant « : ; ! ? % » et « FCFA », U+202F pour les milliers) ; libellés fournis par l'API ; WCAG 2.2 AA (axe en clair et en sombre), 360 px sans défilement horizontal, Lighthouse mobile ≥ 90 et ≥ 95 sur l'accueil ; client OpenAPI régénéré ; commits `git -c user.name="Abdoul Aziz ZOROM"`, jamais de push.
- Aucun envoi réel de courriel : Mailpit seulement. Le corps d'un courriel n'est jamais journalisé ni stocké ; un jeton de désabonnement n'est stocké que haché (SHA-256).
- L'alerte s'écrit « risque de hausse », jamais « hausse » ; le courriel reprend le message du bandeau de confiance de la réunion (honnêteté : le courriel ne doit jamais paraître plus sûr que la page).

## Review Focus

1. **« Publier » réussit mais l'envoi échoue** (Mailpit arrêté, SMTP en panne) : la publication reste publiée, les lignes passent à `echec` avec le type d'erreur, la commande `taches.envoyer_notifications` les renvoie (3 tentatives au plus) ; aucune exception ne remonte à l'administrateur. Test `test_envoi_en_panne_ne_touche_pas_la_publication` (tâche 2).
2. **Deux publications rapprochées, ou une relance pendant un envoi** : jamais deux courriels pour la même publication et le même compte (contrainte unique, verrouillage `FOR UPDATE SKIP LOCKED`). Test `test_pas_de_doublon_en_envoi_concurrent` (tâche 2).
3. **Un compte désactivé, refusé ou supprimé entre la publication et l'envoi** : aucun courriel (statut relu à l'envoi ; suppression en cascade). Test `test_compte_desactive_avant_envoi` (tâche 2).
4. **Le lien de désabonnement est ouvert par un antivirus ou un aperçu de messagerie** (requête GET automatique) : rien ne change tant que l'utilisateur n'a pas cliqué sur le bouton de la page (POST). Test de la page `/desabonnement` (tâche 4) et `test_desabonnement_exige_post` (tâche 2).
5. **Le modèle est en mode référence, ou les données sont trop anciennes** : le courriel suit la grandeur affichée et le bandeau ; en « données trop anciennes », aucune notification n'est préparée. Test `test_contenu_suit_le_bandeau` (tâche 2).

## Décisions

Décisions du coordinateur (rulings, 11/12/2026), à appliquer exactement :

1. **Marchés suivis** : par compte et par marché (les trois céréales), table `favoris` (`compte_id` clé étrangère `ON DELETE CASCADE`, `market_id` clé étrangère vers `marches`, `cree_le`, clé primaire composée). Seuls les 40 marchés retenus peuvent être suivis (404 « Marché inconnu » sinon). `PUT` et `DELETE` idempotents. Non journalisé (préférence personnelle). Supprimés avec le compte.
2. **Préférence de notification** : `comptes.notifications_publication` booléen, **désactivé par défaut** (consentement explicite, loi n° 037-2026/ALP) ; modifiable par `PATCH /moi` ; l'accueil et la page Compte invitent à l'activer.
3. **Table d'envoi** `notifications` : `id`, `publication_id` (clé étrangère), `compte_id` (clé étrangère `ON DELETE CASCADE`), `statut` ∈ {`en_attente`, `envoyee`, `echec`, `ignoree`}, `tentatives` (entier, 0), `cree_le`, `envoyee_le`, `erreur` (type de l'exception seulement, 100 caractères au plus), `hash_jeton` (SHA-256 du jeton de désabonnement, unique, nul avant l'envoi) ; contrainte unique (`publication_id`, `compte_id`). Lignes créées par `publications.publier` **avant** sa validation unique (atomicité), pour chaque compte `actif` dont la préférence est vraie, sauf si la réunion servie est en état « données trop anciennes ». L'entrée `publication_publiee` du journal gagne `details.notifications` (nombre de lignes créées).
4. **Réunion servie par une publication** : `mois_reunion = mois_origine + 2` (horizon 3 : cible = réunion + 1). À l'envoi, si `affichage.publication_de_reunion(bd, mois_reunion)` n'est plus cette publication, la ligne passe à `ignoree` (« Publication remplacée avant l'envoi. »).
5. **Envoi** : `notifications.envoyer_en_attente(bd, limite=200) -> BilanEnvoi` traite les lignes `en_attente` et les `echec` à moins de 3 tentatives, par `SELECT ... FOR UPDATE SKIP LOCKED`, une validation par ligne ; relit le statut du compte (`actif` et préférence vraie, sinon `ignoree`) ; génère le jeton (`secrets.token_urlsafe(32)`), stocke son haché, envoie par `courriel.envoyer`, puis `envoyee` ; en cas d'exception : `echec`, `tentatives + 1`, `erreur = type(e).__name__`. Appelée après la validation de « Publier » par `BackgroundTasks` (nouvelle session de base), et par `python -m taches.envoyer_notifications` (code de sortie 0, bilan imprimé). Rien n'est journalisé du contenu.
6. **Contenu du courriel** (texte brut, `courriel.envoyer`) : sujet « SahelPredict : prévisions publiées pour la réunion de {mois en toutes lettres} » ; corps : salutation avec le nom ; réunion, horizon et dernier mois publié ; message du bandeau de la réunion ; si l'utilisateur suit des marchés : « {n} risque(s) de hausse sur vos {m} marché(s) suivi(s) » puis une ligne par risque (« {marché} ({région}), {céréale} : +{x,x} % prévu à {horizon} mois ») triée par variation décroissante, ou « Aucun risque de hausse sur vos marchés suivis. » ; sinon : « {n} risque(s) de hausse sur l'ensemble des marchés. Suivez des marchés depuis leur fiche pour en recevoir le détail. » ; lien vers `{url_web}/?reunion={mois}` ; « L'outil éclaire la décision, il ne la prend pas. » ; source « Données : PAM (WFP), licence CC BY-IGO » ; lien « Ne plus recevoir ces courriels : {url_web}/desabonnement?jeton={jeton} ». Les lignes viennent de `affichage.lignes(bd, mois_reunion, compte.id, etat)` : grandeur affichée, mode référence et règle d'alerte de la plateforme.
7. **Désabonnement** : `POST /api/v1/notifications/desabonnement` (public, sans session, contrôle d'origine et limitation des tentatives comme les autres routes publiques du lot 1), corps `{jeton}` : si le haché correspond à une ligne, la préférence du compte passe à faux (idempotent) et la réponse est 200 « Vous ne recevrez plus de courriel à chaque publication. Vous pouvez les réactiver depuis la page Compte. » ; sinon 404 « Lien invalide ou expiré. ». Page publique `/desabonnement?jeton=` : explication et bouton « Ne plus recevoir ces courriels » (rien ne change sans clic).
8. **Conservation** : `taches.purger` supprime les lignes de `notifications` de plus de 12 mois ; page de confidentialité mise à jour (marchés suivis, préférence, journal d'envoi sans contenu, 12 mois).
9. **Administration** : la vue d'ensemble (`GET /admin/apercu`) gagne `notifications_derniere_publication` {`envoyees`, `en_attente`, `echec`, `ignorees`} ; la carte de `/admin` l'affiche avec la commande de relance.
10. **Hors lot 3** : WhatsApp (aucun service retenu) ; mode hors ligne (spec : « d'abord dans l'application mobile », projet 3) ; jetons d'authentification du mobile (projet 3) ; notifications « push ».

## Structure des fichiers

- API : `plateforme/api/migrations/versions/0005_favoris_notifications.py` ; `sahelapi/modeles.py` (Favori, Notification, préférence) ; `sahelapi/routes/favoris.py` ; `sahelapi/notifications.py` ; `sahelapi/routes/notifications.py` ; `sahelapi/publications.py` (préparation dans `publier`) ; `sahelapi/routes/admin_publications.py` (tâche de fond) ; `sahelapi/routes/compte.py` et `schemas.py` (préférence) ; module de l'aperçu d'administration (décompte) ; `plateforme/taches/envoyer_notifications.py` ; `plateforme/taches/purger.py`.
- Tests API : `tests/test_favoris.py`, `tests/test_notifications.py`, test de migration.
- Web : `src/lib/favoris.ts` (+ test), `src/components/fiche/BoutonSuivre.tsx`, filtre de la liste, carte de l'accueil, section de `src/components/compte/CompteContenu.tsx`, `src/app/(acces)/desabonnement/page.tsx` et son composant client, carte de `VueEnsemble.tsx`, `src/app/(legal)/confidentialite/page.tsx`, `src/proxy.ts` (page publique).
- Intégration : `plateforme/web/e2e/notifications.spec.ts`, `plateforme/README.md`, `docs/journal_de_bord.md`.

## Partie A : API

### Task 1: Migration, marchés suivis et préférence de notification

**Files:**
- Create: `plateforme/api/migrations/versions/0005_favoris_notifications.py`, `sahelapi/routes/favoris.py`, `plateforme/api/tests/test_favoris.py`
- Modify: `sahelapi/modeles.py`, `sahelapi/schemas.py`, `sahelapi/routes/compte.py`, `sahelapi/app.py`, `plateforme/api/openapi.json` (régénéré), test de migration existant

**Interfaces:**
- Produces:
  - Modèles `Favori`, `Notification` (décisions 1 et 3), colonne `Compte.notifications_publication` (`server_default false`).
  - `GET /api/v1/favoris` → `list[FavoriSortie]` {`market_id`, `marche`, `region`, `region_libelle`, `cree_le`} trié par nom de marché ; `PUT /api/v1/favoris/{market_id}` → `FavoriSortie` (200, idempotent) ; `DELETE /api/v1/favoris/{market_id}` → 204 (idempotent) ; 404 « Marché inconnu » ; exigent `compte_courant`.
  - `CompteSortie.notifications_publication: bool` ; `PATCH /moi` accepte `notifications_publication`.

- [ ] **Step 1: Écrire les tests qui échouent** : migration sur base peuplée puis retour arrière (tables et colonne créées, comptes existants à faux) ; `PUT` deux fois → une seule ligne ; `DELETE` d'un marché non suivi → 204 ; marché hors des 40 → 404 « Marché inconnu » ; sans session → 401 ; suppression d'un compte (service `gestion_comptes.supprimer`) → ses favoris et notifications disparaissent ; `PATCH /moi {"notifications_publication": true}` puis `GET /moi` → vrai ; défaut faux pour un nouveau compte.
- [ ] **Step 2:** `pytest tests/test_favoris.py -q` ; attendu : FAIL.
- [ ] **Step 3: Implémenter** ; régénérer `openapi.json`.
- [ ] **Step 4:** suite complète de l'API ; attendu : PASS.
- [ ] **Step 5: Commit** : `git -c user.name="Abdoul Aziz ZOROM" commit -m "Plateforme lot 3 : marchés suivis et préférence de notification (migration 0005)"`.

### Task 2: Notification des publications (préparation, contenu, envoi, désabonnement, purge)

**Files:**
- Create: `sahelapi/notifications.py`, `sahelapi/routes/notifications.py`, `plateforme/taches/envoyer_notifications.py`, `plateforme/api/tests/test_notifications.py`
- Modify: `sahelapi/publications.py`, `sahelapi/routes/admin_publications.py`, `sahelapi/app.py`, `sahelapi/schemas.py` (aperçu), module de l'aperçu d'administration, `plateforme/taches/purger.py`, `plateforme/api/openapi.json`

**Interfaces:**
- Consumes: `affichage._reunion`, `affichage.lignes`, `affichage.publication_de_reunion`, `courriel.envoyer`, `confiance.NBSP`, libellés de `libelles.py`.
- Produces:
  - `notifications.preparer(bd, publication) -> int` (sans validation ; décision 3) ; appelée par `publications.publier` avant sa validation ; `details.notifications` dans l'entrée `publication_publiee`.
  - `notifications.contenu(bd, publication, compte, jeton) -> tuple[str, str]` (sujet, texte ; décision 6 ; fonction sans effet de bord).
  - `notifications.envoyer_en_attente(bd, limite=200) -> BilanEnvoi` {`envoyees`, `echecs`, `ignorees`} (décision 5).
  - Route « Publier » : `BackgroundTasks.add_task(envoyer_apres_publication)` qui ouvre sa propre session.
  - `POST /api/v1/notifications/desabonnement` (décision 7).
  - `python -m taches.envoyer_notifications` ; purge à 12 mois dans `taches.purger`.
  - `ApercuAdmin.notifications_derniere_publication` (décision 9).

- [ ] **Step 1: Écrire les tests qui échouent** (SMTP simulé par `monkeypatch` de `courriel.envoyer`) :
  - `test_publier_prepare_une_ligne_par_abonne_actif` (abonné actif : une ligne ; non abonné, désactivé, en attente : aucune ; `details.notifications` exact) ;
  - `test_publier_echoue_aucune_notification` (refus 409 : aucune ligne) ;
  - `test_contenu_avec_marches_suivis` (sujet exact ; lignes triées ; « risque de hausse » ; pourcentage français avec U+00A0 ; lien de réunion ; lien de désabonnement ; message du bandeau) et `test_contenu_sans_marche_suivi` ;
  - `test_contenu_suit_le_bandeau` (mode référence : grandeur de référence et seuil de référence ; « données trop anciennes » : `preparer` ne crée rien) ;
  - `test_envoi_marque_envoyee_et_hache_le_jeton` (haché stocké, jeton absent de la base) ;
  - `test_envoi_en_panne_ne_touche_pas_la_publication` (exception SMTP : `echec`, `tentatives = 1`, `erreur` = nom du type ; publication toujours `publiee` ; relance réussie ; plus de relance après 3 échecs) ;
  - `test_pas_de_doublon_en_envoi_concurrent` (deux appels simultanés, `threading.Barrier` : un seul envoi par ligne) ;
  - `test_compte_desactive_avant_envoi` et `test_publication_remplacee_avant_envoi` (`ignoree`) ;
  - `test_desabonnement` (jeton valide : préférence fausse, message exact, idempotent ; jeton inconnu : 404 message exact ; origine non admise : refus comme les autres routes publiques) et `test_desabonnement_exige_post` (GET → 405) ;
  - `test_purge_notifications_12_mois` ; `test_apercu_compte_les_notifications`.
- [ ] **Step 2:** `pytest tests/test_notifications.py -q` ; attendu : FAIL.
- [ ] **Step 3: Implémenter** ; régénérer `openapi.json`.
- [ ] **Step 4:** suite complète de l'API (tests lents compris) et 13 tests du prototype ; attendu : PASS.
- [ ] **Step 5: Commit** : `git -c user.name="Abdoul Aziz ZOROM" commit -m "Plateforme lot 3 : notification des publications par courriel (envoi différé, désabonnement, purge)"`.

## Partie B : interface web

### Task 3: Suivre un marché, filtre de la liste, accueil et page Compte

**Files:**
- Create: `src/lib/favoris.ts`, `src/lib/favoris.test.ts`, `src/components/fiche/BoutonSuivre.tsx`, composant de carte de l'accueil, tests des composants
- Modify: `src/lib/api/types.ts` (généré), fiche marché, page et tableau de la liste (`TableauPrevisions` : indicateur « suivi » et filtre), accueil, `src/components/compte/CompteContenu.tsx`

**Interfaces:**
- Produces:
  - `BoutonSuivre({ marketId, suivi })` : bouton « Suivre ce marché » / « Ne plus suivre ce marché », `aria-pressed`, icône étoile (couleur de marque, jamais une couleur de donnée), mise à jour optimiste annulée en cas d'erreur (message de l'API en `role="alert"`), `router.refresh()` après succès.
  - Liste : paramètre d'URL `suivis=1` et case « Seulement mes marchés suivis » ; marché suivi signalé par une étoile avec texte masqué « (suivi) ».
  - Accueil : carte « Vos marchés suivis » : nombre de risques de hausse sur les marchés suivis pour la réunion affichée et lien vers la liste filtrée ; sans marché suivi : « Suivez des marchés depuis leur fiche pour les retrouver ici. » ; si la préférence est fausse : lien « Recevoir un courriel à chaque publication » vers `/compte#notifications`. Absente en état « données trop anciennes ».
  - Compte : section `id="notifications"` « Notifications et marchés suivis » : case « Recevoir un courriel à chaque nouvelle publication » (texte : ce qui est envoyé, la fréquence, le désabonnement en un clic), liste des marchés suivis avec « Ne plus suivre ».

- [ ] **Step 1: Écrire les tests qui échouent** : `BoutonSuivre` (état, `aria-pressed`, appel `PUT` puis `DELETE`, retour à l'état initial et alerte en cas d'erreur) ; filtre `suivis=1` (seules les lignes suivies) ; carte de l'accueil (trois états) ; case de la page Compte (appel `PATCH /moi`).
- [ ] **Step 2:** `npm run test` ; attendu : FAIL.
- [ ] **Step 3: Implémenter.**
- [ ] **Step 4:** tests, lint, typecheck, construction ; vérification visuelle (clair, sombre, 360 px, clavier) sur `sahelpredict_lot3` avec axe ; attendu : PASS.
- [ ] **Step 5: Commit** : `git -c user.name="Abdoul Aziz ZOROM" commit -m "Plateforme web lot 3 : marchés suivis (fiche, liste, accueil) et préférence de notification"`.

### Task 4: Page de désabonnement, administration et confidentialité

**Files:**
- Create: `src/app/(acces)/desabonnement/page.tsx`, son composant client et son test
- Modify: `src/proxy.ts` (page publique), `src/components/admin/VueEnsemble.tsx` (et son test), `src/app/(legal)/confidentialite/page.tsx`

**Interfaces:**
- Produces:
  - `/desabonnement?jeton=` (publique, sans session) : titre « Ne plus recevoir les courriels de publication », explication, bouton « Ne plus recevoir ces courriels » qui envoie `POST /api/v1/notifications/desabonnement` ; message de l'API en `role="status"` (succès) ou `role="alert"` (erreur) ; sans jeton : « Lien incomplet : ouvrez le lien reçu par courriel. » ; rien n'est envoyé au chargement de la page.
  - Vue d'ensemble : carte « Courriels de la dernière publication » (envoyés, en attente, en échec, ignorés ; si échecs : « Relance : python -m taches.envoyer_notifications »).
  - Confidentialité : marchés suivis, préférence de notification désactivée par défaut, journal d'envoi (compte, publication, date, statut ; jamais le contenu ; jeton haché), conservation 12 mois, désabonnement.

- [ ] **Step 1: Écrire les tests qui échouent** : aucune requête au rendu de `/desabonnement` ; clic → `POST` avec le jeton ; message 404 affiché en alerte ; sans jeton → message exact ; carte d'administration (décomptes, commande affichée seulement s'il y a des échecs).
- [ ] **Step 2:** `npm run test` ; attendu : FAIL.
- [ ] **Step 3: Implémenter.**
- [ ] **Step 4:** tests, lint, typecheck, construction ; axe en clair et en sombre, 360 px ; un visiteur sans session ouvre `/desabonnement` sans redirection vers `/connexion` ; attendu : PASS.
- [ ] **Step 5: Commit** : `git -c user.name="Abdoul Aziz ZOROM" commit -m "Plateforme web lot 3 : désabonnement, suivi des envois et confidentialité"`.

## Partie C : intégration

### Task 5: Pile, tests de bout en bout, documentation

**Files:**
- Create: `plateforme/web/e2e/notifications.spec.ts`
- Modify: `plateforme/web/e2e/accessibilite.spec.ts`, `plateforme/web/e2e/mobile-et-reseau.spec.ts`, `plateforme/README.md`, `docs/journal_de_bord.md`

- [ ] **Step 1: Écrire les tests qui échouent** :
  - `notifications.spec.ts` (série) : l'analyste e2e suit deux marchés depuis leur fiche (bouton `aria-pressed`), les retrouve dans `/compte` et dans la liste filtrée ; active la préférence. Dans le crochet de sauvegarde et de restauration de la base du lot 2 (P10 : `pg_dump` avant, `pg_restore` après, contrôle d'égalité, garde `sauvegardeFaite`), l'administrateur e2e prépare et publie un fichier fabriqué ; Mailpit reçoit pour l'analyste un courriel dont le sujet est exact, qui contient « risque » ou « Aucun risque de hausse sur vos marchés suivis » et un lien `/desabonnement?jeton=` ; l'ouverture de ce lien sans clic ne change rien (`GET /moi` toujours vrai) ; le clic désabonne (`GET /moi` faux) ; la vue d'ensemble de l'administration montre au moins un envoi.
  - `accessibilite.spec.ts` : `/desabonnement`, `/compte` (avec la nouvelle section), accueil avec la carte, fiche avec le bouton ; clair et sombre.
  - `mobile-et-reseau.spec.ts` : 360 px sur `/desabonnement` et `/compte`.
- [ ] **Step 2:** `npm run e2e` ; attendu : FAIL tant que la pile n'est pas reconstruite.
- [ ] **Step 3: Implémenter** : reconstruire la pile avec `SAHELPREDICT_COMMIT=$(git rev-parse --short HEAD) docker compose -f plateforme/docker-compose.yml up -d --build --force-recreate api web caddy`, appliquer la migration 0005 (`docker compose ... exec api python -m taches.initialiser`), vérifier `alembic current` à la tête ; corriger ce que les tests révèlent.
- [ ] **Step 4:** `npm run e2e` deux fois ; attendu : PASS, base de démonstration identique (0 prix pour 2026-11, aucune notification restante de la publication de test) ; Lighthouse mobile sur l'accueil (≥ 90 et ≥ 95) consigné dans le README.
- [ ] **Step 5: Documentation** : `plateforme/README.md`, section « Lot 3 : marchés suivis et notifications » (suivre un marché, préférence désactivée par défaut, contenu du courriel, envoi différé et relance, désabonnement, conservation, ce qui est hors lot 3) ; `docs/journal_de_bord.md` : ligne datée du jour de l'exécution au format existant (« Plateforme web, lot 3 : marchés suivis et notification des publications par courriel ; code produit avec l'assistance d'une IA (Claude), relu et vérifié tâche par tâche avant intégration ; démonstration locale seulement »).
- [ ] **Step 6: Vérifications finales** : suites de l'API (tests lents compris), du web (test, lint, typecheck, build) et du prototype (13) ; contrôle des tirets ; `ss -ltn` (ports sur 127.0.0.1 seulement) ; `git status` propre (aucun fichier de travail, sauvegarde, cookie, `.env` ni fichier de Claude Code).
- [ ] **Step 7: Commit** : `git -c user.name="Abdoul Aziz ZOROM" commit -m "Plateforme lot 3 : tests de bout en bout des notifications, accessibilité, documentation"`. Ne pas pousser.

## Reliquats du lot 2 repris

- (a) `taches/purger.py` : une erreur de `gestion_comptes.supprimer` sur un compte refusé (par exemple `CompteInconnu` si un administrateur vient de le supprimer) ne doit pas interrompre la purge : l'erreur est comptée et la purge continue (sessions, tentatives, journal) ; test. Tâche 2.
- (b) Page de confidentialité : « dès que le refus date de plus de 30 jours » devient « lors de la première purge qui suit ces 30 jours ». Tâche 4.
- (c) `schemas.controler_motif_refus` : normaliser `\r\n` et `\r` en `\n` avant stockage et envoi ; test. Tâche 2.
