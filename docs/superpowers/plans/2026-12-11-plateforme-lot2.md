# Plateforme SahelPredict, lot 2 : administration et suivi de la fiabilité. Plan d'implémentation

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Construire le lot 2 de la plateforme : publication mensuelle en étapes contrôlées (téléchargement, nettoyage, contrôles de qualité, calcul, relecture, publication), statut des publications (brouillon, publiée, abandonnée), suivi de la fiabilité pour tous les utilisateurs, tableau de surveillance, journal d'audit et administration des comptes, avec l'espace d'administration web correspondant, en démonstration locale.

**Architecture:** L'API FastAPI (`plateforme/api`, paquet `sahelapi`) gagne un statut de publication, une table `travaux` (suivi d'une préparation), une table `journal_audit` et des routes `/admin/*` réservées aux administrateurs ; tous les lecteurs analystes ne voient que les publications `publiee`. La préparation tourne dans un **sous-processus** (`python -m taches.preparer_publication`) lancé par l'API, dans son propre dossier `plateforme/donnees/travail/<id>/`, avec `SAHELPREDICT_PREPARE` pointant `src/variables.py` (seule modification additive de `src/`) vers le CSV préparé de ce dossier ; elle produit un brouillon. Le clic « Publier » charge alors les prix nouveaux et révisés dans `prix` et rend la publication immuable. Le suivi (`/suivi`) et la surveillance réutilisent la logique d'arrivée des prix de `confiance.py`. L'interface Next.js ajoute `/suivi` et l'espace `/admin`, avec le client typé régénéré depuis OpenAPI.

**Tech Stack:** inchangée depuis le lot 1 (Python 3.12, FastAPI, SQLAlchemy 2, Alembic, psycopg 3, pandas, pytest ; PostgreSQL 17 ; Mailpit ; Caddy ; Next.js 16 App Router, TypeScript, Tailwind 4, shadcn/ui, openapi-typescript + openapi-fetch, Vitest + Testing Library, Playwright + @axe-core/playwright). Aucune dépendance nouvelle (`python-multipart` est déjà dans `plateforme/api/requirements.txt`).

**Spec:** docs/superpowers/specs/2026-12-10-plateforme-web-design.md

## Global Constraints

- Ne pas modifier la logique de `src/` ni `modeles/`. **Seule exception** (spec, section 12, décision 3) : `src/variables.py` lit la variable d'environnement facultative `SAHELPREDICT_PREPARE` pour le chemin du CSV préparé, valeur par défaut inchangée (`data/processed/prix_cereales_mensuels.csv`). Rien d'autre ne change dans `src/`.
- Ne jamais lancer `src/evaluation.py`, `src/evaluation_j6.py`, `entrainement.main()` ni `src/bilan_final.py` ; importer une fonction pure d'un module de `src/` est permis si son `main` est protégé par `if __name__ == "__main__"`.
- Ne jamais modifier `data/raw/`, `data/processed/`, `modeles/`, `tests/` (prototype) ; la tâche mensuelle n'écrit que dans `plateforme/donnees/travail/` (ignoré par Git).
- Le prototype J7 reste intact : à la racine, `/home/abdazz/.venvs/sahelpredict/bin/python -m pytest tests` passe (13 tests) à la fin de chaque tâche qui touche `src/` ou des fichiers communs.
- Français partout (interface, messages d'erreur, documentation) ; noms de modèles en anglais (Gradient Boosting, Random Forest, Ridge) ; **aucun tiret cadratin (U+2014) ni demi-cadratin (U+2013)** dans les textes, le code et la documentation : contrôle `grep -rlP "\x{2013}|\x{2014}" plateforme docs README.md --exclude-dir=node_modules --exclude-dir=.next` vide avant chaque commit.
- Typographie française : espace insécable U+00A0 avant « : ; ! ? % », avant « FCFA » et à l'intérieur des guillemets « » ; espace fine insécable U+202F comme séparateur des milliers. Dans ce plan, les messages sont écrits avec une espace ordinaire pour la lisibilité ; dans le code, l'espace concernée est U+00A0 (constante `NBSP` de `sahelapi/confiance.py`) et les tests comparent avec cette constante.
- Couleurs (source : `docs/identite/README.md`) : marque indigo `#2E3A87` (sombre `#9AA6FF`) ; ocre `#D08A1E` (sombre `#F0B04A`), jamais en texte sur fond clair ; texte `#1B1F33` (sombre `#E7E9F3`) ; fond `#FFFFFF` (sombre `#12141D`). Échelle des données : baisse `#8A949B` ; stable `#C9CED2` (sombre `#4A5160`) ; hausse sans alerte `#EBCB8B` (sombre `#C9A766`) ; alerte `#A63A1E` (sombre `#E0745A`). Les couleurs de marque ne portent jamais une donnée ; les niveaux de contrôle (ok, attention, bloquant) et les statuts d'indicateur utilisent l'échelle des données (stable, hausse, alerte), toujours doublée d'une icône et d'un texte, avec un contour quand la couleur est sous 3:1.
- L'alerte s'affiche « risque de hausse », jamais « hausse ». Toute prévision affichée l'est avec son intervalle à 80 % et la valeur de l'autre méthode (y compris dans l'aperçu d'un brouillon).
- Libellés (céréales, régions, statuts, actions du journal, niveaux de contrôle, étapes) fournis par l'API ; le web n'en code aucun.
- Accessibilité WCAG 2.2 AA : chaque nouvelle page passe `AxeBuilder` (WCAG 2.2 A et AA) sans violation en clair et en sombre ; à 360 px, `document.documentElement.scrollWidth <= 360` ; Lighthouse mobile inchangé (performance ≥ 90, accessibilité ≥ 95) sur l'accueil et `/suivi`.
- Client d'API typé régénéré après chaque changement d'API : `cd plateforme/api && ~/.venvs/sahelpredict-plateforme/bin/python -m sahelapi.openapi` (le test `test_contrat_a_jour` l'exige), puis `cd plateforme/web && npm run api:types` dans la première tâche web qui consomme les nouvelles routes.
- Environnement : API `~/.venvs/sahelpredict-plateforme` (Python 3.12) ; tests de l'API depuis `plateforme/api` ; base de test `postgresql+psycopg://sahelpredict:sahelpredict@localhost:5434/sahelpredict_test` ; pile Docker par `docker compose -f plateforme/docker-compose.yml` (point d'entrée Caddy `http://localhost:3000`, Mailpit `http://localhost:8025`). Ne pas arrêter, reconstruire ni migrer la pile de démonstration avant la tâche 15.
- Vérifications visuelles des tâches 10 à 14 : base séparée `sahelpredict_lot2` (`docker compose -f plateforme/docker-compose.yml exec db createdb -U sahelpredict sahelpredict_lot2`), initialisée depuis le venv (`SAHELPREDICT_DATABASE_URL=postgresql+psycopg://sahelpredict:sahelpredict@localhost:5434/sahelpredict_lot2 python -m taches.initialiser`, depuis `plateforme/`) ; API lancée depuis le venv par `uvicorn sahelapi.app:app --port 8001` avec cette base, `SAHELPREDICT_COOKIE_SECURISE=false` et `SAHELPREDICT_ORIGINE_WEB=http://localhost:3001` ; interface par `SAHELPREDICT_API_INTERNE=http://localhost:8001 npm run dev -- --port 3001` (le port 3000 appartient à Caddy).
- Démonstration locale seulement ; aucun hébergement, aucun envoi de courriel réel (Mailpit).
- Commits sur la branche `zorom/plateforme-lot-2` (créée depuis `zorom/plateforme-lot-1`), par `git -c user.name="Abdoul Aziz ZOROM" commit ...` ; jamais au nom de S. KINDO ou H. MAHAMAT ; jamais de push, de pull request ni de fusion sans accord explicite de A. A. ZOROM.

## Review Focus

1. **Deux administrateurs publient le même brouillon en même temps** (ou publient deux brouillons de la même origine) : une seule publication réussit, les prix sont chargés une seule fois, une seule entrée `publication_publiee` au journal ; l'autre reçoit 409. Test `test_publications_concurrentes` (deux fils d'exécution, `threading.Barrier`) dans la tâche 7.
2. **HDX injoignable ou format du fichier du PAM changé** : l'étape 1 passe en `echec` avec un message français qui propose de déposer le fichier à la main ; aucun brouillon, aucune écriture hors du dossier de travail, le travail suivant peut démarrer. Tests `test_hdx_injoignable`, `test_schema_inattendu` et `test_preparation_echoue_proprement` dans la tâche 6.
3. **Un brouillon visible des analystes** (réunion, liste, fiche, prévisions passées, exports, synthèse, suivi, bandeau) : aucun lecteur analyste ne voit une publication autre que `publiee`. Test `test_lecteurs_ignorent_les_brouillons` (tâche 1) et `test_brouillon_jamais_visible_des_analystes` (tâche 7, brouillon réel à valeurs repères 9999).
4. **Un prix déjà publié est révisé par le PAM** : la révision ne change ni la date d'arrivée de son mois ni le bandeau des réunions déjà publiées (gel ligne à ligne par `charge_le`), mais le suivi affiche la valeur révisée et compte les prix révisés. Tests `test_revision_apres_publication_ne_change_pas_le_bandeau` (tâche 4) et `test_suivi_compte_les_prix_revises` (tâche 8).
5. **Le dernier administrateur se verrouille dehors** (rôle retiré, désactivation, suppression, y compris deux administrateurs qui se rétrogradent l'un l'autre au même instant) : il reste toujours au moins un administrateur actif. Tests `test_dernier_administrateur_protege` et `test_retrogradations_croisees_simultanees` dans la tâche 3.

## Décisions

Décisions prises par l'équipe (rulings), à appliquer exactement :

1. **Statut des publications** : `statut` ∈ {`brouillon`, `publiee`, `abandonnee`}, plus `auteur_id` (clé étrangère facultative vers `comptes`), `publiee_par`, `cree_le`, `abandonnee_le`. La migration met les lignes existantes à `publiee`. Tous les lecteurs (réunions, marchés, exports, confiance, sélections, prévisions passées, suivi) ne considèrent que `publiee`. Un test prouve qu'un brouillon n'apparaît jamais aux analystes.
2. **Publication mensuelle** (spec, section 4, étapes 1 à 6) : tâche `python -m taches.preparer_publication [--fichier CHEMIN]`, travaillant dans `plateforme/donnees/travail/<id>/` (ignoré par Git), jamais dans `data/raw` ni `data/processed` : (1) téléchargement des deux CSV de HDX (adresses de `src/telecharger_donnees.py`) ou fichier local, empreintes SHA-256 ; (2) `nettoyage.nettoyer(chemin)`, CSV préparé écrit dans le dossier de travail, **restreint aux 40 marchés retenus** (`data/processed/marches_retenus.csv`) ; un marché qui échouerait aujourd'hui aux critères J1/J2 est signalé par les contrôles, jamais retiré ni ajouté en silence ; (3) contrôles de qualité, résultats conservés ; (4) prévisions h = 3 et h = 4 calculées par `predire` sur les données du dossier de travail et enregistrées comme publication `brouillon` ; (5) relecture dans l'interface ; (6) « Publier » : les prix nouveaux et révisés sont chargés dans `prix` à ce moment (leur `charge_le` est la date d'arrivée du suivi), la publication devient `publiee` (immuable), journalisée. « Abandonner » la passe à `abandonnee`. Une seule préparation à la fois (verrou consultatif) ; refus (bloquant) si les données ne contiennent aucun mois plus récent que le dernier publié.
3. **Modification additive de `src/`** : `src/variables.py` lit `SAHELPREDICT_PREPARE` (défaut inchangé) ; rien d'autre ; les 13 tests du prototype restent verts ; un test de `plateforme/api` prouve la substitution. La préparation tourne dans un **sous-processus** lancé par l'API (caches `lru_cache` de `predire` neufs), avec sa progression dans `travaux` (id, type, statut `en_cours`/`termine`/`echec`, `etapes` JSON avec statut et message par étape, `cree_par`, `debut`, `fin`, `publication_id`). `empreinte_donnees` = SHA-256 du CSV préparé du dossier de travail.
4. **Contrôles de qualité** (`docs/surveillance.md`) : nouvelles suites figées de 4 mois ou plus ; marchés sans prix depuis 2 mois ou plus ; retard de publication (horizon de la réunion du mois en cours ≥ 5) ; dérive des entrées (part des lignes de la nouvelle origine dont une variable sort de l'intervalle [1 % ; 99 %] des origines d'apprentissage, calculée en lecture seule depuis `predire.table_variables`), plus de 10 % → attention ; révisions de prix déjà chargés (nombre et liste) ; marchés qui échoueraient aujourd'hui aux critères de sélection. Niveaux `ok`, `attention`, `bloquant` ; « attention » exige une case de prise de connaissance cochée avant de publier ; « bloquant » interdit de publier.
5. **Page de suivi** `/suivi` (tous les utilisateurs) et `GET /suivi?horizon=3|4` : par mois cible depuis `DEBUT_SUIVI` (2026-11) : MAE du modèle, MAE de la référence (naïve corrigée), avantage, couverture de l'intervalle à 80 %, alertes (événement = hausse réelle de plus de 20 % par rapport au dernier prix de l'origine) justes, manquées, fausses ; ventilation par région et par céréale ; seules comptent les publications archivées avant l'arrivée des prix (logique de `confiance.py`, réutilisée, jamais dupliquée) ; le lot final est exclu et renvoyé à la page Méthode. État vide aujourd'hui : « Aucun mois de suivi pour l'instant : les prix de novembre 2026 sont attendus entre mi-décembre et fin janvier. » Les tests sèment des mois de suivi.
6. **Tableau de surveillance** `/admin/surveillance` et `GET /admin/surveillance` : les cinq indicateurs de `docs/surveillance.md`, avec seuil et statut (données du suivi et du dernier rapport de qualité), plus l'état courant du bandeau.
7. **Journal d'audit** : table `journal_audit` (id, le, acteur_id facultatif, action, cible, details JSONB sans secret ni mot de passe, ip). Actions : `connexion_reussie`, `connexion_echouee` (courriel normalisé, jamais le mot de passe), `deconnexion_partout`, `demande_acces`, `compte_valide`, `compte_refuse`, `compte_desactive`, `compte_reactive`, `role_change`, `compte_supprime`, `mot_de_passe_reinitialise`, `preparation_lancee`, `publication_publiee`, `publication_abandonnee`. Page `/admin/journal` avec filtres (action, période, acteur) et pagination. Purge après 12 mois dans `taches.purger` ; page de confidentialité mise à jour.
8. **Administration des comptes** `/admin/comptes` et `/admin/comptes...` : liste par statut avec recherche ; valider (lien de 72 h, comme la ligne de commande) ; refuser avec motif (courriel envoyé avec le motif, motif conservé) ; désactiver (ferme toutes les sessions) ; réactiver ; changer de rôle ; un administrateur ne peut ni retirer son propre rôle ni se désactiver ; au moins un administrateur actif doit rester ; demandes de suppression listées, « Supprimer le compte » supprime le compte et ses sélections (l'entrée du journal ne garde aucune donnée personnelle sauf l'identifiant du compte). `taches.comptes` continue de fonctionner et partage les mêmes fonctions de service.
9. **Espace d'administration web** : entrée « Administration » visible des seuls administrateurs ; pages `/admin` (vue d'ensemble : demandes en attente, dernière publication, travail en cours, état du bandeau), `/admin/comptes`, `/admin/publications` (liste et « Préparer une publication »), `/admin/publications/[id]` (étapes, rapport de qualité, aperçu des prévisions avec les composants des pages analystes, Publier / Abandonner), `/admin/surveillance`, `/admin/journal`. Garde côté serveur : un non-administrateur reçoit 404 (pas 403) sur les pages `/admin` ; les routes d'API d'administration exigent la dépendance `administrateur` et le contrôle d'origine.
10. **Pas d'authentification par jeton pour le mobile** dans le lot 2 (projet 3).
11. **Règles du lot 1** : tests d'abord, client OpenAPI régénéré, interface française avec typographie française, aucun U+2013/U+2014, noms de modèles en anglais, libellés de l'API, couleurs de l'échelle des données, WCAG 2.2 AA (axe en clair et en sombre sur chaque nouvelle page), 360 px sans défilement horizontal, cibles Lighthouse inchangées, commits par `git -c user.name="Abdoul Aziz ZOROM"`, jamais de push, `src/` intouché hors décision 3, jamais d'exécution des scripts d'évaluation.

Compléments du coordinateur (11/12/2026), intégrés aux tâches indiquées :

- (a) Le MAE du bandeau (`confiance.avantages_mensuels`) ne compte que les prix dont `Prix.charge_le` précède strictement le `publiee_le` de la publication de la réunion (gel ligne à ligne) ; test d'un prix révisé après la publication qui laisse inchangé le bandeau d'une ancienne réunion : tâche 4.
- (b) Réseau `relais` de la composition : `ip_range` qui empêche une adresse dynamique de prendre l'adresse fixe de Caddy (172.30.41.10) : tâche 15.
- (c) Espaces ordinaires avant « : » dans les messages de `routes/selections.py` (vers la ligne 94) et de `taches/publier.py` remplacées par U+00A0 : tâche 1.
- (d) Accueil en état « données trop anciennes » : remplacer « horizon de N mois » par une formulation sans horizon (« Derniers prix publiés : {mois} ») : tâche 14.

Précisions apportées par ce plan (là où les décisions laissent un choix ; à confirmer à la revue) :

- P1. Origines d'apprentissage pour la dérive : origines `o` dont la cible `o + h` est au plus `fin_apprentissage` lue dans le modèle chargé (`predire.modele(h)["fin_apprentissage"]`, égale à `FIN_APPRENTISSAGE = "2026-09"` de `src/entrainer.py`, vérifié par un test) ; on évite d'importer `entrainer.py`, qui importe les modules d'évaluation.
- P2. Retard de publication : niveau `attention` (et non `bloquant`) avec la mention « affichage bloqué : données trop anciennes » ; l'affichage est déjà bloqué automatiquement (h ≥ 5), et interdire la publication empêcherait de charger des prix tardifs utiles au suivi.
- P3. Un seul brouillon à la fois (index unique partiel) : une préparation est refusée tant qu'un brouillon attend sa relecture.
- P4. À la publication, `publiee_le` = instant de chargement des prix + 1 milliseconde : les prix chargés précèdent toujours la publication qui les charge, donc le bandeau de cette publication compte le mois qui vient d'arriver (gel strict du complément a).
- P5. `journal_audit.acteur_id` est un entier **sans clé étrangère** : l'identifiant survit à la suppression du compte (décision 8), et l'identifiant seul ne désigne plus personne.
- P6. En plus de HDX, l'administrateur peut déposer le fichier du PAM depuis l'interface (50 Mo au plus) : c'est le recours quand HDX est injoignable, et le moyen utilisé par le test de bout en bout.
- P7. Le suivi utilise la valeur courante (éventuellement révisée) des prix et affiche, par mois, le nombre de prix révisés depuis leur première arrivée ; le bandeau, lui, reste gelé (complément a).
- P8. Suppression d'un compte possible seulement s'il est refusé, désactivé, ou si sa suppression a été demandée ; elle supprime aussi ses tentatives (courriel saisi) et retire son courriel des détails du journal.
- P9. Immuabilité garantie par le code : les seules transitions sont `brouillon → publiee` et `brouillon → abandonnee`, dans un seul service ; aucune route ne modifie une publication publiée (un déclencheur SQL casserait les jeux d'essai du lot 1 qui modifient des prévisions archivées).
- P10. Le test de bout en bout qui publie sauvegarde la base de démonstration (`pg_dump`) avant et la restaure après, pour que des prix synthétiques n'y restent jamais.

## Reliquats du lot 1 repris

| Reliquat (registre du lot 1) | Tâche |
|---|---|
| `desactiver` de la ligne de commande accepté sur tout statut ; `IntegrityError` non captée dans `creer` ; validation minimale du courriel | 3 |
| Tentatives sans index | 1 |
| Publier deux fois la même origine crée deux publications | 6 (brouillon unique, origine strictement plus récente) |
| « 3 mois consécutifs » = 3 mois évalués (mois sans publication sautés) à documenter ; l'erreur affichée est à 3 mois | 14 (texte de `/suivi`), 15 (README) |
| « Les prix du mois n'ont pas encore été publiés » affiché pour l'état « données trop anciennes » | 14 |
| Parcours e2e qui échouera en février 2027 (mois par défaut en « données trop anciennes ») | 15 |

---

## Structure des fichiers

```
src/variables.py                       (modifié, additif) PREPARE lu dans SAHELPREDICT_PREPARE
.gitignore                             (modifié) plateforme/donnees/travail/
plateforme/
  docker-compose.yml                   (modifié) volume du dossier de travail, ip_range du réseau relais
  donnees/travail/<id>/                dossier de travail d'une préparation (ignoré par Git)
  api/
    Dockerfile, Dockerfile.dockerignore (modifiés) dossier de travail créé, jamais copié
    migrations/versions/0003_administration.py
    sahelapi/
      modeles.py                       (modifié) Publication (statut...), Travail, EntreeJournal, Compte.motif_refus
      audit.py                         journaliser(), libellés des actions
      gestion_comptes.py               service partagé API et ligne de commande
      suivi.py                         suivi des prévisions (réutilise confiance)
      surveillance.py                  cinq indicateurs, seuils
      publications.py                  publier / abandonner un brouillon, aperçu
      confiance.py, affichage.py       (modifiés) filtre « publiee », gel par ligne, fonctions partagées
      libelles.py, schemas.py, app.py  (modifiés)
      routes/admin_comptes.py, admin_publications.py, admin_journal.py, admin_surveillance.py, suivi.py
      routes/auth.py, selections.py, marches.py, reunions.py (modifiés)
    tests/
      fabrique_pam.py                  fichier synthétique au format du PAM (tests et e2e)
      test_socle_lot2.py, test_audit.py, test_admin_comptes.py, test_donnees_travail.py,
      test_controles_qualite.py, test_preparation.py, test_admin_publications.py, test_suivi.py,
      test_surveillance.py
  taches/
    charger_donnees.py                 (modifié) fusionner_prix() partagé
    publier.py                         (modifié) creer_publication() partagé
    comptes.py                         (modifié) enveloppe de gestion_comptes
    purger.py                          (modifié) journal de plus de 12 mois
    source_pam.py                      téléchargement, dépôt, contrôle du format
    controles_qualite.py               contrôles (fonctions pures)
    preparer_publication.py            orchestration, sous-processus, ligne de commande
  web/src/
    app/(app)/suivi/page.tsx
    app/(app)/admin/{layout,page}.tsx, admin/comptes/page.tsx, admin/publications/page.tsx,
    admin/publications/[id]/page.tsx, admin/surveillance/page.tsx, admin/journal/page.tsx
    components/admin/...               navigation, comptes, publications, surveillance, journal
    components/suivi/...               tableaux du suivi
    lib/admin-serveur.ts, lib/admin/*.ts, lib/suivi.ts
    e2e/administration.spec.ts, e2e/publication.spec.ts, e2e/suivi.spec.ts
```

---

## Partie A : API et tâches

### Task 1: Socle du lot 2 : migration, statut des publications, lecteurs filtrés

**Files:**
- Create: `plateforme/api/migrations/versions/0003_administration.py`, `plateforme/api/tests/test_socle_lot2.py`
- Modify: `plateforme/api/sahelapi/modeles.py`, `affichage.py`, `confiance.py`, `routes/reunions.py`, `routes/marches.py`, `routes/selections.py` (message, complément c), `plateforme/taches/publier.py` (messages, complément c), `plateforme/taches/initialiser.py`, `plateforme/api/tests/conftest.py` (aide `inserer_brouillon`)

**Interfaces:**
- Consumes: modèles et migrations 0001 et 0002 du lot 1.
- Produces:
  - `Publication` : `statut: str` (défaut Python et serveur `"publiee"`, CHECK ∈ {`brouillon`, `publiee`, `abandonnee`}) ; `cree_le: datetime` (non nul, défaut `now()`, rempli par `publiee_le` pour les lignes existantes) ; `publiee_le: datetime | None` (devient nullable, défaut serveur conservé) ; `auteur_id: int | None` et `publiee_par: int | None` (clés étrangères `comptes.id`, `ON DELETE SET NULL`) ; `abandonnee_le: datetime | None`. Contrainte `ck_publications_publiee_datee` : `(statut = 'publiee') = (publiee_le IS NOT NULL)`. Index unique partiel `uq_publications_un_brouillon` sur `statut` où `statut = 'brouillon'`. Méthode de classe `Publication.visible()` → expression `Publication.statut == "publiee"`.
  - `Travail` (`travaux`) : `id`, `type` (CHECK ∈ {`preparation_publication`}), `statut` (CHECK ∈ {`en_cours`, `termine`, `echec`}), `source` (CHECK ∈ {`hdx`, `fichier`}), `etapes` (JSONB, défaut `[]`), `cree_par` (clé étrangère `comptes.id`, `SET NULL`), `debut` (défaut `now()`), `fin` (nullable), `publication_id` (clé étrangère `publications.id`, `SET NULL`), `dossier` (texte, chemin relatif à la racine du dépôt). Index unique partiel `uq_travaux_un_en_cours` sur `type` où `statut = 'en_cours'`.
  - `EntreeJournal` (`journal_audit`) : `id` (BIGINT), `le` (défaut `now()`), `acteur_id: int | None` (**sans** clé étrangère, P5), `action` (CHECK ∈ les 14 actions de la décision 7), `cible: str | None` (≤ 100), `details` (JSONB non nul, défaut `{}`), `ip: str | None` (≤ 45). Index `(le)`, `(action, le)`, `(acteur_id)`.
  - `Compte` : `motif_refus: str | None` (≤ 500), `refuse_le: datetime | None`.
  - Index `ix_tentatives_le` sur `tentatives(le)` (reliquat du lot 1).
  - Lecteurs filtrés par `Publication.visible()` : `affichage.publication_de_reunion`, `routes/reunions.lister_reunions`, `confiance.avantages_mensuels`, `routes/marches.previsions_passees`, `taches/initialiser` (publication calculée existante). Les sélections et exports passent déjà par `publication_de_reunion`.
  - Aide de test `inserer_brouillon(bd, depuis_origine: str, valeur: float, nouvelle_origine: str) -> Publication` : copie les prévisions de la publication `modele` publiée d'origine `depuis_origine` dans un brouillon (`statut="brouillon"`, `publiee_le=None`) dont toutes les prévisions valent `valeur`.

- [ ] **Step 1: Créer la branche** : `git switch -c zorom/plateforme-lot-2 zorom/plateforme-lot-1`.
- [ ] **Step 2: Écrire les tests qui échouent** (`tests/test_socle_lot2.py`)

```python
def test_publications_existantes_publiees(bd, base_archives):
    pubs = bd.query(Publication).all()
    assert pubs and {p.statut for p in pubs} == {"publiee"}
    assert all(p.publiee_le is not None and p.cree_le is not None for p in pubs)

def test_brouillon_sans_date_de_publication(bd):
    bd.add(Publication(statut="brouillon", publiee_le=datetime.now(UTC), source="calcul",
                       methode="modele", mois_origine="2026-11"))
    with pytest.raises(IntegrityError):
        bd.commit()

def test_un_seul_brouillon(bd):
    for _ in range(2):
        bd.add(Publication(statut="brouillon", publiee_le=None, source="calcul", methode="modele",
                           mois_origine="2026-11"))
    with pytest.raises(IntegrityError):
        bd.commit()

def test_tables_du_lot2(bd):
    noms = set(inspect(bd.get_bind()).get_table_names())
    assert {"travaux", "journal_audit"} <= noms
    assert "motif_refus" in {c["name"] for c in inspect(bd.get_bind()).get_columns("comptes")}

def test_lecteurs_ignorent_les_brouillons(client_connecte, base_archives):        # Review Focus n° 3
    avant = client_connecte.get("/api/v1/reunions").json()
    inserer_brouillon(base_archives, depuis_origine="2026-09", valeur=9999.0, nouvelle_origine="2026-09")
    r = client_connecte.get("/api/v1/reunions/2026-11").json()
    assert r["lignes"] and all(l["prevision"] != 9999.0 for l in r["lignes"])
    assert client_connecte.get("/api/v1/reunions").json() == avant
    assert "9999" not in client_connecte.get("/api/v1/marches/129?mois_reunion=2026-11").text
    assert "9999" not in client_connecte.get("/api/v1/regions/synthese?mois_reunion=2026-11").text

def test_messages_d_erreur_typographie():                                       # complément (c)
    ...  # parcourt par ast les fichiers de sahelapi/ et taches/ ; pour chaque appel à HTTPException,
         # EntreeInvalide, ErreurCompte ou ErreurSource (nom de la fonction appelée), rassemble les
         # chaînes (Constant et parties de JoinedStr) et vérifie qu'aucune ne contient U+0020 suivie
         # de « : », « ; », « ! », « ? » ou « % » ; le message d'échec nomme le fichier et la ligne.
```

Le brouillon de `test_lecteurs_ignorent_les_brouillons` vise novembre 2026 à janvier 2027 comme l'archive : sans filtre, `publication_de_reunion` le choisirait (PostgreSQL trie `NULL` en tête en ordre décroissant), d'où la valeur 9999 visible.

- [ ] **Step 3:** `cd plateforme/api && ~/.venvs/sahelpredict-plateforme/bin/python -m pytest tests/test_socle_lot2.py -v` ; attendu : FAIL.
- [ ] **Step 4: Implémenter** : migration `0003` (ajouts et contraintes ci-dessus ; `UPDATE publications SET cree_le = publiee_le` ; descente qui supprime les brouillons et publications abandonnées puis retire colonnes et tables, documentée dans la docstring) ; modèles ; filtres `Publication.visible()` dans les cinq lecteurs ; messages de `routes/selections.py` et `taches/publier.py` avec `NBSP` avant « : ».
- [ ] **Step 5:** `~/.venvs/sahelpredict-plateforme/bin/python -m pytest -q` (toute la suite du lot 1 reste verte) ; `python -m sahelapi.openapi` ; attendu : PASS.
- [ ] **Step 6: Commit** : `git -c user.name="Abdoul Aziz ZOROM" commit -m "Plateforme lot 2 : statut des publications, tables travaux et journal d'audit, lecteurs limités aux publications publiées"` (ajouter les nouveaux fichiers).

### Task 2: Journal d'audit, journalisation des connexions et purge

**Files:**
- Create: `plateforme/api/sahelapi/audit.py`, `plateforme/api/sahelapi/routes/admin_journal.py`, `plateforme/api/tests/test_audit.py`
- Modify: `sahelapi/routes/auth.py`, `sahelapi/libelles.py`, `sahelapi/schemas.py`, `sahelapi/app.py`, `plateforme/taches/purger.py`, `plateforme/api/tests/test_revue_finale.py` (`test_purge_a_douze_mois` : nouvelle clé `journal`)

**Interfaces:**
- Consumes: `EntreeJournal` (tâche 1), `securite.adresse_ip`, `securite.administrateur`.
- Produces:
  - `audit.ACTIONS: tuple[str, ...]` (les 14 actions, dans l'ordre de la décision 7) ; `libelles.ACTIONS_AUDIT: dict[str, str]` : « Connexion réussie », « Connexion échouée », « Déconnexion de tous les appareils », « Demande d'accès », « Compte validé », « Compte refusé », « Compte désactivé », « Compte réactivé », « Rôle modifié », « Compte supprimé », « Mot de passe réinitialisé », « Préparation lancée », « Publication publiée », « Publication abandonnée ».
  - `audit.journaliser(bd: Session, action: str, *, acteur_id: int | None = None, cible: str | None = None, details: dict | None = None, ip: str | None = None) -> None` : ajoute l'entrée **sans valider** la transaction ; `ValueError` si l'action est inconnue ou si `details` contient, à n'importe quelle profondeur, une clé de `audit.CLES_INTERDITES = {"mot_de_passe", "mdp", "hash_mdp", "jeton", "actuel", "nouveau", "password", "token"}`.
  - Cibles : `"compte:{id}"` pour un compte, `"publication:{id}"`, `"travail:{id}"` ; jamais un courriel.
  - Journalisation dans `routes/auth.py` : `connexion_reussie` (acteur = compte, `details={}`) ; `connexion_echouee` pour les réponses 401 et 403 (acteur = compte s'il existe, sinon `None` ; `details={"courriel": <normalisé>, "motif": "identifiants" | "en_attente" | "inactif"}` ; validée avant de lever l'exception ; aucune entrée pour 429, déjà dans `tentatives`) ; `deconnexion_partout` ; `demande_acces` seulement quand un compte est créé (`cible="compte:{id}"`, `details={}`) ; `mot_de_passe_reinitialise` (acteur = compte). L'IP vient de `securite.adresse_ip`.
  - `GET /admin/journal?action=&du=AAAA-MM-JJ&au=AAAA-MM-JJ&acteur=&page=1` → `PageJournal` {`elements`: list[`EntreeJournalSortie` {`id`, `le`, `acteur_id`, `acteur_libelle` (nom et courriel du compte, ou « compte supprimé n° {id} », ou « système » si nul), `action`, `action_libelle`, `cible`, `details`, `ip`}], `total`, `page`, `par_page` = 50, `actions`: list[{`valeur`, `libelle`}]} ; tri `le` décroissant ; `du` et `au` inclus (jour entier, UTC = heure de Ouagadougou) ; `acteur` : recherche sans casse dans le nom ou le courriel des comptes ; 422 si `action` inconnue ou dates mal écrites. Routeur `admin_journal.routeur = APIRouter(prefix="/admin", dependencies=[Depends(administrateur)])`.
  - `purger.purger(bd, maintenant=None) -> dict` renvoie aussi `"journal"` (entrées de plus de 365 jours supprimées).

- [ ] **Step 1: Écrire les tests qui échouent** : `test_connexion_reussie_journalisee` (entrée `connexion_reussie`, `acteur_id` = id du compte, `ip == "10.0.0.1"` avec la fixture `ip_client`) ; `test_journaliser_refuse_une_action_inconnue` ; `test_demande_acces_journalisee_une_fois` (deux demandes du même courriel → une seule entrée) ; `test_deconnexion_partout_et_reinitialisation_journalisees` ; `test_purge_du_journal` (entrées à 366 et 364 jours : seule la première disparaît ; `purger(bd)["journal"] == 1`) ; `test_journal_pagine_et_filtre` (60 entrées semées : page 1 = 50, `total == 60`, page 2 = 10 ; filtre `action=compte_valide` ; filtre `du`/`au` ; filtre `acteur=ana`) ; `test_routes_admin_reservees` (toutes les routes de l'application dont le chemin commence par `/api/v1/admin`, paramètres de chemin remplis par `1`, corps `{}` : 401 sans session, **403** pour un compte `utilisateur` ; ce test couvre automatiquement les routes des tâches suivantes) ; et

```python
def test_connexion_echouee_sans_mot_de_passe(client, bd):
    creer_compte_actif(bd, "ana@ong.org")
    client.post("/api/v1/auth/connexion", json={"courriel": " Ana@ONG.org ", "mot_de_passe": "secret-tres-particulier"})
    e = bd.query(EntreeJournal).filter_by(action="connexion_echouee").one()
    assert e.details == {"courriel": "ana@ong.org", "motif": "identifiants"}
    tout = json.dumps([x.details for x in bd.query(EntreeJournal)]) + str(e.cible)
    assert "secret-tres-particulier" not in tout

def test_journaliser_refuse_les_secrets(bd):
    with pytest.raises(ValueError):
        audit.journaliser(bd, "connexion_echouee", details={"contexte": {"mot_de_passe": "x"}})
```

- [ ] **Step 2:** `pytest tests/test_audit.py -v` ; attendu : FAIL.
- [ ] **Step 3: Implémenter** `audit.py`, les appels dans `routes/auth.py`, `routes/admin_journal.py`, les schémas, l'inclusion dans `app.py`, la purge.
- [ ] **Step 4:** `pytest -q` ; `python -m sahelapi.openapi` ; attendu : PASS.
- [ ] **Step 5: Commit** : `git -c user.name="Abdoul Aziz ZOROM" commit -m "Plateforme lot 2 : journal d'audit (connexions, demandes, réinitialisations), consultation filtrée et purge à 12 mois"`.

### Task 3: Administration des comptes (service partagé, API, ligne de commande)

**Files:**
- Create: `plateforme/api/sahelapi/gestion_comptes.py`, `plateforme/api/sahelapi/routes/admin_comptes.py`, `plateforme/api/tests/test_admin_comptes.py`
- Modify: `plateforme/taches/comptes.py` (enveloppe), `sahelapi/schemas.py` (fonction `courriel_plausible` extraite du validateur de `DemandeAccesEntree`), `sahelapi/app.py`, `sahelapi/libelles.py`

**Interfaces:**
- Consumes: `audit.journaliser`, `securite.fermer_sessions`, `securite.supprimer_jetons_inutilises`, `securite.creer_jeton_reinitialisation`, `courriel.envoyer_sans_erreur`.
- Produces:
  - `gestion_comptes.ErreurCompte(Exception)` (message pour l'opérateur ; `taches.comptes.ErreurCompte` est le même objet) ; `gestion_comptes.ActionInterdite(ErreurCompte)` (garde-fous, traduite en 409 par l'API).
  - Fonctions de service (toutes valident la transaction et journalisent ; `acteur_id=None` pour la ligne de commande, avec `details={"origine": "ligne_de_commande"}`) : `trouver(bd, courriel) -> Compte` ; `lister(bd, statut=None, recherche=None, suppression_demandee=None) -> list[Compte]` ; `valider(bd, compte, acteur_id=None, ip=None) -> Compte` (lien de 72 h, texte du lot 1) ; `refuser(bd, compte, motif: str = "", acteur_id=None, ip=None) -> Compte` (stocke `motif_refus` et `refuse_le` ; le courriel contient « Motif : {motif} » quand il est fourni) ; `desactiver(bd, compte, acteur_id=None, ip=None) -> Compte` (seulement depuis `actif`, ferme sessions et jetons) ; `reactiver(bd, compte, acteur_id=None, ip=None) -> Compte` (seulement depuis `desactive`) ; `changer_role(bd, compte, role, acteur_id=None, ip=None) -> Compte` (`details={"avant": ..., "apres": ...}`) ; `supprimer(bd, compte, acteur_id=None, ip=None) -> int` (P8 ; supprime le compte, donc ses sélections, sessions et jetons par cascade, ses `tentatives` par courriel, retire la clé `courriel` des `details` du journal qui portent ce courriel ; entrée `compte_supprime` avec `cible="compte:{id}"` et `details={}` ; renvoie l'id) ; `creer(...)` (signature du lot 1 ; courriel contrôlé par `schemas.courriel_plausible` ; `IntegrityError` de concurrence traduite en `ErreurCompte`).
  - Garde-fous, sous le verrou de transaction `pg_advisory_xact_lock(hashtext('sahelpredict:administrateurs'))`, après relecture de l'acteur (s'il n'est plus administrateur actif : `ActionInterdite` traduite en 403 « Accès réservé aux administrateurs ») : retrait de son propre rôle → « Vous ne pouvez pas retirer votre propre rôle d'administrateur. » ; se désactiver → « Vous ne pouvez pas désactiver votre propre compte. » ; se supprimer → « Vous ne pouvez pas supprimer votre propre compte depuis l'administration. » ; toute opération qui laisserait zéro administrateur actif → « Au moins un administrateur actif doit rester. » ; statut inadapté → « Le compte {courriel} n'est pas en attente (statut : {statut_libelle}). » (et équivalents « n'est pas actif », « n'est pas désactivé ») ; suppression hors P8 → « Suppression possible seulement pour un compte refusé, désactivé ou dont la suppression a été demandée. ».
  - API (`routes/admin_comptes.py`, routeur avec `Depends(administrateur)`) : `GET /admin/comptes?statut=&recherche=&suppression_demandee=&page=` → `PageComptes` {`elements`: list[`CompteAdmin` {`id`, `courriel`, `nom`, `organisation`, `fonction`, `motif`, `role`, `role_libelle`, `statut`, `statut_libelle`, `cree_le`, `valide_le`, `refuse_le`, `motif_refus`, `suppression_demandee_le`}], `total`, `page`, `par_page` = 25, `compteurs`: {`en_attente`, `actif`, `desactive`, `refuse`, `suppression_demandee`}} ; `POST /admin/comptes/{id}/valider`, `/refuser` (`{"motif": str}` de 1 à 500 caractères, sans caractère de contrôle), `/desactiver`, `/reactiver` → `CompteAdmin` ; `PATCH /admin/comptes/{id}/role` (`{"role": "utilisateur" | "administrateur"}`) → `CompteAdmin` ; `DELETE /admin/comptes/{id}` → 204 ; 404 « Compte inconnu » ; `ActionInterdite` → 409 avec son message.
  - Libellés : statuts « En attente », « Actif », « Refusé », « Désactivé » ; rôles « Utilisateur », « Administrateur ».
  - `taches.comptes` : mêmes commandes qu'au lot 1, plus `refuser COURRIEL [--motif TEXTE]`, `reactiver COURRIEL`, `role COURRIEL utilisateur|administrateur`, `supprimer COURRIEL` ; les fonctions Python du lot 1 (`comptes.valider(bd, courriel)`, `refuser`, `desactiver`, `creer`, `lister`) gardent leur signature et appellent le service.

- [ ] **Step 1: Écrire les tests qui échouent** : `test_lister_par_statut_et_recherche` ; `test_valider_envoie_le_lien_et_journalise` (courriel Mailpit contenant `/reinitialiser?jeton=` ; entrée `compte_valide` avec acteur) ; `test_refuser_avec_motif` (courriel contenant « Motif » et le motif ; `motif_refus` conservé ; 422 sans motif) ; `test_desactiver_ferme_les_sessions_et_reactiver` ; `test_changer_role` ; `test_pas_d_action_sur_soi` (trois messages ci-dessus, 409) ; `test_supprimer_un_compte` (sélections, sessions et tentatives du compte supprimées ; aucune entrée du journal ne contient son courriel ; entrée `compte_supprime` de `details == {}` et `cible == f"compte:{id}"`) ; `test_suppression_refusee_pour_un_compte_actif_sans_demande` (409) ; `test_cli_partage_le_service` (`comptes.main(["refuser", "b@ong.org", "--motif", "Organisation inconnue"])` → statut `refuse`, motif conservé, entrée `compte_refuse` d'acteur nul) ; `test_cli_desactiver_un_compte_en_attente_refuse` (code 1) ; les tests du lot 1 (`test_comptes_cli.py`, `test_demande_acces.py`) restent verts sans modification ; et pour le Review Focus n° 5 :

```python
def test_dernier_administrateur_protege(client, bd):
    seul = creer_compte_actif(bd, "admin@sp.org", role="administrateur")
    autre = creer_compte_actif(bd, "ana@ong.org")
    connecter(client, "admin@sp.org")
    r = client.patch(f"/api/v1/admin/comptes/{seul.id}/role", json={"role": "utilisateur"})
    assert r.status_code == 409
    with pytest.raises(gestion_comptes.ActionInterdite, match="Au moins un administrateur actif"):
        gestion_comptes.desactiver(bd, seul)                     # ligne de commande, acteur nul

def test_retrogradations_croisees_simultanees(bd):
    a = creer_compte_actif(bd, "a@sp.org", role="administrateur")
    b = creer_compte_actif(bd, "b@sp.org", role="administrateur")
    ...  # deux fils, chacun avec sa propre session SQLAlchemy et un threading.Barrier(2) :
         # A rétrograde B pendant que B rétrograde A ; exactement un appel réussit, l'autre lève
         # ActionInterdite (acteur plus administrateur, ou dernier administrateur) ;
         # à la fin, exactement 1 compte administrateur actif.
```

- [ ] **Step 2:** `pytest tests/test_admin_comptes.py -v` ; attendu : FAIL.
- [ ] **Step 3: Implémenter** le service, l'enveloppe de la ligne de commande, les routes et schémas.
- [ ] **Step 4:** `pytest -q` ; `python -m sahelapi.openapi` ; attendu : PASS.
- [ ] **Step 5: Commit** : `git -c user.name="Abdoul Aziz ZOROM" commit -m "Plateforme lot 2 : administration des comptes (service partagé avec la ligne de commande, garde-fous, suppression)"`.

### Task 4: Données de travail : variable `SAHELPREDICT_PREPARE`, fusion des prix, gel du bandeau ligne à ligne

**Files:**
- Modify: `src/variables.py` (une ligne et l'import de `os`), `plateforme/taches/charger_donnees.py`, `plateforme/api/sahelapi/confiance.py`
- Create: `plateforme/api/tests/test_donnees_travail.py`

**Interfaces:**
- Consumes: `confiance.arrivees_des_mois`, `confiance.avantages_mensuels` (lot 1).
- Produces:
  - `src/variables.py` : `PREPARE = Path(os.environ.get("SAHELPREDICT_PREPARE") or RACINE / "data" / "processed" / "prix_cereales_mensuels.csv")`. Rien d'autre ne change.
  - `charger_donnees.fusionner_prix(bd: Session, df: pd.DataFrame, maintenant: datetime) -> Fusion` ; `Fusion` (dataclass) : `nouveaux: int` (lignes absentes ou dont le prix passe de nul à non nul), `revises: list[Revision]`, `inchanges: int` ; `Revision` (dataclass) : `market_id`, `cereale`, `mois`, `ancien: float | None`, `nouveau: float | None`. Règle du lot 1 conservée : `charge_le = maintenant` pour une ligne nouvelle ou dont `prix` change, inchangé sinon ; une révision est un changement d'un prix **non nul** déjà chargé. Ne valide pas la transaction. `_charger_prix` l'appelle (comportement du lot 1 inchangé).
  - `confiance.publication_suivie(bd, mois: str, arrivee: datetime, horizon: int) -> int | None` (dernière publication `modele` **publiée**, à cet horizon, visant `mois`, publiée avant `arrivee`) et `confiance.lignes_suivies(bd, publication_id: int, mois: str, horizon: int, avant: datetime | None = None) -> list[LigneSuivie]` ; `LigneSuivie` (dataclass) : `market_id`, `region`, `cereale`, `prevision`, `naive_corrigee`, `borne_basse`, `borne_haute`, `alerte`, `dernier_prix`, `realise`, `charge_le`. Avec `avant`, seuls les prix de `charge_le < avant` comptent (complément a). `avantages_mensuels` est réécrite sur ces deux fonctions, à résultats identiques hors complément (a).

- [ ] **Step 1: Écrire les tests qui échouent**

```python
def test_variable_prepare(tmp_path):
    court = tmp_path / "prepare.csv"
    df = pd.read_csv(reglages().racine_depot / "data/processed/prix_cereales_mensuels.csv", dtype={"mois": str})
    df[df.mois <= "2026-08"].to_csv(court, index=False)
    code = "import variables, predire; print(variables.PREPARE); print(predire.dernier_mois_publie())"
    sortie = lancer_python(code, env={"SAHELPREDICT_PREPARE": str(court)})   # sous-processus, PYTHONPATH = src
    assert sortie.splitlines() == [str(court), "2026-08"]
    defaut = lancer_python("import variables; print(variables.PREPARE)", env={})
    assert defaut.strip().endswith("data/processed/prix_cereales_mensuels.csv")

def test_fusionner_prix(bd):
    charger_donnees.charger(bd)
    ...  # df = CSV préparé + une ligne 2026-11 nouvelle + un prix 2026-10 non nul modifié (+ 12,0) ;
         # fusion.nouveaux == 1 ; fusion.revises == [Revision(mid, cer, "2026-10", ancien, ancien + 12.0)] ;
         # charge_le == t pour ces deux lignes seulement ; les autres lignes gardent leur charge_le.

def test_revision_apres_publication_ne_change_pas_le_bandeau(client_connecte, base_archives):   # complément (a), RF n° 4
    ...  # comme test_mode_reference_de_bout_en_bout (lot 1) : 3 mois de suivi 2026-11 à 2027-01 chargés avant
         # une publication P d'origine 2027-01 publiée le 10/03/2027 ; état et erreurs du bandeau de la réunion 2027-03
         # relevés ; puis fusionner_prix révise un prix de 2026-12 (+ 50,0) avec maintenant = 20/03/2027 ;
         # la réunion 2027-03 renvoie exactement le même « etat » (erreur_modele_3m comprise) ;
         # etat_reunion(bd, 3) sans « avant » (état d'aujourd'hui) voit, lui, la valeur révisée.
```

`lancer_python` est une aide du test (`subprocess.run([sys.executable, "-c", code], env=os.environ | env | {"PYTHONPATH": src}, check=True)`).

- [ ] **Step 2:** `pytest tests/test_donnees_travail.py -v` ; attendu : FAIL.
- [ ] **Step 3: Implémenter** la ligne de `src/variables.py`, `fusionner_prix`, `publication_suivie`, `lignes_suivies` et la réécriture de `avantages_mensuels`.
- [ ] **Step 4:** `pytest -q` (dont `test_confiance.py` et `test_revue_finale.py` inchangés) ; à la racine, `/home/abdazz/.venvs/sahelpredict/bin/python -m pytest tests` (13 tests) ; attendu : PASS.
- [ ] **Step 5: Commit** : `git -c user.name="Abdoul Aziz ZOROM" commit -m "Plateforme lot 2 : chemin des données préparées substituable (src/variables.py, additif), fusion des prix et bandeau gelé ligne à ligne"`.

### Task 5: Contrôles de qualité (fonctions pures)

**Files:**
- Create: `plateforme/taches/controles_qualite.py`, `plateforme/api/tests/test_controles_qualite.py`
- Modify: `sahelapi/libelles.py` (niveaux et contrôles)

**Interfaces:**
- Consumes: `affichage.horizon`, `affichage.mois_suivant` ; colonnes du CSV préparé (`mois, region, market_id, marche, latitude, longitude, cereale, prix_brut, fige, prix, suspect, interpole, prix_complete`).
- Produces (aucun accès à la base ni à `predire` : les données entrent en paramètres) :
  - `Controle` (dataclass) : `code: str`, `libelle: str`, `niveau: "ok" | "attention" | "bloquant"`, `message: str`, `details: list[dict]` ; `NIVEAUX = ("ok", "attention", "bloquant")`.
  - `nouveau_mois(prepare, dernier_publie: str | None) -> Controle` (code `nouveau_mois`) : `bloquant` si `prepare.mois.max() <= dernier_publie`, message « Aucun mois plus récent que le dernier publié ({mois}) : rien à publier. ».
  - `marches_retenus(presents: set[int], retenus: set[int], noms: dict[int, str]) -> Controle` (code `marches_retenus`) : `bloquant` si un des marchés retenus manque après nettoyage (« {n} marché(s) retenu(s) absent(s) des données nettoyées : {noms}. Examen par l'équipe nécessaire. »).
  - `valeurs_figees(prepare, existants) -> Controle` (code `valeurs_figees`) : `existants` = DataFrame `market_id, cereale, mois, fige` de la base ; `attention` si une ligne `fige` est vraie dans `prepare` et absente ou non figée dans `existants` ; `details` : marché, céréale, mois.
  - `sans_prix(prepare, mois_requis: int = 2) -> Controle` (code `sans_prix`) : `attention` pour chaque série dont `prix` est nul sur les 2 derniers mois des données.
  - `retard(dernier_mois: str, aujourdhui: date) -> Controle` (code `retard`) : h = `affichage.horizon(mois de aujourdhui, dernier_mois)` ; h ≥ 5 → `attention` (P2), message « Retard de publication : horizon de {h} mois pour la réunion de {mois} ; affichage bloqué : données trop anciennes. » ; sinon `ok`, « Horizon de {h} mois pour la réunion de {mois}. ».
  - `derive(table: pd.DataFrame, variables: list[str], origine: str, fin_apprentissage: str, horizon: int) -> Controle` (code `derive`) : `table` indexée par (`mois_origine`, `market_id`, `cereale`) ; lignes d'apprentissage = origines `o` avec `o + horizon <= fin_apprentissage` (P1) ; pour chaque variable numérique de `variables`, bornes = quantiles 0,01 et 0,99 de l'apprentissage ; part = pourcentage des lignes de `origine` dont au moins une variable non nulle sort des bornes (arrondi à 0,1) ; `attention` si part > 10,0 ; `details` : les 10 variables les plus souvent hors bornes avec leur nombre.
  - `revisions(prepare, existants_prix) -> Controle` (code `revisions`) : prix non nul de la base différent du prix préparé (même règle que `fusionner_prix`) ; `attention` si au moins une ; `details` : marché, céréale, mois, ancien, nouveau.
  - `selection_actuelle(retenus: set[int], selection_aujourdhui: set[int], noms: dict[int, str]) -> Controle` (code `selection_actuelle`) : `attention` si un marché retenu échouerait aujourd'hui aux critères J1/J2 ; les marchés qui y satisferaient sans être retenus sont listés dans `details` avec la mention « non ajouté » (niveau inchangé).
  - `rapport(controles: list[Controle]) -> dict` : `{"niveau": <le plus grave>, "controles": [asdict(c) ...]}`, ordre fixe : `nouveau_mois, marches_retenus, valeurs_figees, sans_prix, retard, derive, revisions, selection_actuelle`.
  - Libellés (API) : niveaux « Conforme », « À examiner », « Bloquant » ; contrôles « Nouveau mois de données », « Marchés retenus présents », « Nouvelles valeurs figées », « Marchés sans prix récent », « Retard de publication », « Dérive des entrées », « Prix révisés », « Critères de sélection ».

- [ ] **Step 1: Écrire les tests qui échouent** (petits DataFrames construits dans le test, valeurs exactes) : `test_nouveau_mois` (max 2026-10 et dernier 2026-10 → bloquant ; 2026-11 → ok) ; `test_valeurs_figees_nouvelles_seulement` (une suite déjà figée en base → ok ; une nouvelle ligne figée en 2026-11 → attention, 1 détail) ; `test_sans_prix_deux_mois` ; `test_retard` (`retard("2026-08", date(2026, 12, 11))` → h = 5 → attention ; `retard("2026-10", date(2026, 12, 11))` → h = 3 → ok) ; `test_derive` (100 lignes d'apprentissage `x` = 0 à 99 sur des origines 2018-01 à 2026-06, `horizon=3`, `fin="2026-09"` ; nouvelle origine de 10 lignes dont 2 à `x = 500` → part 20,0, attention ; avec 1 seule → 10,0, ok) ; `test_revisions` ; `test_selection_actuelle` ; `test_rapport_niveau_le_plus_grave`.
- [ ] **Step 2:** `pytest tests/test_controles_qualite.py -v` ; attendu : FAIL.
- [ ] **Step 3: Implémenter.**
- [ ] **Step 4:** `pytest -q` ; attendu : PASS.
- [ ] **Step 5: Commit** : `git -c user.name="Abdoul Aziz ZOROM" commit -m "Plateforme lot 2 : contrôles de qualité de la publication mensuelle (figées, prix manquants, retard, dérive, révisions, sélection)"`.

### Task 6: Préparation d'une publication en sous-processus (étapes 1 à 4)

**Files:**
- Create: `plateforme/taches/source_pam.py`, `plateforme/taches/preparer_publication.py`, `plateforme/api/tests/fabrique_pam.py`, `plateforme/api/tests/test_preparation.py`
- Modify: `plateforme/taches/publier.py` (`creer_publication`), `sahelapi/config.py` (`dossier_travail`), `sahelapi/libelles.py` (étapes), `.gitignore` racine (`plateforme/donnees/travail/`), `plateforme/api/pytest.ini` (marqueur `lent`)

**Interfaces:**
- Consumes: `telecharger_donnees.FICHIERS` (adresses, importées sans exécuter `main`), `nettoyage.nettoyer`, `nettoyage.FIN_SELECTION`, `predire.table_variables`, `predire.modele`, `predire.tableau`, `controles_qualite.*`, tables `Prix` et `Travail` (lecture). La journalisation `preparation_lancee` est faite par la route qui lance (tâche 7), pas ici.
- Produces:
  - `Reglages.dossier_travail: Path` (défaut `racine_depot / "plateforme/donnees/travail"`, variable `SAHELPREDICT_DOSSIER_TRAVAIL`).
  - `source_pam.ErreurSource(Exception)` ; `COLONNES_PAM = ("date", "admin1", "admin2", "market", "market_id", "latitude", "longitude", "category", "commodity", "commodity_id", "unit", "priceflag", "pricetype", "currency", "price", "usdprice")` ; `telecharger(dossier: Path, ouvrir=urllib.request.urlopen, delai: int = 120) -> dict[str, str]` (les deux fichiers du PAM de `FICHIERS`, écrits dans `dossier`, renvoie nom → SHA-256 ; toute `OSError`/`URLError`/HTTP ≠ 200 → `ErreurSource` « Le site HDX ne répond pas ({cause}) : réessayez plus tard ou déposez le fichier du PAM téléchargé à la main. ») ; `copier_fichier(source: Path, dossier: Path) -> dict[str, str]` ; `verifier_schema(chemin: Path) -> None` (en-tête lu seul ; colonnes absentes → `ErreurSource` « Format du fichier du PAM inattendu : colonnes absentes : {liste}. » ; fichier vide ou illisible → « Fichier du PAM illisible. »).
  - `publier.creer_publication(bd, origine: str, *, statut: str, chemin_donnees: Path, auteur_id: int | None = None) -> int` : logique de `publier()` du lot 1 factorisée (contrôles d'origine, commit, empreintes, prévisions h = 3 et h = 4) ; `statut="brouillon"` → `publiee_le=None` et exige `origine > affichage.dernier_mois_publie(bd)` (sinon `EntreeInvalide` « Origine {o} déjà publiée ou antérieure : une nouvelle préparation doit apporter un mois plus récent. ») ; `empreinte_donnees` = SHA-256 de `chemin_donnees`. `publier.publier(bd, mois_origine=None)` du lot 1 l'appelle avec `statut="publiee"` et `data/processed/prix_cereales_mensuels.csv` (comportement inchangé).
  - `preparer_publication.ETAPES` : codes `telechargement`, `nettoyage`, `controles`, `calcul`, `relecture`, `publication` (libellés : « Télécharger les données du PAM », « Nettoyer », « Contrôler la qualité », « Calculer les prévisions », « Relecture par l'administrateur », « Publication ») ; chaque étape : `{"code", "statut": "a_faire" | "en_cours" | "ok" | "echec" | "ignoree", "message", "debut", "fin", "resultat"}`.
  - `preparer_publication.lancer(bd, *, auteur_id: int | None, fichier: Path | None, attendre: bool) -> Travail` : sous le verrou de transaction `hashtext('sahelpredict:lancement')` : refuse (`ErreurPreparation` « Un brouillon attend déjà sa relecture : publiez-le ou abandonnez-le. ») s'il existe un brouillon ; si un travail `en_cours` existe : s'il a plus de 60 s et que `pg_try_advisory_lock(hashtext('sahelpredict:preparation'))` réussit (aucun processus vivant), il passe en `echec` avec « Préparation interrompue : le processus s'est arrêté. » et le verrou est relâché ; sinon `ErreurPreparation` « Une préparation est déjà en cours. » ; crée le travail, son dossier `dossier_travail/<id>/` (fichier fourni copié en `source_fournie.csv`), puis lance `[sys.executable, "-m", "taches.preparer_publication", "--executer", str(id)]` avec `cwd = racine_depot / "plateforme"`, l'environnement courant plus `SAHELPREDICT_PREPARE = <dossier>/prix_cereales_mensuels.csv`, sorties dans `<dossier>/journal.txt`, `start_new_session=True` ; sans `attendre`, un fil démon appelle `wait()` (pas de processus zombie). Ce module n'importe ni `predire` ni `nettoyage` au chargement (l'API l'importe).
  - `preparer_publication.executer(travail_id: int, aujourdhui: date | None = None) -> None` (dans le sous-processus, sous `pg_advisory_lock(hashtext('sahelpredict:preparation'))` de session) : (1) source : `copier_fichier` ou `telecharger`, puis `verifier_schema` ; (2) `nettoyer(<dossier>/wfp_food_prices_bfa.csv)` ; restriction aux `market_id` de `data/processed/marches_retenus.csv` ; écriture de `<dossier>/prix_cereales_mensuels.csv` avec exactement les colonnes de `data/processed/prix_cereales_mensuels.csv` ; (3) contrôles : second `nettoyer` avec `nettoyage.FIN_SELECTION` remplacé, pour cet appel seulement (`unittest.mock.patch.object`), par le dernier mois des données, pour `selection_actuelle` ; `derive` sur `predire.table_variables(3)`, variables `predire.modele(3)["variables"]`, `fin_apprentissage = predire.modele(3)["fin_apprentissage"]` ; rapport dans `resultat` de l'étape ; un contrôle `bloquant` arrête là (travail `echec`, message « Contrôles bloquants : {libellés}. ») ; (4) `creer_publication(statut="brouillon", origine = dernier mois des données, auteur_id = travail.cree_par)` ; étape `relecture` passée à `en_cours`, travail `termine` avec `publication_id`. Toute exception d'une étape : étape `echec` avec le message (`ErreurSource`, `EntreeInvalide`) ou « Erreur inattendue : voir journal.txt du travail {id}. », travail `echec`, `fin` renseignée ; jamais d'écriture hors du dossier du travail.
  - Ligne de commande : `python -m taches.preparer_publication [--fichier CHEMIN]` → `lancer(attendre=True)`, affiche chaque étape et sort avec 0 (`termine`) ou 1 ; `--executer ID` est interne (masqué de l'aide).
  - `tests/fabrique_pam.py` : `fabriquer(sortie: Path, mois_en_plus: int = 1, variation: float = 0.02, colonnes_absentes: tuple[str, ...] = (), revisions: dict | None = None) -> Path` : reconstruit, depuis `data/processed/prix_cereales_mensuels.csv` (versionné), un fichier au format du PAM pour les 40 marchés (une ligne par `prix_brut` non nul, `date` = AAAA-MM-15, `commodity` Millet, Sorghum (white), Maize (white), `pricetype` Retail, `unit` KG, `currency` XOF, nom brut « Ouagadougo (Sankaryare) »), puis ajoute `mois_en_plus` mois où le prix = dernier `prix_brut` connu × (1 + `variation`) arrondi à l'unité ; `python -m tests.fabrique_pam [--mois-en-plus N]` écrit le CSV sur la sortie standard.

- [ ] **Step 1: Écrire les tests qui échouent** : `test_hdx_injoignable` (`telecharger` avec un `ouvrir` qui lève `URLError("timed out")` → `ErreurSource` dont le message contient « déposez le fichier ») ; `test_schema_inattendu` (fichier fabriqué sans `pricetype` → message exact « Format du fichier du PAM inattendu : colonnes absentes : pricetype. ») ; `test_lancer_n_importe_pas_predire` (sous-processus : `import taches.preparer_publication; import sys; print("predire" in sys.modules)` → `False`) ; `test_une_seule_preparation` (travail `en_cours` récent → `ErreurPreparation`) ; `test_travail_interrompu_libere` (travail `en_cours` de plus de 60 s sans processus → passe en `echec`, le nouveau démarre) ; `test_brouillon_existant_bloque` ; `test_publier_du_lot1_inchange` (les tests `test_taches_publication.py` et `test_publier_refuse_une_origine_anterieure` restent verts) ; et, marqués `@pytest.mark.lent` (base `base_archives`, `SAHELPREDICT_DOSSIER_TRAVAIL` = `tmp_path`) :

```python
def test_preparation_complete_cree_un_brouillon(bd, base_archives, tmp_path):
    fichier = fabrique_pam.fabriquer(tmp_path / "pam.csv", mois_en_plus=1)
    t = preparer_publication.lancer(bd, auteur_id=None, fichier=fichier, attendre=True)
    bd.refresh(t)
    assert t.statut == "termine", t.etapes
    assert [e["statut"] for e in t.etapes] == ["ok", "ok", "ok", "ok", "en_cours", "a_faire"]
    pub = bd.get(Publication, t.publication_id)
    assert (pub.statut, pub.mois_origine, pub.publiee_le) == ("brouillon", "2026-11", None)
    prepare = Path(reglages().dossier_travail) / str(t.id) / "prix_cereales_mensuels.csv"
    assert pub.empreinte_donnees == sha256(prepare)
    assert pd.read_csv(prepare).market_id.nunique() == 40
    assert bd.query(Prevision).filter_by(publication_id=pub.id, horizon=3).count() > 0
    assert bd.query(Prevision).filter_by(publication_id=pub.id, horizon=4).count() > 0
    assert bd.query(func.max(Prix.mois)).scalar() == "2026-10"          # aucun prix chargé avant « Publier »
    assert git_status_porcelain("data", "modeles") == ""                 # aide : git status --porcelain -- data modeles

def test_preparation_echoue_proprement(bd, base_archives, tmp_path):        # Review Focus n° 2
    fichier = fabrique_pam.fabriquer(tmp_path / "pam.csv", colonnes_absentes=("pricetype",))
    t = preparer_publication.lancer(bd, auteur_id=None, fichier=fichier, attendre=True)
    bd.refresh(t)
    assert t.statut == "echec" and t.etapes[0]["statut"] == "echec"
    assert "colonnes absentes" in t.etapes[0]["message"]
    assert bd.query(Publication).filter_by(statut="brouillon").count() == 0
    assert preparer_publication.lancer(bd, auteur_id=None, fichier=fabrique_pam.fabriquer(tmp_path / "ok.csv"), attendre=True).statut == "termine"

def test_sans_mois_nouveau_bloquant(bd, base_archives, tmp_path):
    t = preparer_publication.lancer(bd, auteur_id=None, fichier=fabrique_pam.fabriquer(tmp_path / "p.csv", mois_en_plus=0), attendre=True)
    bd.refresh(t)
    assert t.statut == "echec" and t.etapes[2]["resultat"]["niveau"] == "bloquant"
```

- [ ] **Step 2:** `pytest tests/test_preparation.py -v` ; attendu : FAIL.
- [ ] **Step 3: Implémenter** ; ajouter `plateforme/donnees/travail/` au `.gitignore` racine.
- [ ] **Step 4:** `pytest -q` (y compris les tests lents) ; à la racine, les 13 tests du prototype ; `git status --short data modeles src` vide hormis `src/variables.py` déjà commité ; attendu : PASS.
- [ ] **Step 5: Commit** : `git -c user.name="Abdoul Aziz ZOROM" commit -m "Plateforme lot 2 : préparation de la publication mensuelle en sous-processus (téléchargement, nettoyage, contrôles, calcul du brouillon)"`.

### Task 7: API des publications : lancement, suivi des travaux, aperçu, Publier et Abandonner

**Files:**
- Create: `plateforme/api/sahelapi/publications.py`, `plateforme/api/sahelapi/routes/admin_publications.py`, `plateforme/api/tests/test_admin_publications.py`
- Modify: `sahelapi/affichage.py` (`grille_publication`), `sahelapi/schemas.py`, `sahelapi/app.py`, `sahelapi/libelles.py` (statuts de publication), `plateforme/api/tests/conftest.py` (aide `brouillon_synthetique`)

**Interfaces:**
- Consumes: `preparer_publication.lancer`, `charger_donnees.fusionner_prix`, `affichage.dernier_mois_publie`, `audit.journaliser`, `Travail`, `Publication.visible()`.
- Produces:
  - `affichage.grille_publication(bd, publication: Publication, horizon: int) -> list[LignePrevision]` : grille 40 × 3 de la publication (quelle que soit son statut) pour la cible `mois_origine + horizon`, grandeur `modele`, avec la référence (naïve corrigée) ; la qualité des lignes porte sur les prix déjà publiés.
  - `publications.publier(bd, publication_id: int, acteur_id: int, acquittement: bool, ip: str | None) -> Publication` : sous le verrou de transaction `hashtext('sahelpredict:publication')` et `SELECT ... FOR UPDATE` de la publication : 409 « Cette publication n'est plus un brouillon (statut : {libellé}). » ; rapport `bloquant` → 409 « Contrôles bloquants : publication impossible. » ; rapport `attention` sans `acquittement` → 422 « Cochez la case de prise de connaissance des contrôles à examiner avant de publier. » ; origine ≤ dernier mois publié → 409 « Une publication plus récente a été publiée entre-temps : préparez-en une nouvelle. » ; SHA-256 du CSV préparé ≠ `empreinte_donnees` → 409 « Les données de travail ont changé depuis la préparation : préparez une nouvelle publication. » ; puis `t = maintenant`, `fusionner_prix(bd, csv préparé, t)`, `statut="publiee"`, `publiee_le = t + 1 ms` (P4), `publiee_par = acteur_id`, étapes `relecture` et `publication` à `ok` dans le travail, entrée `publication_publiee` (`cible="publication:{id}"`, `details={"mois_origine", "acquittement", "prix_nouveaux", "prix_revises"}`), une seule validation.
  - `publications.abandonner(bd, publication_id, acteur_id, ip) -> Publication` : 409 si ce n'est pas un brouillon ; `statut="abandonnee"`, `abandonnee_le`, étapes `relecture` `ok` et `publication` `ignoree` (« Abandonnée »), entrée `publication_abandonnee`. Aucune autre fonction ne change le statut d'une publication (P9).
  - Routes (routeur `Depends(administrateur)`) : `POST /admin/publications/preparations` (formulaire multipart, champ facultatif `fichier`, 50 Mo au plus sinon 413 « Fichier trop volumineux (50 Mo au plus). ») → 202 `TravailSortie` et entrée `preparation_lancee` (`cible="travail:{id}"`, `details={"source": "hdx" | "fichier"}`) ; `ErreurPreparation` → 409 avec son message ; `GET /admin/travaux/{id}` → `TravailSortie` {`id`, `statut`, `statut_libelle`, `source`, `debut`, `fin`, `cree_par_libelle`, `publication_id`, `etapes`: list[`EtapeSortie` {`code`, `libelle`, `statut`, `statut_libelle`, `message`, `debut`, `fin`}]} ; `GET /admin/publications` → list[`PublicationAdmin` {`id`, `statut`, `statut_libelle`, `source`, `methode`, `mois_origine`, `cree_le`, `publiee_le`, `abandonnee_le`, `auteur_libelle`, `publiee_par_libelle`, `version_modele`, `commit`, `empreinte_modele`, `empreinte_donnees`, `travail_id`}] triée par `cree_le` décroissant ; `GET /admin/publications/{id}` → `PublicationDetail` {`publication`, `travail`: `TravailSortie | None`, `rapport`: `RapportQualite | None` {`niveau`, `niveau_libelle`, `controles`: list[{`code`, `libelle`, `niveau`, `niveau_libelle`, `message`, `details`}]}, `apercu_h3`, `apercu_h4`: list[`LignePrevision`], `publiable`: bool, `motif_non_publiable`: str | None, `acquittement_requis`: bool} ; `POST /admin/publications/{id}/publier` (`{"acquittement": bool}`) et `/abandonner` → `PublicationAdmin`.
  - Libellés : « Brouillon », « Publiée », « Abandonnée » ; statuts d'étape « À faire », « En cours », « Terminée », « Échec », « Ignorée ».
  - Aide `brouillon_synthetique(bd, dossier: Path, valeur: float = 9999.0, rapport_niveau: str = "ok") -> Publication` : écrit dans `dossier` un CSV préparé = `data/processed` + 120 lignes 2026-11 (dernier prix × 1,02), crée le travail `termine` (rapport du niveau demandé) et le brouillon d'origine 2026-11 (h = 3 : lignes de l'archive d'origine 2026-10 recopiées avec la cible 2027-02 ; h = 4 : mêmes lignes avec la cible 2027-03 ; toutes les prévisions égales à `valeur` ; `empreinte_donnees` exacte).

- [ ] **Step 1: Écrire les tests qui échouent** : `test_lancer_une_preparation` (le lancement est remplacé par une fonction factice qui enregistre ses arguments ; 202, entrée `preparation_lancee`, fichier déposé transmis) ; `test_fichier_trop_volumineux` (413) ; `test_detail_et_apercu` (120 lignes h = 3 visant 2027-02, chacune avec `reference` non nulle) ; `test_attention_exige_l_acquittement` (422 puis 200 avec `acquittement=true`) ; `test_bloquant_interdit` (409) ; `test_publier_charge_les_prix_et_fige` (après publication : `max(prix.mois) == "2026-11"`, `charge_le` des 120 lignes < `publiee_le`, réunion `2027-01` du point de vue d'un analyste : origine `2026-11`, `prevision == 9999.0` ; une seconde publication ou un abandon → 409) ; `test_abandonner` (statut `abandonnee`, aucun prix chargé) ; `test_donnees_de_travail_modifiees` (409) ; et :

```python
def test_brouillon_jamais_visible_des_analystes(client_connecte, base_archives, tmp_path):     # RF n° 3
    brouillon_synthetique(base_archives, tmp_path, valeur=9999.0)
    c = client_connecte
    assert all(x["mois_reunion"] != "2027-02" for x in c.get("/api/v1/reunions").json())
    for url in ("/api/v1/reunions/2027-01", "/api/v1/regions/synthese?mois_reunion=2027-01",
                "/api/v1/marches/129?mois_reunion=2027-01", "/api/v1/marches/129/previsions-passees?cereale=mil",
                "/api/v1/exports/2026-12/liste.xlsx"):
        r = c.get(url)
        assert "9999" not in (r.text if "xlsx" not in url else cellules(r.content)), url
    assert c.get("/api/v1/reunions/2026-12").json()["dernier_mois_publie"] == "2026-10"
    assert c.get("/api/v1/admin/publications").status_code == 403

def test_publications_concurrentes(base_archives, tmp_path):                                   # RF n° 1
    pub = brouillon_synthetique(base_archives, tmp_path)
    ...  # deux administrateurs, deux fils, threading.Barrier(2), chacun appelle publications.publier
         # avec sa propre session ; exactement un succès et une HTTPException 409 ;
         # 120 lignes 2026-11 dans prix (pas 240 écritures : charge_le identique pour toutes) ;
         # exactement une entrée « publication_publiee ».
```

- [ ] **Step 2:** `pytest tests/test_admin_publications.py -v` ; attendu : FAIL.
- [ ] **Step 3: Implémenter.**
- [ ] **Step 4:** `pytest -q` ; `python -m sahelapi.openapi` ; attendu : PASS.
- [ ] **Step 5: Commit** : `git -c user.name="Abdoul Aziz ZOROM" commit -m "Plateforme lot 2 : API des publications (préparation, travaux, aperçu, Publier et Abandonner sous verrou)"`.

### Task 8: Suivi des prévisions (`GET /suivi`)

**Files:**
- Create: `plateforme/api/sahelapi/suivi.py`, `plateforme/api/sahelapi/routes/suivi.py`, `plateforme/api/tests/test_suivi.py`
- Modify: `sahelapi/schemas.py`, `sahelapi/app.py`

**Interfaces:**
- Consumes: `confiance.DEBUT_SUIVI`, `confiance.arrivees_des_mois`, `confiance.publication_suivie`, `confiance.lignes_suivies` (tâche 4) : aucune requête de suivi n'est réécrite.
- Produces:
  - `suivi.SEUIL_EVENEMENT = 0.20` (hausse réelle de plus de 20 % entre le dernier prix de l'origine et le prix réalisé) ; `MESSAGE_VIDE` = « Aucun mois de suivi pour l'instant : les prix de novembre 2026 sont attendus entre mi-décembre et fin janvier. » ; `MESSAGE_LOT_FINAL` = « Le contrôle unique d'octobre 2026 (lot final) n'entre pas dans ce suivi : voir la page Méthode. ».
  - `suivi.mesures(lignes: list[LigneSuivie]) -> Mesures` (fonction pure) : `cas`, `mae_modele` et `mae_reference` (arrondies à 2 décimales), `avantage` = MAE modèle - MAE référence (2 décimales), `couverture_pct` (part des prix réalisés dans [borne basse ; borne haute], bornes incluses, sur les lignes ayant des bornes, 1 décimale, `None` sans ligne), `alertes` {`justes`, `manquees`, `fausses`} (événement = `realise / dernier_prix - 1 > SEUIL_EVENEMENT`, alerte = `alerte` enregistrée).
  - `suivi.suivi(bd, horizon: int) -> Suivi` : pour chaque mois de `arrivees_des_mois(bd)` (sans `avant` : valeurs courantes, P7), publication `publication_suivie(bd, mois, arrivee, horizon)`, lignes `lignes_suivies(...)` ; un mois sans publication ou sans ligne est omis. `Suivi` {`horizon`, `debut_suivi`, `mois`: list[`MoisSuivi` {`mois_cible`, `publication_id`, `mois_origine`, `publiee_le`, `prix_revises` (lignes dont `charge_le` > arrivée du mois), …`Mesures`}], `par_region`: list[{`region`, `region_libelle`, …`Mesures`}], `par_cereale`: list[{`cereale`, `cereale_libelle`, …`Mesures`}], `cumul`: `Mesures | None`, `message_vide`: str | None, `message_lot_final`, `lien_lot_final` = `"/methode#lot-final"`}.
  - `GET /suivi?horizon=3` (défaut 3 ; 422 si autre que 3 ou 4 ; exige `compte_courant`).

- [ ] **Step 1: Écrire les tests qui échouent** ; jeu semé `semer_suivi(bd)` (deux marchés 1 « Centre » et 2 « Nord », une publication `modele` publiée le 03/12/2026 d'origine 2026-08 visant 2026-11 à h = 3, prix de 2026-11 chargés le 10/01/2027) avec les lignes (marché, céréale, dernier prix, prévision, basse, haute, alerte, naïve corrigée, réalisé) : (1, mil, 200, 210, 190, 230, faux, 205, 220) ; (1, sorgho, 100, 130, 110, 150, vrai, 105, 125) ; (2, mil, 100, 105, 95, 115, faux, 100, 130) ; (2, mais, 150, 170, 150, 190, vrai, 160, 150).

```python
def test_mesures_du_mois(client_connecte, bd):
    semer_suivi(bd)
    s = client_connecte.get("/api/v1/suivi?horizon=3").json()
    m = s["mois"][0]
    assert (m["mois_cible"], m["cas"], m["mae_modele"], m["mae_reference"], m["avantage"]) == ("2026-11", 4, 15.0, 18.75, -3.75)
    assert m["couverture_pct"] == 75.0 and m["alertes"] == {"justes": 1, "manquees": 1, "fausses": 1}
    regions = {r["region"]: (r["mae_modele"], r["mae_reference"], r["couverture_pct"]) for r in s["par_region"]}
    assert regions == {"Centre": (7.5, 17.5, 100.0), "Nord": (22.5, 20.0, 50.0)}
    cer = {c["cereale"]: (c["mae_modele"], c["mae_reference"]) for c in s["par_cereale"]}
    assert cer == {"mil": (17.5, 22.5), "sorgho": (5.0, 20.0), "mais": (20.0, 10.0)}
    assert s["message_vide"] is None

def test_suivi_vide(client_connecte, base_archives):
    s = client_connecte.get("/api/v1/suivi").json()
    assert s["mois"] == [] and s["message_vide"] == MESSAGE_VIDE

def test_publication_posterieure_aux_prix_ignoree(client_connecte, bd): ...   # publiée le 11/01/2027 : 0 mois
def test_brouillon_et_lot_final_exclus(client_connecte, bd): ...             # brouillon visant 2026-11 ; publication visant 2026-10 : ignorés
def test_horizon_4_et_422(client_connecte, bd): ...                          # h = 4 : aucun mois ; horizon=5 → 422

def test_suivi_compte_les_prix_revises(client_connecte, bd):                   # RF n° 4
    semer_suivi(bd)
    ...  # fusionner_prix révise le prix réalisé de (2, mil) de 130 à 120 le 10/02/2027 :
         # mae_modele passe à 12.5, prix_revises == 1, mois_cible et arrivée inchangés.
```

- [ ] **Step 2:** `pytest tests/test_suivi.py -v` ; attendu : FAIL.
- [ ] **Step 3: Implémenter.**
- [ ] **Step 4:** `pytest -q` ; `python -m sahelapi.openapi` ; attendu : PASS.
- [ ] **Step 5: Commit** : `git -c user.name="Abdoul Aziz ZOROM" commit -m "Plateforme lot 2 : suivi des prévisions archivées (erreurs, référence, couverture, alertes, ventilations)"`.

### Task 9: Surveillance et vue d'ensemble de l'administration

**Files:**
- Create: `plateforme/api/sahelapi/surveillance.py`, `plateforme/api/sahelapi/routes/admin_surveillance.py`, `plateforme/api/tests/test_surveillance.py`
- Modify: `sahelapi/schemas.py`, `sahelapi/app.py`, `sahelapi/affichage.py` (`etat_reunion_courante`)

**Interfaces:**
- Consumes: `suivi.suivi(bd, 3)`, rapport de qualité du travail de la dernière publication publiée qui en a un, `affichage.grille_reunion` (logique du bandeau).
- Produces:
  - Constantes (valeurs de `docs/surveillance.md`) : `SEUIL_MAE = 30.0` (FCFA/kg) ; `MOIS_AVANTAGE = 3` ; `COUVERTURE_MIN, COUVERTURE_MAX = 65.0, 95.0` ; `SEUIL_DERIVE = 10.0` (%) ; `RETARD_MAX = 5` (mois).
  - `surveillance.indicateurs(mois: list[MoisSuivi], rapport: dict | None) -> list[Indicateur]` (fonction pure) ; `Indicateur` {`code`, `nom`, `calcul`, `seuil`, `valeur`: float | None, `valeur_texte`, `statut`: `ok` | `alerte` | `indisponible`, `statut_libelle` (« Normal », « Seuil franchi », « Pas encore mesurable »), `action`}, dans l'ordre : `erreur_modele` (moyenne des MAE des 3 derniers mois de suivi ; alerte si > 30 ; indisponible sans mois), `avantage` (alerte si les 3 derniers avantages sont positifs ; indisponible sous 3 mois ; valeur = moyenne des 3), `calibration` (couverture des 3 derniers mois, pondérée par les cas ; alerte hors [65 ; 95]), `qualite_donnees` (alerte si le rapport a un contrôle `valeurs_figees` ou `sans_prix` non `ok` ou un `retard` avec h ≥ 5 ; indisponible sans rapport), `derive` (part du contrôle `derive` ; alerte si > 10 ; indisponible sans rapport). Textes `nom`, `calcul`, `seuil`, `action` repris de `docs/surveillance.md`.
  - `affichage.etat_reunion_courante(bd) -> EtatConfiance | None` : état du bandeau de la réunion du mois courant (`None` si aucune publication et h ≤ 4).
  - `GET /admin/surveillance` → {`indicateurs`, `bandeau`: `EtatSortie | None`, `mois_reunion`, `rapport`: `RapportQualite | None`, `rapport_publication_id`: int | None}.
  - `GET /admin/apercu` → {`demandes_en_attente`: int, `suppressions_demandees`: int, `derniere_publication`: `PublicationAdmin | None`, `brouillon`: `PublicationAdmin | None`, `travail_en_cours`: `TravailSortie | None`, `bandeau`: `EtatSortie | None`, `mois_reunion`: str}.

- [ ] **Step 1: Écrire les tests qui échouent** : `test_indicateurs_sans_suivi` (cinq indicateurs `indisponible`) ; `test_erreur_modele` (MAE 31, 32, 33 → alerte, valeur 32.0 ; 20, 21, 22 → ok) ; `test_avantage` (0,1 ; 0,2 ; 0,3 → alerte ; -0,1 ; 0,2 ; 0,3 → ok) ; `test_calibration` (couvertures 60, 62, 64 à cas égaux → alerte, valeur 62.0) ; `test_qualite_et_derive` (rapport avec `valeurs_figees` attention et `derive` 12,5 → deux alertes) ; `test_route_surveillance_et_apercu` (semis de la tâche 8 : `erreur_modele` vaut 15.0 ; `apercu.demandes_en_attente` compte les comptes `en_attente` ; un utilisateur reçoit 403).
- [ ] **Step 2:** `pytest tests/test_surveillance.py -v` ; attendu : FAIL.
- [ ] **Step 3: Implémenter.**
- [ ] **Step 4:** `pytest -q` ; `python -m sahelapi.openapi` ; attendu : PASS.
- [ ] **Step 5: Commit** : `git -c user.name="Abdoul Aziz ZOROM" commit -m "Plateforme lot 2 : tableau de surveillance (cinq indicateurs) et vue d'ensemble de l'administration (API)"`.

---

## Partie B : interface web

### Task 10: Espace d'administration : garde, navigation et vue d'ensemble

**Files:**
- Create: `plateforme/web/src/lib/admin-serveur.ts`, `src/lib/admin-serveur.test.ts`, `src/app/(app)/admin/layout.tsx`, `src/app/(app)/admin/page.tsx`, `src/components/admin/NavigationAdmin.tsx`, `src/components/admin/BadgeNiveau.tsx`, `src/components/admin/BadgeNiveau.test.tsx`
- Modify: `src/lib/api/types.ts` (généré), `src/components/coquille/EnTete.tsx`, `src/components/coquille/CoquilleApplication.tsx` (rôle transmis)

**Interfaces:**
- Consumes: `npm run api:types` ; `GET /api/v1/moi`, `GET /api/v1/admin/apercu`.
- Produces:
  - `exigerAdministrateur(): Promise<Compte>` : `chargerMoi()` ; si pas de compte ou `role !== "administrateur"`, appelle `notFound()`. Appelée par le layout **et** par chaque page `/admin` (une mise en page n'est pas rejouée à chaque navigation) ; aucun `loading.tsx` sous `/admin` (le statut 404 doit partir avant le flux).
  - `EnTete` : prop `estAdministrateur: boolean` ; entrée « Administration » (`/admin`) ajoutée après « Méthode » seulement si vrai ; menu replié sous 768 px inchangé dans son principe.
  - `NavigationAdmin` : « Vue d'ensemble », « Comptes », « Publications », « Surveillance », « Journal » ; `aria-current="page"` sur l'entrée active ; défile horizontalement dans son propre conteneur sous 640 px (jamais la page).
  - `BadgeNiveau({ niveau, libelle })` : `ok` → icône ✓ et couleur `--donnee-stable`, `attention` → ⚠ et `--donnee-hausse` avec contour, `bloquant`/`alerte` → ✕ et `--donnee-alerte` ; le texte est toujours le libellé de l'API.
  - Page `/admin` : cartes « Demandes d'accès en attente » (nombre, lien `/admin/comptes?statut=en_attente`), « Demandes de suppression », « Dernière publication » (origine, date, auteur), « Brouillon à relire » ou « Préparation en cours » (lien), et le bandeau de la réunion du mois (`BandeauConfiance` du lot 1).

- [ ] **Step 1: Écrire les tests qui échouent** : `exigerAdministrateur` lève l'erreur `NEXT_HTTP_ERROR_FALLBACK;404` (celle de `notFound()`) pour un compte `utilisateur` et pour `null`, renvoie le compte pour un administrateur (`chargerMoi` simulé) ; `BadgeNiveau` affiche le libellé et l'icône pour chaque niveau, sans dépendre de la couleur ; `EnTete` n'affiche « Administration » qu'avec `estAdministrateur`.
- [ ] **Step 2:** `npm run test` ; attendu : FAIL.
- [ ] **Step 3: Implémenter** (après `npm run api:types`).
- [ ] **Step 4:** `npm run test && npm run lint && npm run typecheck && npm run build` ; vérification visuelle avec `npm run dev` et l'API locale : `/admin` en administrateur (clair, sombre, 360 px) et en utilisateur (page 404) ; attendu : PASS.
- [ ] **Step 5: Commit** : `git -c user.name="Abdoul Aziz ZOROM" commit -m "Plateforme web lot 2 : espace d'administration (garde 404, navigation, vue d'ensemble)"`.

### Task 11: Page des comptes

**Files:**
- Create: `src/app/(app)/admin/comptes/page.tsx`, `src/components/admin/comptes/TableauComptes.tsx`, `DialogueRefus.tsx`, `DialogueConfirmation.tsx`, `src/lib/admin/comptes.ts`, `src/lib/admin/comptes.test.ts`, `src/components/admin/comptes/comptes.test.tsx`

**Interfaces:**
- Consumes: `GET /admin/comptes`, `POST /admin/comptes/{id}/valider|refuser|desactiver|reactiver`, `PATCH /admin/comptes/{id}/role`, `DELETE /admin/comptes/{id}`.
- Produces:
  - `actionsPossibles(compte: CompteAdmin, moiId: number): Action[]` avec `Action` ∈ {`valider`, `refuser`, `desactiver`, `reactiver`, `promouvoir`, `retrograder`, `supprimer`} : `en_attente` → [`valider`, `refuser`] ; `actif` → [`desactiver`, `promouvoir` ou `retrograder`] (+ `supprimer` si suppression demandée) ; `desactive` → [`reactiver`, `supprimer`] ; `refuse` → [`supprimer`] ; pour soi-même : ni `desactiver`, ni `retrograder`, ni `supprimer`. Le serveur reste juge (409 affiché tel quel).
  - Page : onglets par statut avec compteurs (« En attente (3) »...) et « Suppressions demandées », recherche (paramètre d'URL `recherche`, envoi au clavier), pagination de 25 ; tableau (nom, organisation, fonction, courriel, motif de la demande, statut, rôle, dates) transformé en cartes sous 768 px ; actions par boutons libellés (« Valider », « Refuser », « Désactiver », « Réactiver », « Rendre administrateur », « Retirer le rôle d'administrateur », « Supprimer le compte ») ; `DialogueRefus` (motif obligatoire, 500 caractères au plus, compteur visible) ; `DialogueConfirmation` pour désactiver, retirer le rôle et supprimer (texte explicite, focus piégé comme `DialogueSuppression` du lot 1, Échap ferme) ; message de l'API dans une zone `role="status"` après succès, `role="alert"` après erreur ; `router.refresh()` après chaque action.

- [ ] **Step 1: Écrire les tests qui échouent** : `actionsPossibles` (les cinq cas, et soi-même administrateur actif → `[]`) ; `DialogueRefus` refuse l'envoi d'un motif vide et appelle la fonction d'envoi avec le motif saisi ; un 409 de l'API (« Au moins un administrateur actif doit rester. ») est affiché dans `role="alert"`.
- [ ] **Step 2:** `npm run test` ; attendu : FAIL.
- [ ] **Step 3: Implémenter.**
- [ ] **Step 4:** tests, lint, typecheck, construction ; parcours manuel (demande d'accès, validation, courriel dans Mailpit, refus avec motif) en clair et en sombre, à 360 px et au clavier ; attendu : PASS.
- [ ] **Step 5: Commit** : `git -c user.name="Abdoul Aziz ZOROM" commit -m "Plateforme web lot 2 : administration des comptes (validation, refus motivé, désactivation, rôles, suppression)"`.

### Task 12: Pages des publications (liste, préparation, relecture, Publier et Abandonner)

**Files:**
- Create: `src/app/(app)/admin/publications/page.tsx`, `src/app/(app)/admin/publications/[id]/page.tsx`, `src/components/admin/publications/FormulairePreparation.tsx`, `SuiviEtapes.tsx`, `RapportQualite.tsx`, `ActionsPublication.tsx`, `ApercuPrevisions.tsx`, `src/lib/admin/etapes.ts`, `src/lib/admin/etapes.test.ts`, `src/components/admin/publications/publications.test.tsx`
- Modify: `src/components/liste/TableauPrevisions.tsx` (prop `sansSelection`)

**Interfaces:**
- Consumes: `POST /admin/publications/preparations` (`FormData`, champ `fichier`), `GET /admin/travaux/{id}`, `GET /admin/publications`, `GET /admin/publications/{id}`, `POST /admin/publications/{id}/publier|abandonner`.
- Produces:
  - `resumeEtapes(etapes: EtapeSortie[]): { courante: string | null; terminees: number; echec: EtapeSortie | null; fini: boolean }` ; `peutPublier(detail: PublicationDetail, acquitte: boolean): { possible: boolean; raison: string | null }` (miroir de `publiable`, `acquittement_requis` ; le serveur reste juge).
  - Liste : tableau (n°, origine, statut avec `BadgeNiveau`-like de statut, créée le, publiée le, auteur, version du modèle, commit) ; bouton « Préparer une publication » qui ouvre `FormulairePreparation` (champ fichier facultatif « Fichier du PAM (facultatif) : sans fichier, les données sont téléchargées depuis HDX », type `.csv`, bouton « Lancer la préparation ») désactivé si un brouillon ou une préparation existe (avec la raison).
  - `SuiviEtapes({ travailId })` : sondage `GET /admin/travaux/{id}` toutes les 2 000 ms tant que `statut === "en_cours"` ; liste ordonnée des six étapes (icône et libellé de statut, message) dans une zone `aria-live="polite"` ; à la fin : lien « Relire la publication » si `publication_id`, sinon le message d'échec en `role="alert"` ; arrêt du sondage au démontage.
  - Détail : en-tête (origine, statut, empreintes du modèle et des données, commit, auteur), `SuiviEtapes` figé, `RapportQualite` (niveau global puis un bloc par contrôle : `BadgeNiveau`, message, détails repliables dans un `<details>` en tableau), `ApercuPrevisions` (bascule « 3 mois » / « 4 mois », `TableauPrevisions` du lot 1 avec `sansSelection`, mention « Aperçu : ces prévisions ne sont visibles d'aucun analyste tant qu'elles ne sont pas publiées. »), `ActionsPublication` (case « J'ai pris connaissance des contrôles à examiner » si `acquittement_requis` ; « Publier » ouvre une confirmation : « Publier rend ces prévisions visibles par tous les utilisateurs et charge les nouveaux prix ; une publication ne peut plus être modifiée. » ; « Abandonner » avec confirmation ; boutons absents si le statut n'est pas `brouillon`).

- [ ] **Step 1: Écrire les tests qui échouent** : `resumeEtapes` (étape courante, échec, fin) ; `peutPublier` (bloquant → impossible avec la raison de l'API ; attention sans case → impossible ; avec case → possible) ; `SuiviEtapes` (avec des minuteries simulées : deux sondages puis arrêt quand `statut` devient `termine`, lien vers la publication) ; `ActionsPublication` (bouton « Publier » désactivé tant que la case n'est pas cochée quand l'acquittement est requis).
- [ ] **Step 2:** `npm run test` ; attendu : FAIL.
- [ ] **Step 3: Implémenter.**
- [ ] **Step 4:** tests, lint, typecheck, construction ; parcours manuel complet sur la pile locale avec un fichier fabriqué (`python -m tests.fabrique_pam > /tmp/...`, hors dépôt) jusqu'à « Abandonner » (ne pas publier sur la base de démonstration) ; attendu : PASS.
- [ ] **Step 5: Commit** : `git -c user.name="Abdoul Aziz ZOROM" commit -m "Plateforme web lot 2 : publications (préparation, suivi des étapes, rapport de qualité, aperçu, Publier et Abandonner)"`.

### Task 13: Pages de surveillance et du journal, page de confidentialité

**Files:**
- Create: `src/app/(app)/admin/surveillance/page.tsx`, `src/app/(app)/admin/journal/page.tsx`, `src/components/admin/IndicateurSurveillance.tsx`, `src/components/admin/journal/FiltresJournal.tsx`, `TableauJournal.tsx`, `src/components/admin/Pagination.tsx`, `src/lib/admin/journal.ts`, `src/lib/admin/journal.test.ts`, `src/components/admin/surveillance.test.tsx`
- Modify: `src/app/(legal)/confidentialite/page.tsx`

**Interfaces:**
- Consumes: `GET /admin/surveillance`, `GET /admin/journal`.
- Produces:
  - `parametresJournal(params: URLSearchParams): { action?: string; du?: string; au?: string; acteur?: string; page: number }` (valeurs invalides ignorées, page ≥ 1).
  - Surveillance : cinq cartes `IndicateurSurveillance` (nom, valeur au format français, seuil, statut avec `BadgeNiveau`, calcul, action) ; bandeau courant (`BandeauConfiance`) ; dernier rapport de qualité (`RapportQualite` de la tâche 12) avec lien vers sa publication ; phrase « Les indicateurs portent sur les prévisions à 3 mois ; un mois cible sans publication archivée avant ses prix n'est pas compté. ».
  - Journal : filtres (liste des actions fournie par l'API, dates « du » et « au », texte « acteur »), envoyés en paramètres d'URL ; tableau (date et heure au format français, acteur, action, cible, détails lisibles, IP) transformé en cartes sous 768 px ; `Pagination` (« Page 2 sur 7 », liens Précédent et Suivant, `aria-label` explicites).
  - Confidentialité : ajout du journal d'audit (actions, date, compte, adresse IP), finalité (sécurité et traçabilité des publications), conservation 12 mois, purge par `python -m taches.purger` ; mention qu'une suppression de compte retire le courriel du journal et ne garde que l'identifiant.

- [ ] **Step 1: Écrire les tests qui échouent** : `parametresJournal` (page « 0 » → 1, date mal écrite ignorée) ; `IndicateurSurveillance` (statut `alerte` affiché en texte « Seuil franchi » avec icône ; `indisponible` → « Pas encore mesurable », sans valeur) ; `Pagination` (pas de lien « Précédent » en page 1).
- [ ] **Step 2:** `npm run test` ; attendu : FAIL.
- [ ] **Step 3: Implémenter.**
- [ ] **Step 4:** tests, lint, typecheck, construction ; vérification visuelle (clair, sombre, 360 px) ; attendu : PASS.
- [ ] **Step 5: Commit** : `git -c user.name="Abdoul Aziz ZOROM" commit -m "Plateforme web lot 2 : tableau de surveillance, journal d'audit filtrable et confidentialité mise à jour"`.

### Task 14: Page de suivi pour tous les utilisateurs et accueil « données trop anciennes »

**Files:**
- Create: `src/app/(app)/suivi/page.tsx`, `src/components/suivi/TableauSuivi.tsx`, `src/components/suivi/Ventilation.tsx`, `src/lib/suivi.ts`, `src/lib/suivi.test.ts`
- Modify: `src/components/coquille/EnTete.tsx` (entrée « Suivi » après « Régions »), `src/app/(app)/page.tsx` (complément d), `src/components/reunion/MessageEtat.tsx` (reliquat), `src/components/methode/ContenuMethode.tsx` (ancre `id="lot-final"` sur la section du lot final si elle n'existe pas)

**Interfaces:**
- Consumes: `GET /suivi?horizon=`.
- Produces:
  - `libelleAvantage(avantage: number | null): string` : négatif → « le modèle fait mieux de 3,8 FCFA/kg », positif → « la référence fait mieux de 2,0 FCFA/kg », 0 → « égalité », null → « non mesuré » (U+00A0 avant FCFA, une décimale) ; `formatCouverture(p: number | null): string` (« 75,0 % » ou « non mesurée »).
  - Page `/suivi` : titre « Suivi des prévisions », bascule « à 3 mois » / « à 4 mois » (paramètre d'URL `horizon`) avec la phrase « Le bandeau de confiance se fonde sur le suivi à 3 mois ; un mois cible sans publication archivée avant ses prix n'est pas compté. » ; état vide : `message_vide` de l'API dans un encadré ; sinon tableau par mois cible (mois, origine, date d'archivage, cas, MAE du modèle, MAE de la référence, avantage par `libelleAvantage`, couverture de l'intervalle à 80 %, risques de hausse justes, manqués, fausses alertes, « dont N prix révisés » si non nul) ; ventilations par région et par céréale (libellés de l'API) ; cumul ; `message_lot_final` avec lien vers `/methode#lot-final` ; source PAM et licence. Aucun graphique (lot 2) ; aucune couleur de marque sur les données.
  - Accueil (complément d) : en état `donnees_trop_anciennes`, sous-titre « Derniers prix publiés : {mois} », sans horizon ; `MessageEtat` dit alors « Les derniers prix publiés datent de trop longtemps pour cette réunion. » au lieu de « Les prix du mois n'ont pas encore été publiés ».

- [ ] **Step 1: Écrire les tests qui échouent** : `libelleAvantage(-3.75)` → « le modèle fait mieux de 3,8 FCFA/kg » (avec U+00A0) ; `libelleAvantage(2)` ; `libelleAvantage(null)` ; `formatCouverture(75)` → « 75,0 % » (U+00A0) ; `TableauSuivi` affiche « dont 1 prix révisé » quand `prix_revises = 1` ; l'accueil en état `donnees_trop_anciennes` ne contient pas « horizon ».
- [ ] **Step 2:** `npm run test` ; attendu : FAIL.
- [ ] **Step 3: Implémenter.**
- [ ] **Step 4:** tests, lint, typecheck, construction ; vérification visuelle (état vide, puis état rempli sur une base de test semée) en clair, en sombre et à 360 px ; attendu : PASS.
- [ ] **Step 5: Commit** : `git -c user.name="Abdoul Aziz ZOROM" commit -m "Plateforme web lot 2 : page de suivi des prévisions et accueil sans horizon quand les données sont trop anciennes"`.

---

## Partie C : intégration

### Task 15: Pile, tests de bout en bout, accessibilité, documentation

**Files:**
- Modify: `plateforme/docker-compose.yml` (volume `sahelpredict_travail` monté sur `/app/plateforme/donnees/travail` du service `api` ; `ip_range: 172.30.41.128/25` dans l'IPAM du réseau `relais`, complément b), `plateforme/api/Dockerfile` (`mkdir -p plateforme/donnees/travail` avant le `chown`), `plateforme/api/Dockerfile.dockerignore` (`plateforme/donnees/travail`), `plateforme/api/tests/test_revue_finale.py` (test de l'`ip_range`), `plateforme/web/e2e/preparation.ts` (compte administrateur e2e, deuxième état de session), `plateforme/web/e2e/aides.ts`, `plateforme/web/e2e/parcours-analyste.spec.ts` (reliquat février 2027), `plateforme/web/e2e/accessibilite.spec.ts`, `plateforme/web/e2e/mobile-et-reseau.spec.ts`, `plateforme/web/.gitignore` (`e2e/.tmp/`), `plateforme/README.md`, `docs/journal_de_bord.md`
- Create: `plateforme/web/e2e/administration.spec.ts`, `plateforme/web/e2e/publication.spec.ts`, `plateforme/web/e2e/suivi.spec.ts`

**Interfaces:**
- Consumes: toute la pile ; `tests/fabrique_pam.py` exécuté sur l'hôte avec `${SAHELPREDICT_PYTHON:-~/.venvs/sahelpredict-plateforme/bin/python}` depuis `plateforme/api` (les tests ne sont pas dans l'image).
- Produces:
  - `preparation.ts` : en plus du compte du lot 1, compte `e2e-admin@sahelpredict.local` (rôle administrateur, `taches.comptes creer --admin`, mot de passe `SAHELPREDICT_E2E_MDP_ADMIN` tiré au hasard) et état `e2e/.auth/session-admin.json`.
  - `aides.ts` : `moisReunionParDefaut` ne renvoie que le mois courant s'il a des prévisions ; sinon la réunion publiée la plus récente pour les étapes qui sélectionnent un marché.
  - Test `test_ip_range_exclut_caddy` : l'`ip_range` lu dans la composition (expression régulière, comme le lot 1) est un sous-réseau de `172.30.41.0/24` qui ne contient pas `172.30.41.10`.

- [ ] **Step 1: Écrire les tests qui échouent**
  - `administration.spec.ts` : en utilisateur, `page.goto("/admin")`, `/admin/comptes`, `/admin/publications`, `/admin/surveillance`, `/admin/journal` renvoient le statut 404 et l'en-tête n'a pas d'entrée « Administration » ; en administrateur : demande d'accès créée par l'API, validée dans `/admin/comptes`, courriel contenant `/reinitialiser?jeton=` reçu par Mailpit (`http://127.0.0.1:8025/api/v1/messages`) ; une seconde refusée avec le motif « Organisation inconnue », courriel contenant ce motif ; le journal (`/admin/journal?action=compte_refuse`) montre « Compte refusé ».
  - `publication.spec.ts` (série ; `beforeAll` : `docker compose exec -T db pg_dump -U sahelpredict -Fc sahelpredict` vers `e2e/.tmp/sauvegarde.dump` ; `afterAll` : `pg_restore --clean --if-exists -U sahelpredict -d sahelpredict` depuis ce fichier, puis contrôle que `GET /api/v1/reunions` est identique à l'état d'avant ; P10) : fichier fabriqué (`--mois-en-plus 1`) déposé dans « Préparer une publication » ; les étapes défilent jusqu'à « Relecture par l'administrateur » ; le rapport de qualité et l'aperçu (120 lignes) sont visibles ; dans un contexte analyste, `GET /api/v1/reunions/2027-01` reste en 404 ou garde l'origine 2026-10 (brouillon invisible) ; retour administrateur : case cochée si présente, « Publier », confirmation ; l'analyste voit alors, sur `/?reunion=2027-01`, « Derniers prix publiés à la date de la publication : novembre 2026 », et `/suivi` montre le mois cible « novembre 2026 » ; une seconde préparation sans mois nouveau échoue avec le contrôle « Nouveau mois de données » bloquant.
  - `suivi.spec.ts` : `/suivi` en état vide affiche le message exact de la décision 5 et le lien vers `/methode#lot-final` ; bascule « à 4 mois » reflétée dans l'URL.
  - `accessibilite.spec.ts` : ajout de `/suivi`, `/admin`, `/admin/comptes`, `/admin/publications`, `/admin/surveillance`, `/admin/journal` (session administrateur pour ces cinq), en clair et en sombre, sans violation WCAG 2.2 A et AA.
  - `mobile-et-reseau.spec.ts` : à 360 × 740, `scrollWidth <= 360` sur `/suivi` et les cinq pages d'administration.
- [ ] **Step 2:** `npm run e2e` ; attendu : FAIL tant que la pile n'est pas reconstruite.
- [ ] **Step 3: Implémenter** : composition, Dockerfile, préparation e2e ; puis `SAHELPREDICT_COMMIT=$(git rev-parse --short HEAD) docker compose -f plateforme/docker-compose.yml up -d --build` (la pile est reconstruite à ce moment seulement) et `docker compose ... exec api python -m taches.initialiser` (applique la migration 0003) ; corriger ce que les tests révèlent.
- [ ] **Step 4:** `npm run e2e` deux fois de suite ; attendu : PASS, et base de démonstration identique avant et après (aucun prix de 2026-11 synthétique : `SELECT count(*) FROM prix WHERE mois = '2026-11'` vaut 0). Lighthouse mobile (méthode du lot 1, session ouverte, à travers Caddy) sur `/` et `/suivi` : performance ≥ 90, accessibilité ≥ 95 ; consigner les scores dans `plateforme/README.md`.
- [ ] **Step 5: Documentation** : `plateforme/README.md`, section « Lot 2 : administration et suivi » (préparer une publication par l'interface ou `python -m taches.preparer_publication [--fichier CHEMIN]`, dossier de travail et volume, niveaux des contrôles et case de prise de connaissance, publier et abandonner, un seul brouillon, purge mensuelle `python -m taches.purger`, page de suivi et règle « 3 mois consécutifs = 3 mois évalués, un mois sans publication archivée n'est pas compté », tableau de surveillance, journal d'audit, garde 404, sauvegarde et restauration du test qui publie, scores Lighthouse) ; `docs/journal_de_bord.md` : une ligne datée du jour de l'exécution (format des lignes existantes : date, A. A. ZOROM, « Plateforme web, lot 2 : publication mensuelle en étapes contrôlées, statut des publications, suivi de la fiabilité, tableau de surveillance, journal d'audit et administration des comptes ; code produit avec l'assistance d'une IA (Claude), relu et vérifié tâche par tâche avant intégration ; démonstration locale seulement », fichiers `plateforme/`, `plateforme/README.md`).
- [ ] **Step 6: Vérifications finales** : `cd plateforme/api && ~/.venvs/sahelpredict-plateforme/bin/python -m pytest -q` (tests lents compris) ; `cd plateforme/web && npm run test && npm run lint && npm run typecheck && npm run build` ; à la racine, `/home/abdazz/.venvs/sahelpredict/bin/python -m pytest tests` (13 tests) ; `git diff zorom/plateforme-lot-1 --stat -- src` ne montre que `src/variables.py` ; `grep -rlP "\x{2013}|\x{2014}" plateforme docs README.md --exclude-dir=node_modules --exclude-dir=.next` vide ; `ss -ltn` : 5434, 1025, 8025, 3000, 8000 sur 127.0.0.1 seulement ; `git status` sans `plateforme/donnees/travail/`, sauvegarde e2e, cookie, `.env` ni fichier de Claude Code.
- [ ] **Step 7: Commit** : `git -c user.name="Abdoul Aziz ZOROM" commit -m "Plateforme lot 2 : pile (dossier de travail, réseau relais), tests de bout en bout de l'administration et du suivi, accessibilité, documentation"`. Ne pas pousser sans l'accord de A. A. ZOROM.
