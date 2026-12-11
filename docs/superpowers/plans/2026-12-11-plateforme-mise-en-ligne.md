# Plateforme SahelPredict : mise en ligne sur le VPS partagé. Plan d'implémentation

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Mettre la plateforme (lots 1 à 3) en ligne sur `https://sahelpredict.golden-technologies.com`, accès réservé à l'équipe et à l'enseignant, sur un serveur partagé avec d'autres services en production, sans jamais toucher à ces services.

**Architecture:** Une composition Docker de production distincte (`plateforme/deploiement/docker-compose.prod.yml`, projet `sahelpredict` : db, api, web, caddy ; ni Mailpit ni port de base publié) n'expose qu'un point d'entrée, Caddy sur `127.0.0.1:8730`. Apache (déjà en place sur 80 et 443) relaie l'hôte public vers ce port ; certbot ajoute le HTTPS et la redirection. Le code arrive sur le serveur par une archive `git archive` du commit déployé (le dépôt GitHub est public ; seuls les fichiers du dépôt, jamais les secrets, y figurent), les images sont construites sur le serveur, les secrets ne vivent que dans `/home/<utilisateur>/sahelpredict/secrets/`. L'API gagne des réglages de production contrôlés au démarrage, un envoi SMTP chiffré (STARTTLS ou TLS) désactivé proprement tant que `smtp.env` n'existe pas, la fermeture de la demande d'accès publique et la création des comptes sur invitation (lien à usage unique affiché à l'administrateur).

**Tech Stack:** inchangée (FastAPI, PostgreSQL 17, Next.js 16, Caddy 2.11.1) ; Apache 2.4 et certbot du serveur ; scripts Bash ; tests pytest (API, composition) et une répétition locale de toute la chaîne Apache, Caddy, API avec l'image officielle `httpd:2.4`. Aucune dépendance Python ou npm nouvelle.

**Spec:** docs/superpowers/specs/2026-12-10-plateforme-web-design.md (sections 6, 9 et 12) ; reliquats : `.superpowers/sdd/2026-12-11-plateforme-lot3/final-review-findings.md` (« Reporté au plan de mise en ligne »).

## Global Constraints

- Toutes les contraintes globales du lot 3 (`docs/superpowers/plans/2026-12-11-plateforme-lot3.md`) s'appliquent, sauf « démonstration locale seulement » et « Mailpit seulement », remplacées par ce plan. Branche `zorom/plateforme-mise-en-ligne` (créée depuis la tête de `zorom/plateforme-lot-3`, `99bfb44`, tête des migrations `0007_consentement_notifications`) ; commits `git -c user.name="Abdoul Aziz ZOROM" commit ...` ; push de la branche par le coordinateur seulement (dépôt public), jamais de pull request ni de fusion par les implémenteurs.
- Rappels : aucun U+2013 ni U+2014 (contrôle `grep -rlP "\x{2013}|\x{2014}" plateforme docs README.md --exclude-dir=node_modules --exclude-dir=.next` vide avant chaque commit) ; typographie française (U+00A0 via `confiance.NBSP` dans le code) ; libellés fournis par l'API ; client OpenAPI régénéré après tout changement d'API ; `src/`, `modeles/`, `data/`, `reports/`, `tests/` (racine) intouchés ; les 13 tests du prototype restent verts.
- **Serveur partagé** : ne jamais arrêter, modifier, inspecter en écriture ni supprimer un conteneur, réseau, volume, image ou site Apache qui n'appartient pas au projet `sahelpredict`. Toute commande Docker passe par `plateforme/deploiement/compose.sh` (projet `-p sahelpredict`) ; interdits : `docker system|image|volume|network|builder prune`, `docker rm` ou `docker rmi` hors des noms `sahelpredict*`, `docker compose down -v`.
- **sudo** : seulement ces cinq commandes, à l'identique et avec `sudo -n` (échec plutôt qu'invite de mot de passe) :
  `/usr/bin/install -m 644 /home/<utilisateur>/sahelpredict/deploiement/sahelpredict.golden-technologies.com.conf /etc/apache2/sites-available/sahelpredict.golden-technologies.com.conf` ; `/usr/sbin/a2ensite sahelpredict.golden-technologies.com` ; `/usr/sbin/apache2ctl configtest` ; `/usr/sbin/apache2ctl graceful` ; `/usr/bin/certbot --apache --non-interactive --redirect -d sahelpredict.golden-technologies.com`. Ni `a2enmod`, ni autre fichier d'Apache, ni `/etc/cron*`, ni pare-feu.
- **Secrets** : uniquement dans `/home/<utilisateur>/sahelpredict/secrets/` (dossier 700, fichiers 600) ; jamais dans Git, jamais affichés, jamais en argument de commande ni dans l'historique du shell (générés sur le serveur par une commande qui écrit directement le fichier). Jamais de `set -x` dans les scripts. Aucun jeton, mot de passe ni lien d'accès dans un journal.
- **Dépôt public** : aucun fichier suivi par Git ne contient l'adresse IP du serveur, l'utilisateur SSH ni le nom des autres services. L'hôte SSH vient de la variable `SAHELPREDICT_HOTE` du shell de l'opérateur (valeur : section 17 de `CLAUDE.md`), jamais d'une valeur par défaut des scripts. Le nom de domaine public, lui, figure dans le site Apache.
- **Accès** : équipe et enseignant seulement (spec, section 9) ; demande d'accès publique fermée tant que la formalité ARCOD (loi n° 037-2026/ALP) n'est pas faite ; comptes créés par l'administrateur.
- **Les tests de bout en bout (`plateforme/web/e2e`) ne visent jamais la production** (ils restaurent la base par `pg_restore --clean` et publient des données fabriquées).
- **Tâche 12 (site rendu public)** : exécutée seulement après un accord explicite de A. A. ZOROM donné juste avant.
- **Migrations avant l'image** : la base de production est migrée à la tête Alembic de l'image déployée (`0007` ou plus récente) par cette image, **avant** que ses services api et web ne démarrent (étape 7 de `deployer.sh`, tâche 5) ; une image ne démarre jamais sur un schéma plus ancien que le sien.
- Les tâches 1 à 7 sont locales (TDD, sur la branche). **Les tâches 8 à 14 touchent le VPS** : chacune commence par ses contrôles en lecture seule, s'arrête au premier écart et dit comment revenir en arrière.

## Review Focus

1. **Un client envoie son propre `X-Forwarded-For`** à travers Apache : la limitation des tentatives doit porter sur sa vraie adresse (dernière valeur ajoutée par Apache), jamais sur la valeur forgée ni sur la passerelle Docker. Test `verifier_chaine.sh`, cas « adresse forgée » (tâche 6) et contrôle sur le serveur (tâche 13).
2. **« Mot de passe oublié » pendant que les courriels sont désactivés** : aucun jeton n'est créé, donc le lien que l'administrateur vient de remettre reste valable. Test `test_oubli_sans_courriels_ne_cree_pas_de_jeton` (tâche 2).
3. **Réglages de production incomplets ou dangereux** (cookie non sécurisé, adresse en `http` ou `localhost`, identifiants de base de développement, SMTP sans chiffrement ou sans identifiants) : l'API refuse de démarrer avec un message qui nomme la variable ; le déploiement s'arrête au contrôle de santé et affiche la commande de retour. Tests `test_reglages_production_refuses` (tâche 1) et `test_deploiement_echoue_proprement` (tâche 5).
4. **Le disque du serveur partagé se remplit** (journaux Docker, une image par version, sauvegardes) : journaux bornés à 3 × 10 Mo par service, deux versions d'images gardées, sauvegardes de plus de 14 jours supprimées. Tests `test_journaux_bornes` (tâche 4), `test_deux_versions_gardees` (tâche 5), `test_rotation_14_jours` (tâche 7).
5. **Un jeton passe dans les journaux d'Apache** par n'importe quel chemin portant `jeton=` (y compris la redirection HTTP vers HTTPS), ou Apache réécrit le `Referrer-Policy: no-referrer` de `/reinitialiser` : le jeton n'apparaît jamais, l'en-tête de l'application est conservé. Test `verifier_chaine.sh`, cas « journaux » et « en-têtes » (tâche 6).

## Décisions

1. **Acheminement du code** : `git archive` du commit, copiée par `scp`, construite sur le serveur. L'archive pèse une dizaine de mégaoctets contre environ 1,5 Go pour deux images (`docker save`) : la connexion de l'équipe est le goulot ; le serveur télécharge les images de base vite. Construction séquentielle (API puis site) pour limiter la charge sur le serveur partagé. Chemins archivés (ceux des `Dockerfile.dockerignore`, plus le déploiement) : `src modeles data/processed reports/previsions_prospectives requirements-prototype.txt plateforme/api plateforme/taches plateforme/donnees plateforme/web plateforme/caddy plateforme/deploiement`, sauf `plateforme/web/e2e` et `plateforme/api/tests`.
2. **Disposition sur le serveur** (`SAHELPREDICT_RACINE`, défaut `/home/<utilisateur>/sahelpredict`) : `sahelpredict.env` (réglages non secrets : version, port, réseau, adresse publique) ; `secrets/base.env` (`POSTGRES_PASSWORD`, `SAHELPREDICT_DATABASE_URL`, mot de passe de 64 caractères hexadécimaux) et `secrets/smtp.env` (créé plus tard par l'utilisateur) ; `versions/<commit>/` ; lien `courante` ; `deploiement/` (source du site Apache pour `install`) ; `sauvegardes/` ; `journaux/`. Les variables passent par `env_file` (visibles par `docker inspect` des seuls membres du groupe docker, déjà équivalents à root).
3. **Point d'entrée** : Caddy publié sur `127.0.0.1:8730` (port vérifié libre à la tâche 8). Réseau `relais` paramétré par `SAHELPREDICT_RESEAU` (préfixe /24, sans valeur par défaut) : `172.30.41` si aucun réseau ni route du serveur ne le recouvre, sinon `10.230.41` (vérifié de même). Caddy a l'adresse `.10`, la passerelle est `.1`, les adresses dynamiques sont prises dans `.128/25`.
4. **Adresse du client** : Apache ajoute l'adresse réelle à `X-Forwarded-For` ; Caddy (production) ne fait confiance qu'à la passerelle du réseau `relais` (`trusted_proxies static <passerelle>/32`, `trusted_proxies_strict`, lecture de droite à gauche) et transmet `{client_ip}` ; uvicorn garde `--forwarded-allow-ips=<réseau>.10`. La configuration Caddy de démonstration est inchangée.
5. **HSTS** : `Strict-Transport-Security: max-age=31536000` envoyé par Caddy de production, sans `includeSubDomains` ni `preload` (le domaine parent est partagé).
6. **Courriels** : tant que `secrets/smtp.env` n'existe pas, `courriels_actifs` est faux : aucun envoi n'est tenté, aucune notification de publication n'est préparée, « Mot de passe oublié » ne crée pas de jeton, et l'administrateur obtient les liens par `python -m taches.comptes inviter|lien`, qu'il transmet par ses propres moyens. L'activation se fait par `up -d --force-recreate api` (un simple `restart` ne relit pas `env_file`).
7. **Tâches planifiées** : crontab de l'utilisateur `admin`, dans un bloc balisé (`# >>> sahelpredict` à `# <<< sahelpredict`) installé de façon idempotente, sans toucher aux autres lignes. Préféré à un conteneur planificateur : rien de plus à construire ni à télécharger, visible par `crontab -l`, et la commande s'exécute dans l'image déployée. Heures du serveur (fuseau relevé à la tâche 8) : envoi des notifications chaque heure à la minute 17 ; sauvegarde chaque nuit à 02:30 ; purge le 1er du mois à 03:40. La publication mensuelle n'est pas planifiée : elle exige la relecture d'un administrateur.
8. **Sauvegardes** : `pg_dump -Fc` chaque nuit dans `sauvegardes/` (fichiers 600), vérifié par `pg_restore --list`, gardé 14 jours ; une sauvegarde nommée `avant-deploiement-<commit>` à chaque déploiement. Restauration d'essai dans une base temporaire `sahelpredict_restauration` du même conteneur.
9. **Retour arrière** : trois dossiers de version et les images des deux dernières versions sont gardés ; `revenir.sh` remet la version précédente sans reconstruire ; si une migration a eu lieu, restauration de la sauvegarde `avant-deploiement-<commit>`. Pour le site Apache (pas de `a2dissite` sans mot de passe) : réinstaller par la commande `install` autorisée un fichier qui ne contient qu'un commentaire, puis `configtest` et `graceful`.
10. **Ressources** : `restart: unless-stopped` ; mémoire maximale api 2 Go, web 512 Mo, db 1 Go, caddy 128 Mo ; journaux `json-file`, `max-size: 10m`, `max-file: 3`.

## Structure des fichiers

- API : `sahelapi/config.py`, `sahelapi/courriel.py`, `sahelapi/notifications.py`, `sahelapi/routes/auth.py`, `sahelapi/routes/meta.py`, `sahelapi/routes/admin_surveillance.py`, `sahelapi/schemas.py`, `sahelapi/gestion_comptes.py`, `sahelapi/libelles.py`, `plateforme/taches/comptes.py`, `plateforme/taches/envoyer_notifications.py`, `plateforme/taches/essai_courriel.py` ; tests `tests/faux_smtp.py`, `tests/test_production.py`, `tests/test_invitation.py`.
- Web : `src/lib/configuration-serveur.ts`, pages `(acces)/demande-acces`, `(acces)/connexion`, `(acces)/mot-de-passe-oublie`, `components/admin/VueEnsemble.tsx`, `components/compte/CompteContenu.tsx`.
- Déploiement (`plateforme/deploiement/`) : `docker-compose.prod.yml`, `Caddyfile`, `sahelpredict.env.exemple`, `compose.sh`, `preparer_racine.sh`, `deployer.sh`, `revenir.sh`, `sahelpredict.golden-technologies.com.conf`, `sauvegarder.sh`, `restaurer.sh`, `planifie.sh`, `installer_planification.sh`, `README.md` ; `repetition/httpd-repetition.conf`, `repetition/verifier_chaine.sh` ; tests `tests/test_composition.py`, `tests/test_deploiement.py`, `tests/test_exploitation.py` (lancés par `~/.venvs/sahelpredict-plateforme/bin/python -m pytest plateforme/deploiement/tests -q` depuis la racine).

## Partie A : code (local)

### Task 1: Réglages de production, envoi SMTP chiffré, garde-fou des liens sur tous les courriels

**Files:**
- Create: `plateforme/api/tests/faux_smtp.py`, `plateforme/api/tests/test_production.py`, `plateforme/taches/essai_courriel.py`
- Modify: `sahelapi/config.py`, `sahelapi/courriel.py`, `sahelapi/notifications.py`, `sahelapi/exports/contexte.py`, `plateforme/taches/envoyer_notifications.py`

**Interfaces:**
- Produces:
  - `Reglages` gagne : `environnement: Literal["developpement", "production"] = "developpement"` ; `smtp_hote: str | None = None` (chaîne vide lue comme `None` ; en développement, non fourni devient `"localhost"`, comportement actuel inchangé) ; `smtp_utilisateur: str | None = None` ; `smtp_mot_de_passe: SecretStr | None = None` ; `smtp_securite: Literal["aucune", "starttls", "tls"] | None = None` (non fourni : port 465 donne `tls`, 587 `starttls`, autre `aucune`) ; `demande_acces_ouverte: bool = True` (utilisé tâche 2) ; propriété `courriels_actifs: bool` (`smtp_hote is not None`).
  - Contrôles en production (`model_validator`, `ValueError` dont le message nomme la variable `SAHELPREDICT_...` fautive) : `cookie_securise` vrai ; `origine_web` et `url_web` en `https://` et sans `localhost` ni `127.0.0.1` ; `database_url` sans le mot de passe de développement (`:sahelpredict@`) ; si `smtp_hote` est fourni : `smtp_securite` dans {`starttls`, `tls`}, `smtp_utilisateur` et `smtp_mot_de_passe` fournis, domaine de `courriel_expediteur` ne finissant pas par `.local`.
  - `courriel.CourrielsDesactives(Exception)` ; `courriel.envoyer(destinataire, sujet, texte, entetes=None) -> None` : lève `CourrielsDesactives` sans connexion si `not courriels_actifs` ; ajoute `Date` (`email.utils.format_datetime`, UTC) et `Message-ID` (`email.utils.make_msgid(domain=<domaine de l'expéditeur>)`) ; `tls` : `smtplib.SMTP_SSL(..., context=_contexte_tls())` ; `starttls` : `SMTP`, `ehlo`, `starttls(context=_contexte_tls())`, `ehlo` (jamais de repli en clair) ; `login` si un utilisateur est fourni ; délai de 10 s. `courriel._contexte_tls() -> ssl.SSLContext` = `ssl.create_default_context()` (remplacé dans les tests). `envoyer_sans_erreur` renvoie `False` sur `CourrielsDesactives` (journal de niveau INFO, sans texte).
  - **Garde-fou étendu à tout courriel** (reliquat du lot 3 : il ne protégeait que les courriels de publication) : `courriel.AdresseWebLocale(Exception)` (déplacée depuis `notifications`, qui la réexporte) et `courriel.controler_adresses() -> None`, appelée par `courriel.envoyer` juste après le contrôle `CourrielsDesactives`, donc pour chaque courriel (ouverture d'accès par `valider`, invitation par `inviter` de la tâche 2, réinitialisation, refus, publication avec son lien de désabonnement, essai). Elle lève `AdresseWebLocale` sans ouvrir de connexion si l'hôte SMTP n'est pas local et que `url_web` ou `origine_web` désigne la machine locale. Comparaison par analyse, plus par sous-chaîne : hôte SMTP `strip().lower()` dans `HOTES_SMTP_LOCAUX` (`localhost`, `127.0.0.1`, `::1`, `mailpit`) ; hôte web = `urllib.parse.urlsplit(adresse).hostname` (déjà en minuscules) dans `HOTES_WEB_LOCAUX` (`localhost`, `127.0.0.1`, `::1`). `envoyer_sans_erreur` renvoie `False` (avertissement avec le seul type).
  - `notifications.controler_configuration()` lève `CourrielsDesactives` puis délègue à `courriel.controler_adresses()` ; `notifications.preparer` renvoie 0 sans créer de ligne si les courriels sont désactivés ; `BilanEnvoi.refus == "CourrielsDesactives"` dans ce cas.
  - `exports.contexte.nombre_fr(x, decimales=0)` : `NaN`, `+inf` et `-inf` (`not math.isfinite(x)`) renvoient `"n. d."` au lieu de lever `decimal.InvalidOperation` ; `None` renvoie toujours `""`.
  - `taches.envoyer_notifications.message(bilan)` pour ce refus : « Courriels de publication : envoi désactivé (aucun serveur SMTP configuré). »
  - `python -m taches.essai_courriel DESTINATAIRE` → code 0 et « Courriel d'essai envoyé à {destinataire}. » ; code 1 et « Courriels désactivés : aucun serveur SMTP configuré (secrets/smtp.env). » ; code 1 et « Échec de l'envoi ({type}). » sur exception (type seul).
  - `tests/faux_smtp.py` : `FauxSMTP(mode: Literal["clair", "starttls", "tls"], certificat: Path, cle: Path, utilisateur: str | None = None, mot_de_passe: str | None = None, starttls_annonce: bool = True)`, gestionnaire de contexte (fil `socketserver`), attributs `port`, `messages: list[EmailMessage]`, `connexions: list[dict]` (`{"tls": bool, "auth": str | None}`) ; en mode `starttls`, refuse `AUTH` et `MAIL` avant `STARTTLS` (530). Fixture `certificat_local` : `openssl req -x509 -newkey rsa:2048 -nodes -days 1 -subj /CN=localhost -addext subjectAltName=DNS:localhost,IP:127.0.0.1` dans `tmp_path` (test ignoré avec un motif explicite si `openssl` est absent).

- [ ] **Step 1: Écrire les tests qui échouent** (`tests/test_production.py`, réglages construits par `Reglages(_env_file=None, ...)` ou par `monkeypatch.setenv` puis `reglages.cache_clear()`) :
  - `test_reglages_developpement_inchanges` : sans variable SMTP, `smtp_hote == "localhost"`, `smtp_port == 1025`, `smtp_securite == "aucune"`, `courriels_actifs` vrai, `demande_acces_ouverte` vrai ; `SAHELPREDICT_SMTP_HOTE=""` donne `courriels_actifs` faux.
  - `test_reglages_production_valides` : adresse `https://sahelpredict.golden-technologies.com`, cookie sécurisé, sans SMTP : `courriels_actifs` faux ; avec hôte, port 587, utilisateur, mot de passe : `smtp_securite == "starttls"`.
  - `test_reglages_production_refuses` (paramétré, chaque cas lève `ValidationError` dont le texte contient la variable) : cookie faux (`SAHELPREDICT_COOKIE_SECURISE`) ; `http://` et `https://localhost` (`SAHELPREDICT_URL_WEB`, `SAHELPREDICT_ORIGINE_WEB`) ; base `...sahelpredict:sahelpredict@...` (`SAHELPREDICT_DATABASE_URL`) ; port 25 sans sécurité (`SAHELPREDICT_SMTP_PORT`) ; hôte sans utilisateur (`SAHELPREDICT_SMTP_UTILISATEUR`) ; expéditeur `@sahelpredict.local` (`SAHELPREDICT_COURRIEL_EXPEDITEUR`).
  - `test_envoi_starttls` : `FauxSMTP("starttls", utilisateur="u", mot_de_passe="p")` ; un message reçu, `connexions[0] == {"tls": True, "auth": "u"}` ; en-têtes `Date` présent et `Message-ID` finissant par `@exemple.org>` (expéditeur `SahelPredict <ne-pas-repondre@exemple.org>`).
  - `test_envoi_tls_implicite` : mode `tls`, port quelconque, `smtp_securite="tls"` : message reçu, `tls` vrai.
  - `test_starttls_jamais_en_clair` : `FauxSMTP("clair", starttls_annonce=False)` avec `smtp_securite="starttls"` : `smtplib.SMTPNotSupportedError`, aucun message reçu.
  - `test_certificat_non_reconnu_refuse` : sans remplacer `_contexte_tls`, `ssl.SSLCertVerificationError`, aucun message reçu.
  - `test_courriels_desactives` : `envoyer` lève `CourrielsDesactives` sans ouvrir de connexion (`socket.create_connection` remplacé par une fonction qui échoue le test) ; `envoyer_sans_erreur` renvoie `False`.
  - `test_publication_sans_courriels` : publier avec un abonné actif : 0 ligne `notifications`, `details.notifications == 0` ; `envoyer_en_attente(bd).refus == "CourrielsDesactives"` ; message exact de `taches.envoyer_notifications`.
  - `test_essai_courriel` : les trois codes de sortie et messages ci-dessus (`capsys`).
  - `test_garde_fou_sur_chaque_courriel` (paramétré par type, hôte SMTP `smtp.exemple.org` et `url_web` `http://localhost:3000`, `socket.create_connection` remplacé par une fonction qui échoue le test) : ouverture d'accès (`gestion_comptes.valider` : compte quand même `actif`, aucun envoi), réinitialisation (`POST /auth/mot-de-passe-oublie` : 202 inchangé, aucun envoi), refus (`gestion_comptes.refuser`), publication (`envoyer_en_attente` : `refus == "AdresseWebLocale"`, lignes laissées `en_attente`) ; chaque fois un avertissement contenant `AdresseWebLocale` et jamais le texte du courriel. Le cas invitation est ajouté par la tâche 2 (`test_inviter_garde_fou`).
  - `test_garde_fou_analyse_les_adresses` : locales : `http://127.0.0.1:3000/`, `http://LOCALHOST:3000`, `http://[::1]:3000` ; non locales : `https://localhost.exemple.org`, `https://exemple.org/localhost` (faux positifs de l'ancienne comparaison par sous-chaîne) ; hôte SMTP `Mailpit` reconnu comme local.
  - `test_nombre_fr_non_fini` : `nombre_fr(float("nan"))`, `nombre_fr(float("inf"), 1)` et `nombre_fr(float("-inf"))` valent `"n. d."` ; `nombre_fr(None) == ""` ; `nombre_fr(170.5) == "171"` (arrondi inchangé).
- [ ] **Step 2:** `cd plateforme/api && ~/.venvs/sahelpredict-plateforme/bin/python -m pytest tests/test_production.py -q` ; attendu : FAIL.
- [ ] **Step 3: Implémenter** les interfaces ci-dessus ; les tests existants du garde-fou du lot 3 (`test_notifications.py`) restent verts sans changement d'attente.
- [ ] **Step 4:** suite complète de l'API (tests lents compris) et 13 tests du prototype ; attendu : PASS (les tests qui lisent Mailpit restent verts : le développement garde `localhost:1025` en clair).
- [ ] **Step 5: Commit** : `git -c user.name="Abdoul Aziz ZOROM" commit -m "Mise en ligne : réglages de production contrôlés, SMTP chiffré (STARTTLS ou TLS), garde-fou des liens sur tous les courriels, nombres non finis"`.

### Task 2: Accès sur invitation (API et ligne de commande)

**Files:**
- Create: `plateforme/api/tests/test_invitation.py`
- Modify: `sahelapi/routes/auth.py`, `sahelapi/routes/meta.py`, `sahelapi/routes/admin_surveillance.py`, `sahelapi/schemas.py`, `sahelapi/gestion_comptes.py`, `sahelapi/libelles.py`, `plateforme/taches/comptes.py`, `plateforme/api/openapi.json` (régénéré)

**Interfaces:**
- Consumes: `reglages().demande_acces_ouverte`, `reglages().courriels_actifs` (tâche 1) ; `securite.creer_jeton_reinitialisation`.
- Produces:
  - `POST /api/v1/auth/demande-acces` fermée : 403 `MESSAGE_DEMANDE_FERMEE` avant toute limitation ou écriture = « Les demandes d'accès en ligne sont fermées pour le moment : la plateforme est ouverte sur invitation de l'équipe SahelPredict. Pour toute question, contactez la personne qui vous a communiqué cette adresse. »
  - `GET /api/v1/configuration` (public, sans session) → `ConfigurationSortie` {`demande_acces_ouverte: bool`, `courriels_actifs: bool`, `message_demande_fermee: str | None`, `message_courriels_desactives: str | None`} ; ce dernier = « L'envoi de courriels n'est pas encore en service : pour recevoir un lien de réinitialisation, contactez l'administrateur de la plateforme. »
  - `POST /auth/mot-de-passe-oublie` : si `not courriels_actifs`, aucun jeton créé ni supprimé, même réponse 202.
  - `ApercuSortie.courriels_actifs: bool` et `ApercuSortie.message_courriels: str | None` = « Courriels désactivés : aucun serveur d'envoi n'est configuré, aucun courriel ne part (accès, réinitialisation, publications). Lien d'accès ou de réinitialisation : python -m taches.comptes lien COURRIEL. »
  - `gestion_comptes.inviter(bd, courriel, nom, organisation, fonction, admin=False) -> tuple[Compte, str]` : compte `actif` avec une empreinte aléatoire inutilisable, jeton de 72 h (`DUREE_LIEN_ACCES`), journal `compte_invite` (sans jeton) ; renvoie le lien `{url_web}/reinitialiser?jeton=...` ; envoie aussi le courriel d'ouverture si les courriels sont actifs. `gestion_comptes.lien_acces(bd, compte) -> str` : compte `actif` exigé (sinon `ErreurCompte` « Lien possible seulement pour un compte actif. »), nouveau jeton de 72 h qui invalide les précédents, journal `lien_acces_cree`. Libellés : `compte_invite` « Compte créé sur invitation », `lien_acces_cree` « Lien d'accès créé ».
  - `python -m taches.comptes inviter COURRIEL --nom --organisation --fonction [--admin]` et `python -m taches.comptes lien COURRIEL` : impriment « Lien à transmettre par vos propres moyens (usage unique, valable 72 heures) : » puis le lien sur sa propre ligne ; code 0 ; erreurs en code 1 comme les autres sous-commandes.

- [ ] **Step 1: Écrire les tests qui échouent** :
  - `test_demande_acces_fermee` : 403, message exact, aucun `Compte` ni `Tentative` créé ; `test_demande_acces_ouverte_par_defaut` : 202 inchangé.
  - `test_configuration_publique` : sans session, les deux états, messages exacts (`None` quand ouvert ou actif).
  - `test_oubli_sans_courriels_ne_cree_pas_de_jeton` : après `lien`, un « mot de passe oublié » laisse le jeton de l'administrateur valable (`POST /auth/reinitialiser` → 204).
  - `test_apercu_signale_courriels_desactives` (et `None` quand actifs).
  - `test_inviter_cree_compte_actif_et_affiche_lien` : sortie avec le lien, compte `actif`, rôle selon `--admin`, journal `compte_invite` sans le jeton dans `details` ; le jeton permet de choisir le mot de passe puis de se connecter.
  - `test_lien_invalide_le_precedent`, `test_lien_refuse_compte_non_actif` (code 1, message exact), `test_inviter_courriel_existant_refuse` (code 1).
  - `test_inviter_garde_fou` : hôte SMTP non local et `url_web` locale : aucun envoi (garde-fou de la tâche 1), mais le compte est créé et le lien imprimé.
- [ ] **Step 2:** `pytest tests/test_invitation.py -q` ; attendu : FAIL.
- [ ] **Step 3: Implémenter** ; régénérer `openapi.json` (`python -m sahelapi.openapi`).
- [ ] **Step 4:** suite complète de l'API (dont `test_contrat_a_jour`) et prototype ; attendu : PASS.
- [ ] **Step 5: Commit** : `git -c user.name="Abdoul Aziz ZOROM" commit -m "Mise en ligne : demande d'accès fermable, configuration publique, comptes sur invitation avec lien à usage unique"`.

### Task 3: Interface : accès sur invitation et courriels désactivés

**Files:**
- Create: `plateforme/web/src/lib/configuration-serveur.ts` (+ test)
- Modify: `src/lib/api/types.ts` (généré par `npm run api:types`), `src/app/(acces)/demande-acces/page.tsx`, `src/app/(acces)/connexion/page.tsx`, `src/app/(acces)/mot-de-passe-oublie/page.tsx`, `src/components/admin/VueEnsemble.tsx`, `src/components/compte/CompteContenu.tsx` et leurs tests

**Interfaces:**
- Consumes: `GET /api/v1/configuration`, `ApercuSortie.courriels_actifs`, `ApercuSortie.message_courriels` (tâche 2).
- Produces:
  - `lireConfiguration(): Promise<ConfigurationSortie>` (`apiServeur({ redirigerSi401: false })`, l'erreur remonte).
  - `/demande-acces` fermée : titre « Demander un accès », message de l'API en `role="status"`, lien « Se connecter » ; aucun formulaire.
  - `/connexion` fermée : « Pas encore de compte ? Demander un accès » remplacé par « Accès sur invitation de l'équipe SahelPredict. ».
  - `/mot-de-passe-oublie` sans courriels : message de l'API en `role="status"` à la place du formulaire.
  - Vue d'ensemble : `message_courriels` dans la carte des courriels ; commande de relance masquée quand les courriels sont désactivés.
  - Compte, section `#notifications`, sans courriels : « Les courriels ne sont pas encore en service : votre choix s'appliquera aux publications qui suivront leur mise en service. »

- [ ] **Step 1: Écrire les tests qui échouent** (Vitest) : chaque page et composant dans les deux états (formulaire absent et message affiché, ou comportement actuel inchangé).
- [ ] **Step 2:** `npm run test` ; attendu : FAIL.
- [ ] **Step 3: Implémenter.**
- [ ] **Step 4:** test, lint, typecheck, build ; vérification visuelle sur `sahelpredict_lot3` (procédure du lot 3) avec l'API lancée deux fois : comme au lot 3, puis avec `SAHELPREDICT_DEMANDE_ACCES_OUVERTE=false SAHELPREDICT_SMTP_HOTE=""` ; axe en clair et en sombre et 360 px sur `/demande-acces`, `/connexion`, `/mot-de-passe-oublie` dans les deux états ; attendu : aucune violation, aucun débordement.
- [ ] **Step 5: Commit** : `git -c user.name="Abdoul Aziz ZOROM" commit -m "Plateforme web : demande d'accès fermée, courriels désactivés signalés"`.

### Task 4: Composition de production et Caddy

**Files:**
- Create: `plateforme/deploiement/docker-compose.prod.yml`, `plateforme/deploiement/Caddyfile`, `plateforme/deploiement/sahelpredict.env.exemple`, `plateforme/deploiement/compose.sh`, `plateforme/deploiement/tests/exemple.env`, `plateforme/deploiement/tests/test_composition.py`

**Interfaces:**
- Produces:
  - `compose.sh ARGS...` : `docker compose -p "${SAHELPREDICT_PROJET:-sahelpredict}" --env-file "$SAHELPREDICT_RACINE/sahelpredict.env" -f <dossier du script>/docker-compose.prod.yml ARGS...` (`SAHELPREDICT_RACINE` par défaut `/home/<utilisateur>/sahelpredict`) ; `set -euo pipefail`.
  - `sahelpredict.env.exemple` : `SAHELPREDICT_VERSION=`, `SAHELPREDICT_PORT=8730`, `SAHELPREDICT_RESEAU=` (vide : à fixer après la tâche 8), `SAHELPREDICT_URL_PUBLIQUE=https://sahelpredict.golden-technologies.com`, `SAHELPREDICT_SECRETS=/home/<utilisateur>/sahelpredict/secrets`. Variables obligatoires dans la composition par `${...:?message}` : `VERSION`, `RESEAU`, `URL_PUBLIQUE`, `SECRETS`.
  - Services (décision 10 pour toutes les ressources) : `db` (`postgres:17-alpine`, `env_file: ${SAHELPREDICT_SECRETS}/base.env`, `POSTGRES_USER`/`POSTGRES_DB` `sahelpredict`, volume `pgdata`, aucun port, pas de `initdb`) ; `api` (construit par `plateforme/api/Dockerfile`, `image: sahelpredict-api:${SAHELPREDICT_VERSION}`, argument `SAHELPREDICT_COMMIT=${SAHELPREDICT_VERSION}`, `env_file` : `base.env` puis `{path: ${SAHELPREDICT_SECRETS}/smtp.env, required: false}`, `SAHELPREDICT_ENVIRONNEMENT=production`, `SAHELPREDICT_COOKIE_SECURISE=true`, `SAHELPREDICT_ORIGINE_WEB` et `SAHELPREDICT_URL_WEB` = `${SAHELPREDICT_URL_PUBLIQUE}`, `SAHELPREDICT_DEMANDE_ACCES_OUVERTE=false`, commande uvicorn avec `--proxy-headers --forwarded-allow-ips=${SAHELPREDICT_RESEAU}.10`, volume `travail`, aucun port) ; `web` (`image: sahelpredict-web:${SAHELPREDICT_VERSION}`, `SAHELPREDICT_API_INTERNE=http://api:8000`, `SAHELPREDICT_ORIGINE_WEB=${SAHELPREDICT_URL_PUBLIQUE}`) ; `caddy` (`caddy:2.11.1-alpine`, `./Caddyfile` en lecture seule, `SAHELPREDICT_PASSERELLE=${SAHELPREDICT_RESEAU}.1`, port `127.0.0.1:${SAHELPREDICT_PORT}:3000`, `ipv4_address: ${SAHELPREDICT_RESEAU}.10`). Réseau `relais` : `subnet ${RESEAU}.0/24`, `ip_range ${RESEAU}.128/25`, `gateway ${RESEAU}.1`. Pas de Mailpit.
  - `Caddyfile` de production : mêmes en-têtes et même limite de 51 Mio que la démonstration, plus `Strict-Transport-Security "max-age=31536000"` (sans `?`, pas de `includeSubDomains`) ; options globales `admin off`, `auto_https off`, `servers { trusted_proxies static {$SAHELPREDICT_PASSERELLE}/32 ; trusted_proxies_strict ; client_ip_headers X-Forwarded-For }` ; `header_up X-Forwarded-For {client_ip}` sur les deux relais ; aucun journal d'accès.

- [ ] **Step 1: Écrire les tests qui échouent** (`test_composition.py`, via `docker compose -f ... --env-file tests/exemple.env config --format json` ; `exemple.env` : `RESEAU=172.30.42`, `PORT=8731`, `SECRETS` vers un dossier de test contenant un `base.env` factice) :
  - `test_services_attendus` : exactement `{db, api, web, caddy}`.
  - `test_seul_caddy_publie_un_port` : seul `caddy` a des ports, `host_ip == "127.0.0.1"`, publié `8731`, cible `3000`.
  - `test_reglages_production` : valeurs d'environnement de l'API ci-dessus ; aucune variable `SAHELPREDICT_SMTP_*` écrite dans la composition ; `smtp.env` facultatif.
  - `test_journaux_bornes` : chaque service : `json-file`, `max-size 10m`, `max-file 3` ; `test_ressources` : `restart unless-stopped` et les quatre limites de mémoire.
  - `test_reseau_relais` : sous-réseau, plage, passerelle, adresse de Caddy, `--forwarded-allow-ips=172.30.42.10`.
  - `test_variables_obligatoires` : sans `SAHELPREDICT_RESEAU`, `config` échoue avec le message.
  - `test_caddyfile_valide` : `docker run --rm -e SAHELPREDICT_PASSERELLE=172.30.42.1 -v .../Caddyfile:/etc/caddy/Caddyfile:ro caddy:2.11.1-alpine caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile` → code 0.
  - `test_entetes_alignes_sur_la_demo` : chaque ligne du bloc `header { ... }` de `plateforme/caddy/Caddyfile` figure dans celui de production, qui ajoute HSTS.
- [ ] **Step 2:** `~/.venvs/sahelpredict-plateforme/bin/python -m pytest plateforme/deploiement/tests/test_composition.py -q` ; attendu : FAIL.
- [ ] **Step 3: Implémenter.**
- [ ] **Step 4:** les tests ; `bash -n` et `shellcheck` (s'il est installé) sur `compose.sh` ; attendu : PASS.
- [ ] **Step 5: Commit** : `git -c user.name="Abdoul Aziz ZOROM" commit -m "Mise en ligne : composition de production (sans Mailpit ni port de base), Caddy derrière Apache"`.

### Task 5: Déploiement idempotent et retour arrière, répétés en local

**Files:**
- Create: `plateforme/deploiement/preparer_racine.sh`, `plateforme/deploiement/deployer.sh`, `plateforme/deploiement/revenir.sh`, `plateforme/deploiement/tests/test_deploiement.py`

**Interfaces:**
- Consumes: `compose.sh`, `docker-compose.prod.yml` (tâche 4) ; `python -m taches.initialiser`.
- Produces (options communes : `--hote HOTE|local` (défaut `$SAHELPREDICT_HOTE`, aucun défaut écrit ; `local` exécute par `bash -c` et `cp` au lieu de `ssh` et `scp`), `--racine` (défaut `/home/<utilisateur>/sahelpredict`)) :
  - `preparer_racine.sh` : crée les dossiers de la décision 2 (`secrets` et `sauvegardes` en 700), copie `sahelpredict.env.exemple` en `sahelpredict.env` s'il est absent, génère `secrets/base.env` (600) sur la machine cible par `python3 -c 'import secrets; print(secrets.token_hex(32))'` sans jamais l'afficher ; refuse d'écraser un `base.env` existant (message, code 1).
  - `deployer.sh [--a-blanc] [--archive-seulement FICHIER] [COMMIT]` (défaut `HEAD`, abrégé à 12 caractères) : (1) archive (décision 1) ; (2) contrôles : `base.env` présent en 600, `SAHELPREDICT_RESEAU` renseigné, au moins 8 Gio libres (`df`), port libre ou tenu par le Caddy du projet, sinon arrêt « Port {port} déjà utilisé par un autre service. » ; (3) copie et extraction dans `versions/<commit>/` ; (4) si la base du projet tourne : `sauvegarder.sh --etiquette avant-deploiement-<commit>` (tâche 7 ; ignoré avec un avertissement tant que le script n'existe pas dans la version courante) ; (5) `compose.sh build api` puis `build web` avec `SAHELPREDICT_VERSION=<commit>` ; (6) `SAHELPREDICT_VERSION` et `SAHELPREDICT_VERSION_PRECEDENTE` réécrits dans `sahelpredict.env`, lien `courante` ; (7) migration avant démarrage : `compose.sh up -d --no-build db` (attente `healthy`), puis `compose.sh run --rm --no-deps api python -m taches.initialiser` avec la nouvelle image (migrations jusqu'à sa tête, `0007` ou plus récente, et chargement idempotent), puis `compose.sh run --rm --no-deps api alembic current` doit contenir `(head)`, sinon arrêt avant tout démarrage d'api et web ; (8) `compose.sh up -d --no-build --remove-orphans`, attente de l'état `healthy` d'api et web (180 s) ; (9) contrôles : `curl http://127.0.0.1:$PORT/api/v1/sante` contient `"statut":"ok"`, `/connexion` répond 200, Caddy a l'adresse `<réseau>.10` ; (10) ménage : trois dossiers de version et les images `sahelpredict-api` et `sahelpredict-web` des deux dernières versions gardés. Tout échec après (6) : code 1, « Échec du contrôle de santé » et la commande `revenir.sh` à lancer. `--a-blanc` affiche les étapes sans rien exécuter sur la cible.
  - `revenir.sh [--avec-restauration FICHIER]` : remet `SAHELPREDICT_VERSION_PRECEDENTE` et le lien `courante`, `up -d --no-build`, mêmes contrôles de santé ; avec l'option, `restaurer.sh --production FICHIER` (tâche 7) avant le démarrage de l'API. Sans l'option, refuse (code 1, message proposant `--avec-restauration` et la sauvegarde `avant-deploiement-<commit>`) si la révision Alembic de la base n'est pas connue des migrations de la version précédente (`alembic current` lancé avec l'ancienne image).

- [ ] **Step 1: Écrire les tests qui échouent** (`test_deploiement.py`, sur une racine de répétition `~/.local/state/sahelpredict-repetition`, projet `SAHELPREDICT_PROJET=sahelpredict-repetition`, réseau `172.30.42`, port `8731`, hôte `local`) :
  - `test_archive_contenu` (`--archive-seulement`) : contient `plateforme/deploiement/docker-compose.prod.yml`, `modeles/`, `data/processed/` ; ne contient ni `data/raw`, ni `notebooks`, ni `plateforme/web/e2e`, ni `plateforme/api/tests`, ni `node_modules`, ni `.env` ; moins de 30 Mo.
  - `test_a_blanc_ne_touche_rien` : aucune image, aucun conteneur, aucun dossier `versions/` créé.
  - `test_preparer_racine` : droits 700 et 600, `base.env` non affiché sur la sortie, refus d'écraser.
  - `test_port_occupe_refuse` : un `python -m http.server --bind 127.0.0.1 8731` occupe le port : code 1 et message exact, aucune construction.
  - `test_deploiement_puis_retour` (marqué `lent`) : déployer le commit de la tâche 4, puis `HEAD` ; santé correcte ; `alembic current` de la base de répétition à la tête (`0007_consentement_notifications` ou plus récente) ; l'heure de démarrage du conteneur api est postérieure à la fin de la migration (`docker inspect` contre la sortie horodatée du déploiement) ; `/api/v1/configuration` indique `demande_acces_ouverte` faux et `courriels_actifs` faux ; `revenir.sh` remet le commit de la tâche 4 sans construction (images présentes).
  - `test_deploiement_echoue_proprement` (marqué `lent`) : `SAHELPREDICT_URL_PUBLIQUE=http://exemple.org` : code 1, message de santé, commande de retour affichée ; le journal de l'API contient le nom de la variable fautive.
  - `test_deux_versions_gardees` (marqué `lent`) : après trois déploiements, deux étiquettes par image et trois dossiers de version.
- [ ] **Step 2:** lancer les tests ; attendu : FAIL.
- [ ] **Step 3: Implémenter** (`set -euo pipefail`, jamais `set -x`, chaque commande distante passe par une fonction `distant` unique).
- [ ] **Step 4:** les tests (la pile de répétition reste en place pour les tâches 6 et 7) ; `bash -n` et `shellcheck` ; attendu : PASS.
- [ ] **Step 5: Commit** : `git -c user.name="Abdoul Aziz ZOROM" commit -m "Mise en ligne : déploiement idempotent par archive Git, contrôles de santé, retour à la version précédente"`.

### Task 6: Site Apache et répétition de toute la chaîne

**Files:**
- Create: `plateforme/deploiement/sahelpredict.golden-technologies.com.conf`, `plateforme/deploiement/repetition/httpd-repetition.conf`, `plateforme/deploiement/repetition/verifier_chaine.sh`

**Interfaces:**
- Consumes: pile de répétition de la tâche 5 (Caddy sur `127.0.0.1:8731`).
- Produces:
  - Site Apache (HTTP seulement, certbot le recopie en `-le-ssl.conf` et ajoute la redirection) : `<VirtualHost *:80>`, `ServerName sahelpredict.golden-technologies.com`, `ProxyRequests Off`, `ProxyPreserveHost On`, `ProxyPass /.well-known/acme-challenge/ !` avant `ProxyPass / http://127.0.0.1:8730/` et `ProxyPassReverse / http://127.0.0.1:8730/`, `RequestHeader set X-Forwarded-Proto expr=%{REQUEST_SCHEME}`, `Header setifempty Referrer-Policy "strict-origin-when-cross-origin"` (table « onsuccess » : la valeur de l'application gagne toujours), `SetEnvIf Request_URI "^/(desabonnement|reinitialiser)(/|$)" nolog`, `SetEnvIfExpr "%{QUERY_STRING} =~ /(^|&)jeton=/" nolog`, `ErrorLog ${APACHE_LOG_DIR}/sahelpredict_error.log`, `CustomLog ${APACHE_LOG_DIR}/sahelpredict_access.log combined env=!nolog`. Aucun autre en-tête de sécurité (laissés à l'application et à Caddy). Modules requis : `proxy`, `proxy_http`, `headers`, `setenvif`, `rewrite` (redirection de certbot), `ssl` (certbot).
  - `httpd-repetition.conf` : `ServerRoot /usr/local/apache2`, `Listen 127.0.0.1:8780`, `LoadModule` des modules requis plus `mpm_event`, `authz_core`, `unixd`, `log_config`, `alias`, `Define APACHE_LOG_DIR /usr/local/apache2/logs`, `Include` d'une copie du site où `*:80` devient `*:8780` et `8730` devient `8731`.
  - `verifier_chaine.sh` : lance `httpd:2.4` (`--network host`, journaux dans un dossier temporaire), exécute les cas ci-dessous, affiche « OK » ou le premier écart, arrête le conteneur dans tous les cas (`trap`).

- [ ] **Step 1: Écrire les cas qui échouent** (dans `verifier_chaine.sh`, avant le site Apache) :
  - syntaxe : `httpd -t` → `Syntax OK`.
  - « adresse forgée » : cinq `POST /api/v1/auth/mot-de-passe-oublie` (en-tête `Origin` de production) depuis `curl --interface 127.0.0.2`, chacun avec un `X-Forwarded-For: 198.51.100.<i>` différent : le sixième depuis 127.0.0.2 → 429 ; puis depuis `127.0.0.3` → 202 ; dans la base de répétition, `tentatives.ip` contient 127.0.0.2 et 127.0.0.3, jamais `198.51.100.*` ni `172.30.42.1`.
  - « journaux » : `GET /desabonnement?jeton=ESSAI-<aléa>`, `GET /reinitialiser?jeton=ESSAI-<aléa>`, `GET /connexion?jeton=ESSAI-<aléa>` : aucune trace de `ESSAI-` dans `sahelpredict_access.log` ; `GET /connexion` y figure.
  - « en-têtes » : `/reinitialiser?jeton=x` garde `Referrer-Policy: no-referrer` ; `/connexion` a `strict-origin-when-cross-origin`, `X-Frame-Options: DENY` et `Strict-Transport-Security: max-age=31536000` ; `Set-Cookie` de connexion (compte créé par `taches.comptes creer` avec `--mot-de-passe` aléatoire du script, jamais affiché) porte `Secure`, `HttpOnly`, `SameSite=lax`.
  - « fermeture » : `POST /api/v1/auth/demande-acces` → 403 avec le message ; `/demande-acces` contient le message et pas de formulaire.
  - « exposition » : `compose.sh ps --format json` : seul `caddy` publie un port, sur 127.0.0.1.
- [ ] **Step 2:** `bash plateforme/deploiement/repetition/verifier_chaine.sh` ; attendu : FAIL (site absent).
- [ ] **Step 3: Écrire le site Apache et la configuration de répétition.**
- [ ] **Step 4:** le script ; attendu : « OK » pour chaque cas.
- [ ] **Step 5: Commit** : `git -c user.name="Abdoul Aziz ZOROM" commit -m "Mise en ligne : site Apache (adresse du client, jetons hors des journaux), répétition de la chaîne Apache, Caddy, API"`.

### Task 7: Sauvegardes, restauration, tâches planifiées et documentation d'exploitation

**Files:**
- Create: `plateforme/deploiement/sauvegarder.sh`, `restaurer.sh`, `planifie.sh`, `installer_planification.sh`, `README.md`, `plateforme/deploiement/tests/test_exploitation.py`, `plateforme/api/tests/test_codes_sortie.py`
- Modify: `plateforme/taches/envoyer_notifications.py`, `plateforme/taches/purger.py` (codes de sortie), `plateforme/README.md` (« Limites connues », codes de sortie, renvoi vers le déploiement)

**Interfaces:**
- Consumes: `compose.sh` ; pile de répétition.
- Produces :
  - `sauvegarder.sh [--etiquette NOM]` : `compose.sh exec -T db pg_dump -U sahelpredict -d sahelpredict -Fc` vers `sauvegardes/sahelpredict-<AAAAMMJJ-HHMMSS>[-NOM].dump.partiel` (umask 077), vérifié par `pg_restore --list` (dans le conteneur, par l'entrée standard), renommé en `.dump` ; supprime les `sahelpredict-*.dump` de plus de 14 jours (`find -mtime +14`) et les `.partiel` laissés par un échec ; ne touche à aucun autre fichier ; code 1 si le contrôle échoue.
  - `restaurer.sh --essai FICHIER` : base `sahelpredict_restauration` créée, restaurée, comparée à la base en service (nombre de lignes de `comptes`, `publications`, `previsions`, `prix`, `journal_audit`), supprimée ; affiche le tableau et « Restauration d'essai réussie. ». `restaurer.sh --production FICHIER` : demande de taper `RESTAURER`, sauvegarde `avant-restauration`, arrêt de `api` et `web`, `pg_restore --clean --if-exists --single-transaction`, redémarrage, contrôles de santé.
  - **Codes de sortie des tâches planifiées** (aujourd'hui toujours 0) : `taches.envoyer_notifications.main() -> int` renvoie 0 si rien n'a échoué ou si les courriels sont désactivés (état normal tant que `smtp.env` n'existe pas : message « envoi désactivé »), 2 si le garde-fou refuse l'envoi (`refus == "AdresseWebLocale"`), 1 s'il reste au moins un échec dans le passage (`echecs > 0`) ; `taches.purger.main() -> int` renvoie 1 si `comptes_en_erreur > 0`, sinon 0 ; le bilan imprimé est inchangé.
  - `planifie.sh notifications|sauvegarde|purge` : exécute respectivement `exec -T api python -m taches.envoyer_notifications`, `sauvegarder.sh`, `exec -T api python -m taches.purger`, horodate la sortie dans `journaux/<tâche>.log` (2 000 dernières lignes gardées) ; si la commande se termine par un code non nul, ajoute la ligne horodatée « ERREUR (code N) » et se termine avec ce même code.
  - `installer_planification.sh` : remplace ou ajoute le bloc balisé de la décision 7 dans `crontab -l` (lignes hors bloc conservées à l'octet près), les commandes appelant `$RACINE/courante/plateforme/deploiement/planifie.sh` ; `--retirer` supprime le seul bloc.
  - `plateforme/deploiement/README.md` (exploitation) : prérequis et disposition ; déployer ; revenir en arrière ; sauvegarder et restaurer ; activer le SMTP (créer `secrets/smtp.env` en 600 avec les cinq variables, `compose.sh up -d --force-recreate api` et non `restart`, `GET /api/v1/configuration`, `python -m taches.essai_courriel`, contrôle SPF et DKIM dans les en-têtes reçus, retour arrière en renommant le fichier) ; créer un compte (`inviter`, `lien`, `creer` en saisie masquée) ; journaux (`compose.sh logs`, `journaux/`, journaux d'Apache) ; mise à jour mensuelle des données (`/admin/publications`, HDX) ; ce qui reste à faire (ARCOD, copie des sauvegardes hors du serveur, surveillance de disponibilité). Aucune adresse IP ni nom d'utilisateur SSH.

- [ ] **Step 1: Écrire les tests qui échouent** (`test_exploitation.py`, racine et pile de répétition) :
  - `test_sauvegarde_valide` : un `.dump` en 600, lisible par `pg_restore --list`, aucun `.partiel` restant.
  - `test_rotation_14_jours` : fichiers `sahelpredict-*.dump` datés de 15 jours (`touch -d`) supprimés, ceux de 13 jours et un fichier `autre.txt` de 30 jours gardés.
  - `test_restauration_essai` : nombres identiques, base temporaire absente à la fin.
  - `test_planification_idempotente` : `crontab` remplacé par un faux sur le `PATH` (fichier temporaire) contenant deux lignes étrangères ; deux installations : un seul bloc, lignes étrangères identiques, trois entrées aux horaires de la décision 7. Puis `--retirer` : contenu identique à l'initial.
  - `test_planifie_journalise` : `planifie.sh notifications` écrit une ligne horodatée contenant « envoi désactivé », code 0.
  - `test_planifie_signale_les_erreurs` : `compose.sh` remplacé par un faux qui imprime un bilan et se termine par 2 : le journal contient le bilan puis « ERREUR (code 2) », `planifie.sh` se termine par 2 ; même contrôle avec une sauvegarde en échec (code 1).
  - API (`plateforme/api/tests/test_codes_sortie.py`) : `test_codes_sortie_envoi` (0 sans ligne, 0 courriels désactivés, 2 garde-fou, 1 après un échec SMTP simulé) et `test_code_sortie_purge` (1 quand `gestion_comptes.supprimer` lève sur un compte refusé ancien, 0 sinon) ; les tests du lot 3 qui attendaient 0 dans ces cas sont mis à jour.
- [ ] **Step 2:** lancer les tests ; attendu : FAIL.
- [ ] **Step 3: Implémenter** et rédiger les deux README.
- [ ] **Step 4:** tous les tests de `plateforme/deploiement/tests` (lents compris), suite de l'API (dont `test_codes_sortie.py`), Vitest, prototype ; contrôle des tirets ; puis démonter la répétition (`SAHELPREDICT_PROJET=sahelpredict-repetition compose.sh down -v`, suppression de la racine de répétition) et vérifier que la pile de démonstration (`docker compose -f plateforme/docker-compose.yml ps`) n'a pas bougé ; attendu : PASS.
- [ ] **Step 5: Commit** : `git -c user.name="Abdoul Aziz ZOROM" commit -m "Mise en ligne : sauvegardes avec rotation, restauration d'essai, tâches planifiées, documentation d'exploitation"`.

## Partie B : serveur (VPS)

Chaque commande distante : `ssh "$SAHELPREDICT_HOTE" '...'`. Les relevés sont écrits dans `.superpowers/sdd/2026-12-11-plateforme-mise-en-ligne/` (ignoré par Git), jamais dans un fichier suivi.

### Task 8: Reconnaissance du serveur (VPS, lecture seule)

**Files:** relevé `reconnaissance.md` et `etat-avant.tsv` (hors Git).

- [ ] **Step 1: Apache** : `ls /etc/apache2/mods-enabled/` contient `proxy.load`, `proxy_http.load`, `headers.load`, `setenvif.load`, `rewrite.load`, `ssl.load` ; sinon arrêt (on ne peut pas faire `a2enmod`) et demande à A. A. ZOROM. `grep -rn "Referrer-Policy\|X-Frame-Options\|Content-Security-Policy" /etc/apache2/conf-enabled /etc/apache2/apache2.conf` : un `Header set` global sur ces en-têtes est un arrêt (il écraserait ceux de l'application). `ls /etc/apache2/sites-available/ | grep -i sahelpredict` vide. Lire un site existant relayé par `ProxyPass` et un `-le-ssl.conf` pour confirmer la forme attendue. `dpkg -l python3-certbot-apache` installé et au moins un `*-le-ssl.conf` activé (compte certbot existant ; sinon arrêt, la commande autorisée n'a ni `--agree-tos` ni `-m`).
- [ ] **Step 2: État des autres sites** : pour chaque `ServerName` et `ServerAlias` de `/etc/apache2/sites-enabled/*`, depuis la machine de l'équipe, `curl -s -o /dev/null -w '%{http_code}' --max-time 10` en `http://` et `https://` (sans suivre les redirections) ; écrire `etat-avant.tsv` (hôte, code HTTP, code HTTPS).
- [ ] **Step 3: Docker et réseau** : `docker compose version` ; `docker ps -a`, `docker volume ls`, `docker network ls` : aucun nom commençant par `sahelpredict` ; sous-réseaux : `docker network inspect $(docker network ls -q) --format '{{.Name}} {{range .IPAM.Config}}{{.Subnet}} {{end}}'` et `ip -4 route` ; `cat /etc/docker/daemon.json` s'il est lisible (`default-address-pools`) ; choisir `SAHELPREDICT_RESEAU` (décision 3) et l'écrire dans le relevé.
- [ ] **Step 4: Port et ressources** : `ss -ltn '( sport = :8730 )'` sans ligne d'écoute (sinon choisir 8731, 8732... et le reporter partout : site Apache compris) ; `df -h /home /var/lib/docker` (au moins 8 Gio libres) ; `free -m` ; `date +%Z` et `timedatectl show -p Timezone` (fuseau des heures de la décision 7) ; `crontab -l` (relevé intégral) ; `python3 --version` ; `test -r /var/log/apache2/error.log` (lecture des journaux possible ou non) ; `getent hosts sahelpredict.golden-technologies.com` et `dig +short` depuis la machine de l'équipe : l'adresse du serveur.
- [ ] **Step 5: Bilan** : tous les points conformes, ou arrêt avec la liste des écarts. Retour arrière : aucun (rien n'a été modifié).

### Task 9: Préparation de la racine et des secrets (VPS)

- [ ] **Step 1: Contrôles** : `ssh ... 'test ! -e /home/<utilisateur>/sahelpredict'` (sinon arrêt : examiner avant toute écriture).
- [ ] **Step 2:** `plateforme/deploiement/preparer_racine.sh --hote "$SAHELPREDICT_HOTE"` ; écrire dans `sahelpredict.env` du serveur `SAHELPREDICT_RESEAU` et, si besoin, `SAHELPREDICT_PORT` (relevés de la tâche 8).
- [ ] **Step 3: Vérification** : `stat -c '%a %n'` : `700` pour `secrets` et `sauvegardes`, `600` pour `base.env` ; `wc -c secrets/base.env` non nul ; `grep -c '^SAHELPREDICT_RESEAU=.\+' sahelpredict.env` vaut 1 ; aucun secret affiché.
- [ ] **Step 4: Retour arrière** : `rm -rf /home/<utilisateur>/sahelpredict` (rien d'autre n'a été touché).

### Task 10: Premier déploiement, données et premier administrateur (VPS)

- [ ] **Step 1: Contrôles** : relevé de la tâche 8 toujours valable (`ss -ltn` sur le port, aucun nom `sahelpredict*`, disque) ; noter `docker ps --format '{{.Names}} {{.Status}}'` des autres conteneurs (relevé avant).
- [ ] **Step 2:** `plateforme/deploiement/deployer.sh --a-blanc` puis `plateforme/deploiement/deployer.sh` (hors des heures de forte activité des autres services ; la construction est séquentielle). L'étape 7 (`taches.initialiser`, avant le démarrage d'api et web) fait le premier chargement : migrations, 40 marchés et prix de `data/processed`, archives de `reports/previsions_prospectives`, publication calculée avec les modèles de `modeles/` ; sa sortie annonce les nombres de marchés, de prix et d'archives.
- [ ] **Step 3: Vérification** : `compose.sh ps` : quatre services, api et web `healthy` ; `compose.sh exec -T api alembic current` contient `0007_consentement_notifications (head)` (ou une tête plus récente de la version déployée) ; `compose.sh exec -T db psql -U sahelpredict -d sahelpredict -c "select count(*) from marches"` → 40, publications visibles au moins une ; HDX joignable depuis l'API (`compose.sh exec -T api python -c` avec `urllib.request.urlopen` en `HEAD` de l'adresse des prix du PAM, code 200) sans préparer de publication ; `curl -s http://127.0.0.1:<port>/api/v1/configuration` : `demande_acces_ouverte` et `courriels_actifs` faux ; les autres conteneurs ont le même état qu'au relevé ; `docker stats --no-stream` des conteneurs du projet sous leurs limites.
- [ ] **Step 4: Premier administrateur** : `ssh -t "$SAHELPREDICT_HOTE" '/home/<utilisateur>/sahelpredict/courante/plateforme/deploiement/compose.sh exec api python -m taches.comptes creer COURRIEL_ADMIN --nom "..." --organisation "SahelPredict" --fonction "Chef de projet" --admin'` (courriel et nom donnés par A. A. ZOROM à l'exécution ; mot de passe saisi deux fois en saisie masquée, jamais en argument) ; vérifier `taches.comptes lister` : un administrateur actif.
- [ ] **Step 5: Retour arrière** : `compose.sh down` (sans `-v`) puis, pour tout effacer, `docker volume rm sahelpredict_pgdata sahelpredict_travail` et `docker image rm` des images `sahelpredict-*` ; rien d'extérieur au projet.

### Task 11: Planification, sauvegarde et restauration testée (VPS)

- [ ] **Step 1: Contrôles** : `crontab -l` identique au relevé de la tâche 8 ; pile du projet saine.
- [ ] **Step 2:** `installer_planification.sh` (sur le serveur, depuis `courante/plateforme/deploiement`) ; `crontab -l` : relevé initial inchangé hors du bloc, bloc de trois lignes.
- [ ] **Step 3:** `planifie.sh sauvegarde` puis `restaurer.sh --essai sauvegardes/<fichier>` : « Restauration d'essai réussie. » et nombres identiques ; `planifie.sh notifications` : « envoi désactivé » ; `planifie.sh purge` : bilan imprimé, code 0.
- [ ] **Step 4: Vérification le lendemain** (consignée) : une sauvegarde de 02:30 présente et `journaux/notifications.log` avec une ligne par heure.
- [ ] **Step 5: Retour arrière** : `installer_planification.sh --retirer` ; vérifier `crontab -l` égal au relevé.

### Task 12: Mise en ligne publique : site Apache et certificat (VPS, accord explicite requis)

- [ ] **Step 1: Accord** : A. A. ZOROM confirme explicitement juste avant.
- [ ] **Step 2: Contrôles** : refaire l'état des autres sites (tâche 8, étape 2) : identique à `etat-avant.tsv` (sinon arrêt : l'écart ne vient pas de nous, à signaler) ; `curl -s http://127.0.0.1:<port>/api/v1/sante` sur le serveur : `ok` ; le port du site Apache égale `SAHELPREDICT_PORT`.
- [ ] **Step 3: Installation** : `scp plateforme/deploiement/sahelpredict.golden-technologies.com.conf "$SAHELPREDICT_HOTE":/home/<utilisateur>/sahelpredict/deploiement/` ; puis, dans cet ordre, chacune par `ssh ... 'sudo -n ...'` : `install` (commande exacte des contraintes), `a2ensite sahelpredict.golden-technologies.com`, `apache2ctl configtest` (« Syntax OK » attendu ; sinon retour arrière immédiat, avant tout `graceful`), `apache2ctl graceful`.
- [ ] **Step 4: HTTP** : `curl -sI http://sahelpredict.golden-technologies.com/connexion` → 200 servi par l'application ; état des autres sites identique.
- [ ] **Step 5: Certificat** : `ssh -t ... 'sudo -n /usr/bin/certbot --apache --non-interactive --redirect -d sahelpredict.golden-technologies.com'` ; puis `sudo -n /usr/sbin/apache2ctl configtest` ; `cat` des deux fichiers du site dans `sites-available` : le `-le-ssl.conf` contient `ProxyPass`, `SetEnvIf`, `SetEnvIfExpr`, `CustomLog ... env=!nolog` et `RequestHeader` ; le fichier `:80` contient la redirection de certbot.
- [ ] **Step 6: Synchroniser le dépôt** : recopier dans `plateforme/deploiement/sahelpredict.golden-technologies.com.conf` le fichier `:80` modifié par certbot (sinon une future réinstallation par `install` effacerait la redirection) ; contrôle des tirets ; commit `git -c user.name="Abdoul Aziz ZOROM" commit -m "Mise en ligne : site Apache synchronisé avec la redirection de certbot"`.
- [ ] **Step 7: Retour arrière (sans mot de passe)** : remplacer `/home/<utilisateur>/sahelpredict/deploiement/sahelpredict.golden-technologies.com.conf` par une seule ligne de commentaire datée, puis `install`, `configtest`, `graceful` (commandes autorisées) ; si certbot a créé le `-le-ssl.conf`, `compose.sh stop caddy` (l'hôte répond 503, les autres sites ne changent pas) et demander à A. A. ZOROM `a2dissite sahelpredict.golden-technologies.com-le-ssl` (mot de passe requis).

### Task 13: Vérification après mise en ligne et journal de bord (VPS)

**Files:**
- Modify: `plateforme/deploiement/README.md` (résultats datés), `docs/journal_de_bord.md`

- [ ] **Step 1: HTTPS** : `curl -sI http://...` → 301 vers `https://` ; `curl -sI https://.../connexion` → 200 avec `Strict-Transport-Security: max-age=31536000`, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy` ; `/reinitialiser?jeton=x` garde `no-referrer` ; `openssl s_client -servername ... -connect ...:443 </dev/null | openssl x509 -noout -subject -issuer -dates -ext subjectAltName` : nom présent, plus de 60 jours restants ; `https://.../api/v1/sante` → `ok`.
- [ ] **Step 2: Accès et cookies** : `/demande-acces` affiche le message de fermeture ; `POST .../auth/demande-acces` → 403 ; connexion de l'administrateur dans un navigateur : cookie `sp_session` `Secure`, `HttpOnly`, `SameSite=Lax` (outils du navigateur).
- [ ] **Step 3: Adresse du client** : un `POST .../auth/connexion` avec le courriel `verification-ip@exemple.invalid` (échec attendu, 401) ; sur le serveur, `select ip from tentatives where courriel = 'verification-ip@exemple.invalid'` égale la première valeur de `$SSH_CLIENT` d'une session SSH ouverte depuis la même machine ; puis supprimer ces lignes de `tentatives`.
- [ ] **Step 4: Journaux et exposition** : `GET https://.../desabonnement?jeton=VERIF-<aléa>` ; si `/var/log/apache2/sahelpredict_access.log` est lisible, `grep -c VERIF-` vaut 0, sinon noter « vérifié en répétition (tâche 6) » ; `docker ps --filter label=com.docker.compose.project=sahelpredict --format '{{.Names}} {{.Ports}}'` : seul Caddy, `127.0.0.1:<port>->3000/tcp` ; `ss -ltn` : le port sur 127.0.0.1 seulement ; de l'extérieur, seuls 80 et 443 sont sollicités : `https://.../api/v1/messages` (chemin de Mailpit) → 404 de l'application.
- [ ] **Step 5: Qualité** : Lighthouse mobile sur `https://.../connexion` et sur l'accueil avec la session de l'administrateur (en-tête de cookie dans un fichier hors du dépôt, supprimé ensuite, puis « Se déconnecter partout ») : performance au moins 90, accessibilité au moins 95 ; consigner les valeurs dans le README du déploiement.
- [ ] **Step 6: Autres services** : état des autres sites identique à `etat-avant.tsv` ; état des autres conteneurs identique au relevé de la tâche 10 ; `df -h` noté.
- [ ] **Step 7: Comptes de l'équipe et de l'enseignant** : `taches.comptes inviter` pour chacun (adresses données par A. A. ZOROM ; liens transmis par lui, par ses propres moyens).
- [ ] **Step 8: Journal et commit** : `docs/journal_de_bord.md`, ligne datée du jour de l'exécution : « Plateforme web : mise en ligne restreinte (équipe et enseignant) sur https://sahelpredict.golden-technologies.com, demande d'accès publique fermée jusqu'à la formalité ARCOD, courriels désactivés jusqu'à la configuration du serveur d'envoi ; code et procédures produits avec l'assistance d'une IA (Claude), relus et vérifiés tâche par tâche » | `plateforme/deploiement/README.md` ; contrôle des tirets ; commit `git -c user.name="Abdoul Aziz ZOROM" commit -m "Mise en ligne : vérifications après déploiement, journal de bord"`. Ne pas pousser.

### Task 14: Activation de l'envoi de courriels (VPS, différée : quand `secrets/smtp.env` existe)

- [ ] **Step 1: Contrôles** : `stat -c '%a'` du fichier → 600 ; `grep -c` des cinq noms de variables (`SAHELPREDICT_SMTP_HOTE`, `SAHELPREDICT_SMTP_PORT`, `SAHELPREDICT_SMTP_UTILISATEUR`, `SAHELPREDICT_SMTP_MOT_DE_PASSE`, `SAHELPREDICT_COURRIEL_EXPEDITEUR`) → 5, sans afficher les valeurs ; sauvegarde par `sauvegarder.sh --etiquette avant-smtp`.
- [ ] **Step 2:** `compose.sh up -d --force-recreate api` ; attendre `healthy` (un échec de validation nomme la variable dans `compose.sh logs api`).
- [ ] **Step 3: Vérification** : `/api/v1/configuration` → `courriels_actifs` vrai ; `compose.sh exec -T api python -m taches.essai_courriel ADRESSE_EQUIPE` → code 0 ; courriel reçu, en-têtes `Date`, `Message-ID` et `Authentication-Results` avec SPF et DKIM `pass` (sinon signaler à A. A. ZOROM : réglage DNS du fournisseur) ; « Mot de passe oublié » reçu pour le compte de l'administrateur ; vue d'ensemble de l'administration sans message « Courriels désactivés ».
- [ ] **Step 4: Retour arrière** : renommer `smtp.env` en `smtp.env.desactive`, `compose.sh up -d --force-recreate api`, `courriels_actifs` faux.

## Hors plan

- Formalité auprès de l'ARCOD et vérification des conditions d'un hébergement hors du Burkina (spec, section 9) : préalables à toute ouverture au-delà de l'équipe et de l'enseignant.
- Surveillance de disponibilité externe (spec, section 9) : à choisir avec l'outillage déjà présent sur le serveur, plus tard.
- Copie des sauvegardes hors du serveur, chiffrée (voir la question ouverte).
- Application mobile (projet 3).

## Question ouverte

1. Copie des sauvegardes hors du serveur (la spec demande des sauvegardes chiffrées) : où la conserver (machine de l'équipe, autre stockage) et qui garde la phrase de chiffrement ? D'ici là, les sauvegardes restent sur le VPS, en 600 dans un dossier 700, 14 jours.
