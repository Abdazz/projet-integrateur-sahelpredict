# Plateforme SahelPredict, lot 1 : plan de construction

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Construire le lot 1 de la plateforme (authentification avec validation des comptes, réunion du mois, carte, liste, fiche marché, sélection et note PDF/Excel, synthèse régionale, page Méthode, thèmes clair et sombre), en démonstration locale.

**Architecture:** Une API FastAPI (`plateforme/api`, paquet `sahelapi`) sur PostgreSQL importe `src/predire.py` sans le modifier ; des tâches en ligne de commande (`plateforme/taches`) chargent les prix, importent les prévisions archivées et calculent les publications, stockées en base. Une interface Next.js (`plateforme/web`) appelle l'API par un client typé généré depuis OpenAPI, à travers un relais `/api` sur la même origine (cookie de session HttpOnly). Docker Compose lance le tout en local.

**Tech Stack:** Python 3.12, FastAPI, SQLAlchemy 2, Alembic, psycopg 3, argon2-cffi, pydantic-settings, Jinja2 + WeasyPrint (PDF), openpyxl (Excel), pytest ; PostgreSQL 17 ; Mailpit (faux serveur de courriel) ; Next.js (App Router, TypeScript), Tailwind CSS, shadcn/ui, next-themes, MapLibre GL JS, Recharts, openapi-typescript + openapi-fetch, Vitest + Testing Library, Playwright + @axe-core/playwright.

**Spec:** `docs/superpowers/specs/2026-12-10-plateforme-web-design.md` (approuvée le 10/12/2026). Charte : `docs/identite/README.md`.

## Global Constraints

- Ne pas modifier la logique de `src/` ni `modeles/`. Le lot 1 n'a besoin d'aucune modification de `src/`.
- Ne jamais lancer `src/evaluation.py`, `src/evaluation_j6.py`, `entrainement.main()` ni `src/bilan_final.py` ; importer une fonction pure de `src/evaluation.py` est permis (son `main` est protégé par `if __name__ == "__main__"`).
- Le prototype J7 reste intact : `python -m pytest tests` à la racine du dépôt passe (13 tests) à la fin de chaque tâche qui touche des fichiers communs.
- Français partout (interface, messages d'erreur, documentation) ; noms de modèles en anglais (Gradient Boosting, Random Forest, Ridge) ; **aucun tiret cadratin (U+2014) ni demi-cadratin (U+2013)** dans les textes, le code et la documentation : contrôle `grep -rlP "\x{2013}|\x{2014}" plateforme docs` vide avant chaque commit.
- Couleurs (source : `docs/identite/README.md`) : marque indigo `#2E3A87` (sombre `#9AA6FF`) ; ocre `#D08A1E` (sombre `#F0B04A`), jamais en texte sur fond clair ; texte `#1B1F33` (sombre `#E7E9F3`) ; fond `#FFFFFF` (sombre `#12141D`). Échelle des données : baisse `#8A949B` ; stable (de -2 % à +2 %) `#C9CED2` (sombre `#4A5160`) ; hausse sans alerte `#EBCB8B` (sombre `#C9A766`) ; alerte `#A63A1E` (sombre `#E0745A`) ; toujours doublée de ▲ ▼ et du pourcentage. Pas de vert, de jaune ni d'orange vif pour les données.
- L'alerte s'affiche « risque de hausse », jamais « hausse ». Toute prévision affichée l'est avec son intervalle à 80 % et la valeur de l'autre méthode.
- Horizon : réunion au mois M pour programmer M + 1 ; h = (M + 1) - dernier mois publié ; h = 3 ou 4 : prévision ; h ≥ 5 : « données trop anciennes », aucune prévision.
- 13 anciennes régions (noms du fichier de prix : « Boucle Du Mouhoun », « Plateau-Central »...). Sahel non couvert, à mentionner sur la carte.
- Attribution des données partout où des prix sont affichés ou exportés : « Source : PAM, Burkina Faso - Food Prices (HDX), licence CC BY-IGO ».
- Démonstration locale seulement ; aucun hébergement, aucun envoi de courriel réel (Mailpit).
- Commits au nom de A. A. ZOROM sur la branche `plateforme/lot-1` (créée depuis `plateforme/cadrage`) ; jamais au nom de S. KINDO ou H. MAHAMAT ; pas de push sans accord.

## Review Focus

1. **Mois de réunion sans publication** (passé avant la première publication, ou futur) : l'API répond 404 « Aucune publication pour la réunion de AAAA-MM » si h ≤ 4, ou l'état « données trop anciennes » (200, aucune ligne) si h ≥ 5 ; jamais d'erreur 500. Test dans la tâche 8.
2. **Combinaison marché × céréale sans prévision** (l'archive du 03/12 a 351 lignes pour 360 combinaisons) : la ligne existe avec `prevision = null` et un motif lisible ; la liste, la carte, la fiche et les exports l'affichent « pas de prévision ». Tests dans les tâches 8 et 10.
3. **Courriel saisi avec majuscules ou espaces, ou demande d'accès en double** : normalisé (minuscules, sans espaces), une seule fiche de compte, même réponse 202 générique. Test dans la tâche 6.
4. **Compte désactivé alors qu'une session est ouverte** : toutes ses sessions sont supprimées, l'appel suivant reçoit 401. Test dans la tâche 5.
5. **Export d'une sélection vide** : PDF et Excel valides indiquant « Aucun marché sélectionné pour cette réunion », pas d'erreur. Test dans la tâche 10.

---

## Structure des fichiers

```
plateforme/
  README.md                      démarrage local, comptes, tâches
  docker-compose.yml             db (PostgreSQL 17), mailpit, api, web
  .env.exemple
  api/
    Dockerfile                   python:3.12-slim + bibliothèques de WeasyPrint ; contexte = racine du dépôt
    requirements.txt             -r ../../requirements-prototype.txt + dépendances de l'API, versions exactes
    pytest.ini                   pythonpath = . .. ../../src
    alembic.ini, migrations/     schéma versionné
    openapi.json                 contrat exporté (source du client TypeScript)
    sahelapi/
      config.py                  Reglages (pydantic-settings, préfixe SAHELPREDICT_)
      db.py                      moteur, session, Base
      modeles.py                 tables SQLAlchemy
      securite.py                hachage, sessions, contrôle d'origine, limitation des tentatives
      courriel.py                envoi SMTP
      confiance.py               bandeau de confiance (fonctions pures + lecture en base)
      affichage.py               lignes affichées (modèle ou référence), grille 40 × 3
      exports/pdf.py, exports/excel.py, exports/carte_svg.py, exports/gabarits/note.html
      routes/auth.py, routes/compte.py, routes/reunions.py, routes/marches.py, routes/selections.py,
      routes/exports.py, routes/meta.py
      schemas.py                 modèles pydantic d'entrée et de sortie
      contenu/methode.json       chiffres de la page Méthode (dont le lot final)
      app.py                     création de l'application, préfixe /api/v1
      openapi.py                 python -m sahelapi.openapi > openapi.json
    tests/
  taches/
    charger_donnees.py           marchés et prix depuis data/processed
    importer_archives.py         prévisions archivées des 24/11 et 03/12/2026
    publier.py                   publication calculée par src/predire.py
    calibrer_reference.py        intervalle et seuil de la naïve corrigée
    comptes.py                   lister, valider, refuser, désactiver, créer
    preparer_carte.py            contour simplifié du Burkina pour la carte
    initialiser.py               enchaîne les tâches pour une base neuve
  donnees/reference_calibration.json   produit par calibrer_reference.py (versionné)
  web/                           application Next.js (structure en tâche 12)
```

---

## Partie A : base de données, tâches et API

### Task 1: Socle de l'API et base de test

**Files:**
- Create: `plateforme/docker-compose.yml` (services `db` et `mailpit` seulement à ce stade), `plateforme/.env.exemple`
- Create: `plateforme/api/requirements.txt`, `plateforme/api/pytest.ini`, `plateforme/api/sahelapi/{__init__,config,db,app}.py`, `plateforme/api/sahelapi/routes/meta.py`
- Create: `plateforme/api/alembic.ini`, `plateforme/api/migrations/env.py`
- Test: `plateforme/api/tests/conftest.py`, `plateforme/api/tests/test_meta.py`

**Interfaces:**
- Produces: `Reglages` (champs `database_url: str`, `origine_web: str = "http://localhost:3000"`, `cookie_securise: bool = True`, `duree_session_heures: int = 168`, `smtp_hote: str = "localhost"`, `smtp_port: int = 1025`, `courriel_expediteur: str = "SahelPredict <ne-pas-repondre@sahelpredict.local>"`, `url_web: str = "http://localhost:3000"`, `racine_depot: Path` = racine du dépôt) ; `reglages() -> Reglages` (mis en cache) ; `db.Base`, `db.session() -> Iterator[Session]` (dépendance FastAPI) ; `app.creer_app() -> FastAPI` avec toutes les routes sous `/api/v1` ; fixtures `client` (TestClient), `bd` (Session) ; base de test vidée entre les tests.

- [ ] **Step 1: Créer la branche** : `git switch -c plateforme/lot-1 plateforme/cadrage`.
- [ ] **Step 2: Compose minimal** : `db` = `postgres:17-alpine` (utilisateur, mot de passe et base `sahelpredict`, port hôte `5433`, volume nommé, script d'initialisation qui crée aussi la base `sahelpredict_test`) ; `mailpit` = `axllent/mailpit` (ports 1025 et 8025). Lancer `docker compose -f plateforme/docker-compose.yml up -d db mailpit` ; attendu : les deux services `healthy`/`running`.
- [ ] **Step 3: Environnement Python** : `python3.12 -m venv ~/.venvs/sahelpredict-plateforme`, installer `-r requirements-prototype.txt` puis `sqlalchemy psycopg[binary] alembic argon2-cffi pydantic-settings jinja2 weasyprint openpyxl httpx pypdf pytest` ; inscrire dans `plateforme/api/requirements.txt` la ligne `-r ../../requirements-prototype.txt` suivie des versions exactes installées (`pip freeze`), dont `pypdf` et `pytest` sous un commentaire « tests ».
- [ ] **Step 4: Écrire le test qui échoue**

```python
def test_sante(client):
    r = client.get("/api/v1/sante")
    assert r.status_code == 200
    assert r.json() == {"statut": "ok", "base": "ok", "version_modele": "1.0"}
```

`conftest.py` : lit `SAHELPREDICT_DATABASE_URL_TEST` (par défaut `postgresql+psycopg://sahelpredict:sahelpredict@localhost:5433/sahelpredict_test`), l'impose à `Reglages` avant l'import de l'application, applique `alembic upgrade head` une fois par session de tests, et vide toutes les tables (`TRUNCATE ... RESTART IDENTITY CASCADE`) après chaque test.

- [ ] **Step 5:** `cd plateforme/api && pytest tests/test_meta.py -v` ; attendu : FAIL (module `sahelapi` absent).
- [ ] **Step 6: Implémenter** `config.py`, `db.py`, `app.py`, `routes/meta.py` (`GET /sante` exécute `SELECT 1` et lit `version` de `modeles/fiche_modele.json`), et `migrations/env.py` (cible `db.Base.metadata`, URL depuis `reglages()`).
- [ ] **Step 7:** `pytest tests/test_meta.py -v` ; attendu : PASS.
- [ ] **Step 8: Commit** : `git add plateforme && git commit -m "Plateforme : socle de l'API, base PostgreSQL et Mailpit en local"`.

### Task 2: Schéma de la base

**Files:**
- Create: `plateforme/api/sahelapi/modeles.py`, `plateforme/api/migrations/versions/0001_schema_initial.py`
- Test: `plateforme/api/tests/test_schema.py`

**Interfaces:**
- Consumes: `db.Base` (tâche 1).
- Produces (tables et colonnes, utilisées par toutes les tâches suivantes) :
  - `Compte` (`comptes`) : `id`, `courriel` (unique, minuscules), `nom`, `organisation`, `fonction`, `motif`, `hash_mdp`, `role` ∈ {`utilisateur`, `administrateur`}, `statut` ∈ {`en_attente`, `actif`, `refuse`, `desactive`}, `theme` ∈ {`systeme`, `clair`, `sombre`} (défaut `systeme`), `cree_le`, `valide_le`, `suppression_demandee_le` (nullable).
  - `SessionCompte` (`sessions`) : `id`, `compte_id` (cascade), `empreinte_jeton` (unique, SHA-256 hexadécimal), `cree_le`, `expire_le`.
  - `JetonReinitialisation` (`jetons_reinitialisation`) : `id`, `compte_id`, `empreinte` (unique), `expire_le`, `utilise_le` (nullable).
  - `Tentative` (`tentatives`) : `id`, `type` ∈ {`connexion`, `demande_acces`, `mot_de_passe_oublie`}, `courriel` (nullable), `ip`, `reussie`, `le`.
  - `Marche` (`marches`) : `market_id` (clé), `nom`, `region`, `latitude`, `longitude`.
  - `Prix` (`prix`) : clé (`market_id`, `cereale`, `mois` texte AAAA-MM), `prix_brut`, `prix` (nullable), `fige`, `suspect`, `interpole`, `charge_le`.
  - `Publication` (`publications`) : `id`, `publiee_le`, `source` ∈ {`archive`, `calcul`}, `methode` ∈ {`modele`, `naive`}, `mois_origine`, `version_modele` (nullable), `commit` (nullable), `empreinte_modele` (nullable), `empreinte_donnees` (nullable), `fichier_source` (nullable).
  - `Prevision` (`previsions`) : clé (`publication_id`, `market_id`, `cereale`, `horizon`), `mois_cible`, `dernier_prix`, `prevision`, `borne_basse` (nullable), `borne_haute` (nullable), `variation_prevue` (nullable), `alerte` (nullable), `naive_corrigee` (nullable), `naive`.
  - `Selection` (`selections`) : `id`, `compte_id` (cascade), `mois_reunion`, `market_id`, `cereale`, `note` (≤ 500 caractères, défaut vide), `ajoutee_le` ; unique (`compte_id`, `mois_reunion`, `market_id`, `cereale`).

- [ ] **Step 1: Écrire les tests qui échouent** : `test_tables_creees` (les 9 tables existent après `upgrade head`) ; `test_courriel_unique` (deux `Compte` de même courriel lèvent `IntegrityError`) ; `test_selection_unique` (idem pour deux sélections identiques) ; `test_cereale_controlee` (`Prix` avec `cereale="riz"` lève `IntegrityError` : contrainte CHECK `cereale IN ('mil','sorgho','mais')`, même contrainte sur `previsions` et `selections`).
- [ ] **Step 2:** `pytest tests/test_schema.py -v` ; attendu : FAIL.
- [ ] **Step 3: Implémenter** `modeles.py` et la migration `0001` (écrite à la main ou par `alembic revision --autogenerate`, relue), avec les contraintes CHECK des ensembles ci-dessus et les index sur `previsions(publication_id)`, `prix(market_id, cereale)`, `sessions(compte_id)`.
- [ ] **Step 4:** `pytest tests -v` ; attendu : PASS.
- [ ] **Step 5: Commit** : `git commit -am "Plateforme : schéma de la base (comptes, sessions, prix, publications, prévisions, sélections)"` (ajouter les nouveaux fichiers).

### Task 3: Chargement des marchés, des prix et des archives

**Files:**
- Create: `plateforme/taches/__init__.py`, `plateforme/taches/charger_donnees.py`, `plateforme/taches/importer_archives.py`
- Test: `plateforme/api/tests/test_taches_donnees.py`

**Interfaces:**
- Consumes: `modeles.Marche`, `Prix`, `Publication`, `Prevision`.
- Produces: `charger_donnees.charger(bd: Session) -> dict[str, int]` (renvoie `{"marches": n, "prix": n}`) ; `importer_archives.importer(bd: Session) -> list[int]` (identifiants des publications créées) ; les deux idempotentes ; chacune exécutable par `python -m taches.<nom>`.

Sources : marchés et coordonnées par `predire.marches()` joint à `data/processed/marches_retenus.csv` (latitude, longitude) ; prix depuis `data/processed/prix_cereales_mensuels.csv` (colonnes `mois, market_id, cereale, prix_brut, fige, prix, suspect, interpole`). Archives : `reports/previsions_prospectives/previsions_j7_h3_2026-11_a_2027-01.csv` (méthode `modele`, `version_modele` de la colonne, `publiee_le` = `date_enregistrement` à 12 h 00, heure de Ouagadougou, une publication par `mois_origine`, champs repris tels quels, `variation_prevue` en fraction) et `reports/previsions_prospectives/previsions_h3_2026-11_a_2027-01.csv` (méthode `naive`, `prevision = prevision_naive`, `naive = prix_origine`, marché retrouvé par son nom, sans tenir compte de la casse, dans `marches`). `fichier_source` = chemin relatif du CSV. Une publication déjà présente (même `fichier_source` et `mois_origine`) n'est pas recréée.

- [ ] **Step 1: Écrire les tests qui échouent**

```python
def test_charger(bd):
    n = charger_donnees.charger(bd)
    assert n["marches"] == 40
    assert n["prix"] == nombre_de_lignes("data/processed/prix_cereales_mensuels.csv")
    assert charger_donnees.charger(bd) == n            # idempotent, aucune ligne en double

def test_importer_archives(bd):
    charger_donnees.charger(bd)
    ids = importer_archives.importer(bd)
    pubs = bd.query(Publication).all()
    assert sorted((p.methode, p.mois_origine) for p in pubs) == sorted(
        [(m, o) for m in ("modele", "naive") for o in ("2026-08", "2026-09", "2026-10")])
    assert bd.query(Prevision).join(Publication).filter(Publication.methode == "modele").count() == 351
    assert bd.query(Prevision).join(Publication).filter(Publication.methode == "naive").count() == 360
    assert importer_archives.importer(bd) == []        # idempotent
```

`nombre_de_lignes` est une aide du test (lignes du CSV hors en-tête). Si un nom de marché de l'archive naïve ne se retrouve pas, la tâche lève `ValueError` en le nommant (pas d'import partiel).

- [ ] **Step 2:** `pytest tests/test_taches_donnees.py -v` ; attendu : FAIL.
- [ ] **Step 3: Implémenter** `charger(bd)` (insertion ou mise à jour sur la clé ; `charge_le` = maintenant pour les lignes nouvelles ou dont le prix change, inchangé sinon) et `importer(bd)`.
- [ ] **Step 4:** `pytest tests -v` ; attendu : PASS.
- [ ] **Step 5: Commit** : `git commit -m "Plateforme : tâches de chargement des prix et d'import des prévisions archivées"`.

### Task 4: Publication calculée et calibration de la référence

**Files:**
- Create: `plateforme/taches/publier.py`, `plateforme/taches/calibrer_reference.py`, `plateforme/donnees/reference_calibration.json` (produit par la tâche, versionné)
- Test: `plateforme/api/tests/test_taches_publication.py`

**Interfaces:**
- Consumes: `src/predire.py` : `tableau(h=..., mois_origine=...)`, `dernier_mois_publie()`, `modele(h)`, `fiche()`, `EntreeInvalide` ; `src/evaluation.py` : `choisir_seuil(variation_prevue, evt, rappel_min=0.5)`, `evenement(d)`.
- Produces: `publier.publier(bd: Session, mois_origine: str | None = None) -> int` (identifiant de la publication ; une seule publication `source="calcul"`, `methode="modele"`, avec les lignes h = 3 **et** h = 4 de l'origine) ; `calibrer_reference.calibrer() -> dict` et le fichier JSON `{"h3": {"seuil": float, "quantiles": {"mil": [q10, q90], "sorgho": [...], "mais": [...]}}, "h4": {...}, "source": [...], "calcule_le": "AAAA-MM-JJ"}` ; `calibrer_reference.lire() -> dict` (lecture du JSON versionné, utilisée par l'API).

`publier` : origine par défaut `predire.dernier_mois_publie()` ; refuse une origine postérieure (`EntreeInvalide` relayée) ; `commit` = `git rev-parse --short HEAD` ; `empreinte_modele` = SHA-256 de `modeles/modele_h3.joblib` ; `empreinte_donnees` = SHA-256 de `data/processed/prix_cereales_mensuels.csv` ; `version_modele` = `fiche()["version"]` ; `variation_prevue` en fraction, valeurs non arrondies.

`calibrer_reference` : lit `reports/amelioration/predictions_validation_j6_h3.csv` et `_h4.csv` (lignes où `naive_corrigee_saison` et `prix_cible` sont renseignés) ; quantiles 10 % et 90 % de `log(prix_cible / naive_corrigee_saison)` par céréale ; seuil = `choisir_seuil(naive_corrigee_saison / p0 - 1, evenement(d))[0]`. Aucun script d'évaluation n'est lancé.

- [ ] **Step 1: Écrire les tests qui échouent**

```python
def test_publier_reprend_predire(bd):
    charger_donnees.charger(bd)
    pid = publier.publier(bd, "2026-10")
    attendu = predire.tableau(h=3, mois_origine="2026-10")
    lignes = bd.query(Prevision).filter_by(publication_id=pid, horizon=3).all()
    assert len(lignes) == len(attendu)
    l = next(x for x in lignes if (x.market_id, x.cereale) == (int(attendu.market_id[0]), attendu.cereale[0]))
    assert l.prevision == pytest.approx(float(attendu.prevision[0]))
    assert bd.query(Prevision).filter_by(publication_id=pid, horizon=4).count() > 0

def test_publier_refuse_origine_future(bd):
    with pytest.raises(predire.EntreeInvalide):
        publier.publier(bd, "2099-01")

def test_calibration():
    c = calibrer_reference.calibrer()
    for h in ("h3", "h4"):
        assert -0.05 <= c[h]["seuil"] <= 0.30
        for cer in ("mil", "sorgho", "mais"):
            q10, q90 = c[h]["quantiles"][cer]
            assert q10 < 0 < q90
    assert calibrer_reference.lire()["h3"]["seuil"] == c["h3"]["seuil"]   # fichier versionné à jour
```

- [ ] **Step 2:** `pytest tests/test_taches_publication.py -v` ; attendu : FAIL.
- [ ] **Step 3: Implémenter** `publier.py` et `calibrer_reference.py` ; lancer `python -m taches.calibrer_reference` pour écrire `plateforme/donnees/reference_calibration.json`.
- [ ] **Step 4:** `pytest tests -v` puis, à la racine, `python -m pytest tests` (13 tests du prototype) ; attendu : PASS.
- [ ] **Step 5: Commit** : `git commit -m "Plateforme : publication calculée par le modèle et calibration de la référence"`.

### Task 5: Sessions, connexion et gestion des comptes en ligne de commande

**Files:**
- Create: `plateforme/api/sahelapi/securite.py`, `plateforme/api/sahelapi/schemas.py` (début), `plateforme/api/sahelapi/routes/auth.py` (connexion, déconnexions), `plateforme/api/sahelapi/routes/compte.py` (`GET /moi`), `plateforme/taches/comptes.py`
- Test: `plateforme/api/tests/test_connexion.py`, `plateforme/api/tests/test_comptes_cli.py`

**Interfaces:**
- Produces:
  - `securite.hacher(mdp: str) -> str`, `securite.verifier(hash_: str, mdp: str) -> bool` (Argon2id, paramètres par défaut d'argon2-cffi) ; `securite.normaliser_courriel(c: str) -> str` (`strip().lower()`).
  - `securite.ouvrir_session(bd, compte) -> str` (jeton clair, `secrets.token_urlsafe(32)` ; seule l'empreinte SHA-256 est stockée ; expiration `duree_session_heures`).
  - Dépendances FastAPI : `compte_courant` (cookie `sp_session` → `Compte` actif, sinon 401 « Session absente ou expirée ») ; `administrateur` (403 sinon) ; `origine_controlee` (pour POST, PUT, PATCH, DELETE : en-tête `Origin` égal à `origine_web`, sinon 403 « Origine refusée »).
  - `securite.limiter(bd, type, ip, courriel=None)` : 429 « Trop de tentatives, réessayez dans 15 minutes. » au-delà de 5 échecs par courriel ou 30 par adresse IP en 15 minutes (connexion), 5 demandes par IP et par heure (demande d'accès, mot de passe oublié).
  - Routes : `POST /auth/connexion` {`courriel`, `mot_de_passe`} → 200 `CompteSortie` et cookie `sp_session` (HttpOnly, SameSite=Lax, Secure selon `cookie_securise`, chemin `/`) ; 401 « Courriel ou mot de passe incorrect. » (même message que le compte existe ou non) ; 403 « Votre demande d'accès est en cours d'examen. » (`en_attente`, mot de passe juste) ; 403 « Ce compte n'est pas actif. » (`refuse`, `desactive`). `POST /auth/deconnexion` (204, efface le cookie) ; `POST /auth/deconnexion-partout` (204, supprime toutes les sessions du compte) ; `GET /moi` → `CompteSortie` {`courriel`, `nom`, `organisation`, `fonction`, `role`, `theme`}.
  - CLI `python -m taches.comptes` : `lister [--statut en_attente]`, `valider COURRIEL`, `refuser COURRIEL`, `desactiver COURRIEL` (supprime ses sessions), `creer COURRIEL --nom ... --organisation ... --fonction ... --mot-de-passe ... [--admin]` (compte actif). Mot de passe : 12 caractères au moins.

- [ ] **Step 1: Écrire les tests qui échouent** : `test_connexion_ok_pose_cookie_httponly` ; `test_mauvais_mot_de_passe_message_generique` (même code et même message pour un courriel inconnu) ; `test_compte_en_attente_refuse` ; `test_moi_sans_session_401` ; `test_deconnexion_partout` (deux sessions ouvertes, toutes invalides après l'appel) ; `test_limitation` (6e échec sur le même courriel → 429) ; `test_origine_refusee` (POST `/auth/deconnexion` avec `Origin: https://exemple.org` → 403) ; et pour le Review Focus n° 4 :

```python
def test_desactivation_ferme_les_sessions(client, bd):
    creer_compte_actif(bd, "ana@ong.org")
    connecter(client, "ana@ong.org")
    assert client.get("/api/v1/moi").status_code == 200
    comptes.desactiver(bd, "ana@ong.org")
    assert client.get("/api/v1/moi").status_code == 401
```

`creer_compte_actif` et `connecter` sont des aides du `conftest.py` (le client de test envoie `Origin: http://localhost:3000` par défaut).

- [ ] **Step 2:** `pytest tests/test_connexion.py tests/test_comptes_cli.py -v` ; attendu : FAIL.
- [ ] **Step 3: Implémenter** `securite.py`, les routes, les schémas et `taches/comptes.py` (fonctions `lister`, `valider`, `refuser`, `desactiver`, `creer` appelables en Python, plus l'interface `argparse`).
- [ ] **Step 4:** `pytest tests -v` ; attendu : PASS.
- [ ] **Step 5: Commit** : `git commit -m "Plateforme : connexion, sessions sécurisées et gestion des comptes en ligne de commande"`.

### Task 6: Demande d'accès, mot de passe oublié et « Mon compte »

**Files:**
- Create: `plateforme/api/sahelapi/courriel.py`
- Modify: `plateforme/api/sahelapi/routes/auth.py`, `routes/compte.py`, `schemas.py`, `plateforme/taches/comptes.py` (courriel envoyé à la validation et au refus)
- Test: `plateforme/api/tests/test_demande_acces.py`, `plateforme/api/tests/test_compte.py`

**Interfaces:**
- Consumes: `securite.*` (tâche 5).
- Produces:
  - `courriel.envoyer(destinataire: str, sujet: str, texte: str) -> None` (SMTP vers `smtp_hote:smtp_port`).
  - `POST /auth/demande-acces` {`nom`, `organisation`, `fonction`, `courriel`, `motif`, `mot_de_passe`} → 202 {`message`: « Votre demande a été enregistrée. Vous recevrez un courriel après son examen. »} ; crée un compte `en_attente` ; si le courriel existe déjà, même réponse, rien n'est créé ; 422 si mot de passe de moins de 12 caractères ou champ vide.
  - `POST /auth/mot-de-passe-oublie` {`courriel`} → 202 (toujours le même message) ; si le compte est actif : jeton valable 1 heure, courriel contenant `{url_web}/reinitialiser?jeton=...`.
  - `POST /auth/reinitialiser` {`jeton`, `mot_de_passe`} → 204 ; jeton à usage unique ; supprime toutes les sessions du compte ; 400 « Lien invalide ou expiré. ».
  - `PATCH /moi` {`nom`?, `organisation`?, `fonction`?, `theme`?} → `CompteSortie` ; `POST /moi/mot-de-passe` {`actuel`, `nouveau`} → 204 (400 si `actuel` faux ; les autres sessions sont fermées) ; `POST /moi/demande-suppression` → 204 (renseigne `suppression_demandee_le`).
  - Courriels envoyés par `taches.comptes.valider` (« Votre accès à SahelPredict est ouvert ») et `refuser`.

- [ ] **Step 1: Écrire les tests qui échouent** : `test_demande_cree_compte_en_attente` ; `test_reinitialisation_complete` (lit le courriel reçu par Mailpit via son API `GET http://localhost:8025/api/v1/messages`, extrait le jeton, réinitialise, se connecte avec le nouveau mot de passe ; le jeton réutilisé → 400) ; `test_patch_theme` ; `test_changement_mot_de_passe_ferme_autres_sessions` ; et pour le Review Focus n° 3 :

```python
def test_courriel_normalise_et_doublon(client, bd):
    corps = {"nom": "Ana", "organisation": "ONG", "fonction": "Analyste", "motif": "Programmation",
             "courriel": "  Ana@ONG.org ", "mot_de_passe": "un-mot-de-passe-long"}
    r1 = client.post("/api/v1/auth/demande-acces", json=corps)
    r2 = client.post("/api/v1/auth/demande-acces", json={**corps, "courriel": "ana@ong.org"})
    assert r1.status_code == r2.status_code == 202 and r1.json() == r2.json()
    assert bd.query(Compte).filter_by(courriel="ana@ong.org").count() == 1
```

- [ ] **Step 2:** `pytest tests/test_demande_acces.py tests/test_compte.py -v` ; attendu : FAIL.
- [ ] **Step 3: Implémenter.**
- [ ] **Step 4:** `pytest tests -v` ; attendu : PASS.
- [ ] **Step 5: Commit** : `git commit -m "Plateforme : demande d'accès, réinitialisation du mot de passe et page Mon compte (API)"`.

### Task 7: Bandeau de confiance

**Files:**
- Create: `plateforme/api/sahelapi/confiance.py`
- Test: `plateforme/api/tests/test_confiance.py`

**Interfaces:**
- Consumes: `Publication`, `Prevision`, `Prix`.
- Produces:
  - `EtatConfiance` (dataclass) : `etat` ∈ {`modele`, `reference`, `suivi_insuffisant`, `donnees_trop_anciennes`}, `grandeur` ∈ {`modele`, `reference`, `aucune`}, `message: str`, `sous_surveillance: bool`, `erreur_modele_3m: float | None`, `erreur_reference_3m: float | None`, `mois_de_suivi: int`.
  - `etat_depuis_avantages(avantages: list[float]) -> EtatConfiance` (fonction pure ; avantages chronologiques, avantage = MAE modèle - MAE naïve corrigée, à 3 mois).
  - `avantages_mensuels(bd) -> list[tuple[str, float, float, float]]` (mois cible, avantage, MAE modèle, MAE référence) : pour chaque mois cible t dont des prix existent dans `prix`, on prend la dernière publication `methode="modele"` à h = 3 dont `publiee_le` précède le plus ancien `charge_le` des prix de t ; MAE sur les couples (marché, céréale) ayant prévision et prix réalisé.
  - `etat_reunion(bd, horizon: int | None) -> EtatConfiance` (horizon ≥ 5 ou `None` → `donnees_trop_anciennes`, grandeur `aucune`).

Règles (spec, section 7) : moins de 3 mois de suivi → `suivi_insuffisant`, grandeur `modele`. Sinon, machine à états en partant de `modele` : 3 avantages positifs consécutifs → `reference` ; depuis `reference`, 3 avantages négatifs consécutifs → `modele`. En état `modele`, `sous_surveillance` = le dernier ou les deux derniers avantages sont positifs. Messages exacts :
- `suivi_insuffisant` : « Fiabilité récente en cours de mesure. Au premier contrôle (octobre 2026), le modèle a fait légèrement moins bien que la référence : voir la page Méthode. »
- `modele` : « Prévisions du modèle SahelPredict. Erreur moyenne sur les 3 derniers mois : {X} FCFA/kg (référence : {Y}). » suivi, si `sous_surveillance`, de « Modèle sous surveillance. » (nombres au format français, une décimale).
- `reference` : « Le modèle fait moins bien que la règle de référence depuis 3 mois : la plateforme affiche la référence. »
- `donnees_trop_anciennes` : « Les derniers prix publiés datent de trop longtemps : aucune prévision n'est affichée. »

- [ ] **Step 1: Écrire les tests qui échouent**

```python
@pytest.mark.parametrize("avantages, etat, surveillance", [
    ([], "suivi_insuffisant", False),
    ([1.0, 2.0], "suivi_insuffisant", False),
    ([-1.0, -2.0, -0.5], "modele", False),
    ([-1.0, -2.0, 0.5], "modele", True),
    ([0.2, 0.3, 0.1], "reference", False),
    ([0.2, 0.3, 0.1, -1.0, -1.0], "reference", False),
    ([0.2, 0.3, 0.1, -1.0, -1.0, -1.0], "modele", False),
])
def test_machine_a_etats(avantages, etat, surveillance):
    e = etat_depuis_avantages(avantages)
    assert (e.etat, e.sous_surveillance) == (etat, surveillance)

def test_etat_initial_avec_les_archives(bd):
    charger_donnees.charger(bd); importer_archives.importer(bd)
    e = etat_reunion(bd, horizon=3)
    assert e.etat == "suivi_insuffisant" and e.grandeur == "modele" and e.mois_de_suivi == 0

def test_mois_de_suivi_compte_les_prix_arrives_apres(bd):
    ...  # insère des prix 2026-11 avec charge_le postérieur au 03/12/2026 : avantages_mensuels renvoie 1 mois ;
         # avec charge_le antérieur à la publication, 0 mois
```

Le troisième test est écrit en entier par l'implémenteur selon le commentaire (deux sous-cas, mêmes données).

- [ ] **Step 2:** `pytest tests/test_confiance.py -v` ; attendu : FAIL.
- [ ] **Step 3: Implémenter** `confiance.py`.
- [ ] **Step 4:** `pytest tests -v` ; attendu : PASS.
- [ ] **Step 5: Commit** : `git commit -m "Plateforme : bandeau de confiance (états, suivi mensuel, messages)"`.

### Task 8: Réunions, prévisions affichées et synthèse régionale

**Files:**
- Create: `plateforme/api/sahelapi/affichage.py`, `plateforme/api/sahelapi/routes/reunions.py`
- Modify: `schemas.py`
- Test: `plateforme/api/tests/test_reunions.py`

**Interfaces:**
- Consumes: `confiance.etat_reunion`, `calibrer_reference.lire()`, tables `Publication`, `Prevision`, `Prix`, `Marche`, `Selection`.
- Produces:
  - `affichage.mois_reunion_courant() -> str` (mois du jour, AAAA-MM) ; `affichage.horizon(mois_reunion, dernier_mois_publie) -> int` (même règle que `predire.horizon_reunion`, sans exception) ; `affichage.dernier_mois_publie(bd) -> str` (plus grand `mois` de `prix` ayant un prix non nul).
  - `affichage.lignes(bd, mois_reunion: str, compte_id: int | None) -> list[LignePrevision]` : grille complète 40 marchés × 3 céréales pour la dernière publication `methode="modele"` (plus grand `publiee_le`) dont une ligne vise `mois_cible = M + 1` ; en état `reference`, `prevision` = naïve corrigée, bornes = naïve corrigée × exp(q10, q90) de la calibration, `alerte` = variation de la naïve corrigée > seuil de la calibration, `reference` = prévision du modèle ; sinon `reference` = naïve corrigée.
  - `LignePrevision` : `market_id`, `marche`, `region`, `cereale`, `mois_origine`, `mois_cible`, `horizon`, `dernier_prix`, `prevision` (null si absente), `borne_basse`, `borne_haute`, `variation_pct` (une décimale), `alerte`, `reference`, `libelle_reference` (« naïve corrigée » ou « modèle »), `motif_absence` (null, ou « Pas de prix récent : aucune prévision pour ce marché et cette céréale. »), `qualite` {`figees_24m`, `manquants_24m`, `suspects_24m`}, `selectionnee`.
  - `GET /reunions` → liste `ReunionDisponible` {`mois_reunion`, `mois_cible`, `mois_origine`, `horizon`} des mois ayant une publication modèle, du plus récent au plus ancien.
  - `GET /reunions/{mois_reunion}` → `Reunion` {`mois_reunion`, `mois_cible`, `mois_origine`, `dernier_mois_publie`, `horizon`, `etat` (EtatConfiance), `chiffres` {`alertes`, `marches_suivis`, `variation_moyenne_pct` {mil, sorgho, mais}}, `lignes`} ; 422 si le mois est mal écrit ; Review Focus n° 1 : h ≥ 5 → 200, état `donnees_trop_anciennes`, `lignes = []` ; aucune publication et h ≤ 4 → 404 « Aucune publication pour la réunion de {mois} ».
  - `GET /regions/synthese?mois_reunion=` → liste {`region`, `cereale`, `alertes`, `variation_moyenne_pct`, `marches_en_alerte`: list[str]}, triée par région puis céréale.
  - Toutes ces routes exigent `compte_courant`.

- [ ] **Step 1: Écrire les tests qui échouent** (base préparée par `charger` + `importer` dans une fixture `base_archives`)

```python
def test_reunion_de_decembre(client_connecte, base_archives):
    r = client_connecte.get("/api/v1/reunions/2026-12").json()
    assert (r["mois_cible"], r["mois_origine"], r["horizon"]) == ("2027-01", "2026-10", 3)
    assert r["etat"]["etat"] == "suivi_insuffisant"
    assert len(r["lignes"]) == 120
    archive = lire_csv_archive_j7(mois_origine="2026-10")
    assert r["chiffres"]["alertes"] == int(archive["alerte"].sum())

def test_combinaison_sans_prevision(client_connecte, base_archives):          # Review Focus n° 2
    lignes = client_connecte.get("/api/v1/reunions/2026-12").json()["lignes"]
    absentes = [l for l in lignes if l["prevision"] is None]
    assert len(absentes) == 120 - len(lire_csv_archive_j7(mois_origine="2026-10"))
    assert all(l["motif_absence"] for l in absentes)

def test_mois_sans_publication(client_connecte, base_archives):               # Review Focus n° 1
    assert client_connecte.get("/api/v1/reunions/2026-06").status_code == 404
    r = client_connecte.get("/api/v1/reunions/2027-06")
    assert r.status_code == 200 and r.json()["etat"]["etat"] == "donnees_trop_anciennes" and r.json()["lignes"] == []
    assert client_connecte.get("/api/v1/reunions/2026-13").status_code == 422

def test_mode_reference(client_connecte, base_archives, monkeypatch):
    ...  # force etat_reunion à "reference" : prevision == naive_corrigee de l'archive, reference == prévision du modèle

def test_synthese(client_connecte, base_archives): ...  # 12 régions × 3 céréales au plus ; somme des alertes == chiffres.alertes
def test_reunions_exigent_une_session(client, base_archives): ...  # 401
```

- [ ] **Step 2:** `pytest tests/test_reunions.py -v` ; attendu : FAIL.
- [ ] **Step 3: Implémenter** `affichage.py`, `routes/reunions.py` et les schémas.
- [ ] **Step 4:** `pytest tests -v` ; attendu : PASS.
- [ ] **Step 5: Commit** : `git commit -m "Plateforme : API de la réunion du mois, grille des prévisions et synthèse régionale"`.

### Task 9: Marchés, séries et fiche

**Files:**
- Create: `plateforme/api/sahelapi/routes/marches.py`
- Modify: `schemas.py`
- Test: `plateforme/api/tests/test_marches.py`

**Interfaces:**
- Consumes: `affichage.lignes`, tables `Marche`, `Prix`, `Prevision`, `Publication`.
- Produces:
  - `GET /marches` → liste {`market_id`, `nom`, `region`, `latitude`, `longitude`} (40).
  - `GET /marches/{market_id}?mois_reunion=` → `FicheMarche` {`market_id`, `nom`, `region`, `latitude`, `longitude`, `voisins`: 3 marchés les plus proches (distance de haversine, km, une décimale) avec leurs `lignes` du mois, `lignes`: les 3 céréales du mois (horizon de la réunion), `apercu_mois_suivant`: lignes h = 4 de la même publication visant M + 2 si elles existent, sinon `[]`, `qualite` par céréale} ; 404 « Marché inconnu ou non couvert » si absent (Dori compris).
  - `GET /marches/{market_id}/series?cereale=` → liste {`mois`, `prix` (null si manquant), `fige`, `suspect`} de 2015-01 au dernier mois chargé.
  - `GET /marches/{market_id}/previsions-passees?cereale=` → liste {`mois_cible`, `publiee_le`, `prevision`, `realise`, `erreur`} pour les prévisions modèle dont le prix réalisé existe (vide au 10/12/2026).

- [ ] **Step 1: Écrire les tests qui échouent** : `test_quarante_marches` ; `test_fiche_boromo` (3 voisins triés par distance, aucun n'est Boromo ; `lignes` de longueur 3) ; `test_dori_absent` (404) ; `test_serie_complete` (premier mois `2015-01`, dernier = dernier mois chargé, longueur = nombre de mois entre les deux) ; `test_previsions_passees_vide` ; `test_apercu_mois_suivant` (après `publier(bd, "2026-10")`, la fiche de la réunion 2026-12 a un aperçu visant 2027-02).
- [ ] **Step 2:** `pytest tests/test_marches.py -v` ; attendu : FAIL.
- [ ] **Step 3: Implémenter.**
- [ ] **Step 4:** `pytest tests -v` ; attendu : PASS.
- [ ] **Step 5: Commit** : `git commit -m "Plateforme : API des marchés (fiche, voisins, séries, prévisions passées)"`.

### Task 10: Sélection et exports PDF et Excel

**Files:**
- Create: `plateforme/api/sahelapi/routes/selections.py`, `routes/exports.py`, `exports/pdf.py`, `exports/excel.py`, `exports/carte_svg.py`, `exports/gabarits/note.html`, `exports/polices/` (Noto Sans Regular et Bold, licence OFL, copiés de `/usr/share/fonts/truetype/noto/` avec leur licence)
- Test: `plateforme/api/tests/test_selections.py`, `plateforme/api/tests/test_exports.py`

**Interfaces:**
- Consumes: `affichage.lignes`, `confiance.etat_reunion`, `Selection`.
- Produces:
  - `GET /selections` → [{`mois_reunion`, `nombre`}] ; `GET /selections/{mois_reunion}` → [{`market_id`, `marche`, `region`, `cereale`, `note`, `ajoutee_le`}] ; `PUT /selections/{mois_reunion}/{market_id}/{cereale}` {`note`: str ≤ 500} → 200 (création ou mise à jour) ; `DELETE` même chemin → 204 ; 404 marché inconnu, 422 céréale ou mois invalide.
  - `carte_svg.dessiner(lignes: list[LignePrevision], contour: dict) -> str` : SVG 600 × 520, projection équirectangulaire corrigée de cos(12°), contour du Burkina, un cercle par marché coloré par l'échelle des données (couleurs du mode clair), anneau pour les alertes.
  - `pdf.note_reunion(bd, compte, mois_reunion) -> bytes` (gabarit `note.html` rendu par Jinja2 puis WeasyPrint, A4, Noto Sans) : en-tête avec logo et « Note de réunion », mois de la réunion, mois programmé, horizon, texte du bandeau, carte, tableau des marchés sélectionnés (marché, région, céréale, dernier prix, prévision, intervalle à 80 %, variation avec ▲ ▼, risque de hausse, référence, note), avertissement « Aide à la décision : ne remplace ni l'avis de l'analyste ni les enquêtes de terrain. », source et licence PAM, date d'édition.
  - `excel.selection(...) -> bytes` et `excel.liste(...) -> bytes` (openpyxl) : en-têtes en français, nombres en cellules numériques, dernière ligne d'attribution PAM.
  - `GET /exports/{mois_reunion}/note.pdf`, `/selection.xlsx`, `/liste.xlsx` (types MIME `application/pdf` et `application/vnd.openxmlformats-officedocument.spreadsheetml.sheet`, `Content-Disposition` avec un nom `SahelPredict_<type>_<mois>.<ext>`).
  - Le contour vient de `plateforme/web/public/carte/burkina.geojson` (tâche 15) ; jusqu'à cette tâche, un contour rectangulaire de repli est accepté par `carte_svg.dessiner` (et testé).

- [ ] **Step 1: Écrire les tests qui échouent** : `test_ajout_modification_suppression` ; `test_note_limitee_a_500` (422) ; `test_selection_personnelle` (un autre compte ne voit pas la sélection) ; `test_pdf_contenu` (début `%PDF`, texte extrait par `pypdf` contenant « Note de réunion », « Boromo » quand Boromo est sélectionné, « risque de hausse » si une ligne sélectionnée est en alerte, et « CC BY-IGO ») ; `test_excel_liste` (120 lignes de données, en-tête « Marché », dernière ligne commençant par « Source : PAM ») ; et pour le Review Focus n° 5 :

```python
def test_exports_selection_vide(client_connecte, base_archives):
    pdf = client_connecte.get("/api/v1/exports/2026-12/note.pdf")
    assert pdf.status_code == 200 and "Aucun marché sélectionné pour cette réunion" in texte_pdf(pdf.content)
    xlsx = client_connecte.get("/api/v1/exports/2026-12/selection.xlsx")
    assert xlsx.status_code == 200 and "Aucun marché sélectionné pour cette réunion" in cellules(xlsx.content)
```

Un test vérifie aussi que la ligne « pas de prévision » (Review Focus n° 2) s'écrit « pas de prévision » dans le PDF et l'Excel quand elle est sélectionnée.

- [ ] **Step 2:** `pytest tests/test_selections.py tests/test_exports.py -v` ; attendu : FAIL.
- [ ] **Step 3: Implémenter.**
- [ ] **Step 4:** `pytest tests -v` ; ouvrir un PDF produit et le relire visuellement (mise en page, accents, ▲ ▼) ; attendu : PASS et rendu propre.
- [ ] **Step 5: Commit** : `git commit -m "Plateforme : sélection du mois, note de réunion PDF et exports Excel"`.

### Task 11 (fin de la partie A): Contrat OpenAPI, page Méthode, image Docker de l'API

**Files:**
- Create: `plateforme/api/sahelapi/openapi.py`, `plateforme/api/openapi.json`, `plateforme/api/sahelapi/contenu/methode.json`, `plateforme/api/Dockerfile`, `plateforme/taches/initialiser.py`
- Modify: `plateforme/api/sahelapi/routes/meta.py` (`GET /methode`), `plateforme/docker-compose.yml` (service `api`)
- Test: `plateforme/api/tests/test_contrat.py`

**Interfaces:**
- Produces: `GET /methode` (avec session) → contenu de `methode.json` enrichi de `fiche_modele.json` (version, date d'entraînement, performances de test, seuils, intervalle) ; `methode.json` contient le résultat du lot final, copié de `CLAUDE.md` section 15 : 112 cas à 3 mois, MAE 43,22 FCFA/kg contre 42,81 (naïve corrigée) et 39,17 (naïve), lu une seule fois le 10/12/2026 ; `python -m sahelapi.openapi` écrit le contrat ; `python -m taches.initialiser` = `alembic upgrade head` + `charger` + `importer` + `publier()` (origine = dernier mois publié) ; service compose `api` (image construite depuis la racine du dépôt, `uvicorn sahelapi.app:app --host 0.0.0.0 --port 8000`, `depends_on` db sain, `SAHELPREDICT_COOKIE_SECURISE=false`, `SAHELPREDICT_SMTP_HOTE=mailpit`).

- [ ] **Step 1: Écrire les tests qui échouent** : `test_contrat_a_jour` (`json.loads(Path("openapi.json").read_text()) == creer_app().openapi()`) ; `test_methode` (contient « 43,22 » et la version « 1.0 ») ; `test_toutes_les_routes_privees` (toutes les routes `/api/v1/*` sauf `/sante`, `/auth/connexion`, `/auth/demande-acces`, `/auth/mot-de-passe-oublie`, `/auth/reinitialiser` répondent 401 sans session).
- [ ] **Step 2:** `pytest tests/test_contrat.py -v` ; attendu : FAIL.
- [ ] **Step 3: Implémenter** ; puis `docker compose -f plateforme/docker-compose.yml up -d --build api` et `docker compose ... exec api python -m taches.initialiser`.
- [ ] **Step 4:** `pytest tests -v` ; `curl -s localhost:8000/api/v1/sante` → `{"statut":"ok",...}` ; à la racine, `python -m pytest tests` (13 tests) ; attendu : PASS.
- [ ] **Step 5: Commit** : `git commit -m "Plateforme : contrat OpenAPI, page Méthode, image Docker de l'API et initialisation"`.

---

## Partie B : interface web

### Task 12: Socle Next.js, thèmes, logo et client d'API typé

**Files:**
- Create: `plateforme/web/` par `npx create-next-app@latest plateforme/web --ts --tailwind --eslint --app --src-dir --import-alias "@/*" --use-npm`, puis `npx shadcn@latest init`
- Create: `src/app/globals.css` (jetons), `src/app/layout.tsx`, `src/components/theme/BoutonTheme.tsx`, `src/components/theme/FournisseurTheme.tsx`, `src/lib/api/types.ts` (généré), `src/lib/api/client.ts`, `src/lib/api/serveur.ts`, `src/lib/format.ts`, `src/lib/variation.ts`, `public/logo/*` (copie de `docs/identite/logo/`), `src/app/icon.png` (favicon 32)
- Create: le fichier d'interception des requêtes de la version installée (`src/middleware.ts`, ou `src/proxy.ts` à partir de Next.js 16)
- Modify: `next.config.ts` (relais `/api/:chemin*` → `${SAHELPREDICT_API_INTERNE ?? "http://localhost:8000"}/api/:chemin*`, sortie `standalone`)
- Test: `src/lib/format.test.ts`, `src/lib/variation.test.ts`, `src/components/theme/BoutonTheme.test.tsx`

**Interfaces:**
- Consumes: `plateforme/api/openapi.json`.
- Produces:
  - Script npm `api:types` = `openapi-typescript ../api/openapi.json -o src/lib/api/types.ts` ; `apiClient` (openapi-fetch, `baseUrl: ""`, `credentials: "include"`) ; `apiServeur()` (même client, `baseUrl` = `SAHELPREDICT_API_INTERNE`, en-tête `cookie` repris de `next/headers`) ; une réponse 401 côté serveur redirige vers `/connexion?suite=<chemin>`.
  - `formatNombre(n: number, decimales = 1): string` (fr-FR, virgule, espace fine insécable pour les milliers) ; `formatPct(p: number): string` (`"+12,3 %"`, espace insécable avant %) ; `formatMois(m: "AAAA-MM"): string` (« décembre 2026 »).
  - `classeVariation(variationPct: number | null, alerte: boolean | null): "baisse" | "stable" | "hausse" | "alerte" | "aucune"` (alerte si `alerte`, sinon hausse > 2, baisse < -2, stable entre les deux, aucune si null).
  - Jetons CSS (`:root` et `.dark`) : `--marque`, `--ocre`, `--texte`, `--texte-doux`, `--fond`, `--surface`, `--bordure`, `--donnee-baisse`, `--donnee-stable`, `--donnee-hausse`, `--donnee-alerte`, valeurs de la section Global Constraints et de `docs/identite/README.md` ; exposés à Tailwind (`bg-marque`, `text-donnee-alerte`...).
  - Thème : `next-themes` (attribut `class`, `defaultTheme="system"`, mémorisé) ; `BoutonTheme` (☀ / ☾, `aria-label` « Passer en mode sombre » ou « Passer en mode clair ») ; au changement, si une session existe, `PATCH /moi {theme}`.
  - Police : Noto Sans par `next/font` (auto-hébergée), chiffres tabulaires via la classe `tabular-nums`.
  - Interception : toute page sauf `/connexion`, `/demande-acces`, `/mot-de-passe-oublie`, `/reinitialiser` exige le cookie `sp_session`, sinon redirection vers `/connexion`.

- [ ] **Step 1:** installer les dépendances : `next-themes maplibre-gl recharts openapi-fetch` ; développement : `openapi-typescript vitest @vitejs/plugin-react jsdom @testing-library/react @testing-library/user-event @playwright/test @axe-core/playwright`.
- [ ] **Step 2: Écrire les tests qui échouent**

```ts
test("formatPct", () => { expect(formatPct(12.34)).toBe("+12,3 %"); expect(formatPct(-3)).toBe("-3,0 %"); });
test("formatMois", () => { expect(formatMois("2026-12")).toBe("décembre 2026"); });
test.each([[12, true, "alerte"], [5, false, "hausse"], [1.5, false, "stable"], [-4, false, "baisse"], [null, null, "aucune"]])(
  "classeVariation(%s, %s)", (v, a, attendu) => { expect(classeVariation(v, a)).toBe(attendu); });
test("le bouton bascule le thème et dit ce qu'il fera", async () => { /* rendu dans FournisseurTheme, clic, aria-label inversé */ });
```

- [ ] **Step 3:** `npm run test -- --run` ; attendu : FAIL.
- [ ] **Step 4: Implémenter** ; `npm run api:types`.
- [ ] **Step 5:** `npm run test -- --run && npm run lint && npm run build` ; attendu : PASS, construction sans erreur.
- [ ] **Step 6: Commit** : `git commit -m "Plateforme web : socle Next.js, thèmes clair et sombre, logo et client d'API typé"`.

### Task 13: Pages d'accès (connexion, demande d'accès, mot de passe oublié, réinitialisation)

**Files:**
- Create: `src/app/(acces)/layout.tsx` (page centrée avec logo horizontal et illustration du soleil-histogramme), `src/app/(acces)/connexion/page.tsx`, `demande-acces/page.tsx`, `mot-de-passe-oublie/page.tsx`, `reinitialiser/page.tsx`, `src/components/formulaires/ChampTexte.tsx`, `MessageErreur.tsx`
- Test: `src/components/formulaires/ChampTexte.test.tsx`

**Interfaces:**
- Consumes: `apiClient` : `POST /api/v1/auth/connexion`, `/demande-acces`, `/mot-de-passe-oublie`, `/reinitialiser`.
- Produces: après connexion, redirection vers `suite` (paramètre d'URL, chemin interne uniquement, sinon `/`) ; messages de l'API affichés tels quels dans une zone `role="alert"` ; formulaires utilisables au clavier, libellés visibles, erreurs reliées par `aria-describedby` ; mot de passe avec bouton « Afficher ».

- [ ] **Step 1: Écrire le test qui échoue** : `ChampTexte` affiche son libellé, relie l'erreur par `aria-describedby` et passe `aria-invalid="true"` quand une erreur est fournie.
- [ ] **Step 2:** `npm run test -- --run` ; attendu : FAIL.
- [ ] **Step 3: Implémenter** les composants et les quatre pages ; un paramètre `suite` externe (`https://...` ou `//...`) est ignoré.
- [ ] **Step 4:** tests, lint, construction ; vérification manuelle avec la pile lancée (`npm run dev` + API) : demande d'accès, validation par `python -m taches.comptes valider`, courriel visible dans Mailpit (http://localhost:8025), connexion ; attendu : PASS et parcours fonctionnel.
- [ ] **Step 5: Commit** : `git commit -m "Plateforme web : pages de connexion, de demande d'accès et de réinitialisation"`.

### Task 14: Coquille de l'application et accueil « Ma réunion du mois »

**Files:**
- Create: `src/app/(app)/layout.tsx` (en-tête et contenu), `src/components/coquille/EnTete.tsx` (logo, navigation : Réunion, Carte, Marchés, Régions, Ma sélection, Méthode ; sélecteur de réunion ; bouton thème ; menu du compte avec « Mon compte » et « Se déconnecter » ; menu replié sous 768 px), `src/components/coquille/SelecteurReunion.tsx`, `src/components/reunion/BandeauConfiance.tsx`, `ChiffresCles.tsx`, `BadgeVariation.tsx`, `ListeASurveiller.tsx`, `src/app/(app)/page.tsx`, `src/components/coquille/PiedDePage.tsx` (source PAM et licence, liens Méthode, Mentions légales, Confidentialité)
- Test: `src/components/reunion/BadgeVariation.test.tsx`, `BandeauConfiance.test.tsx`

**Interfaces:**
- Consumes: `apiServeur()` : `GET /reunions`, `GET /reunions/{mois}` ; `classeVariation`, `formatPct`, `formatMois`.
- Produces:
  - Mois de la réunion porté par le paramètre d'URL `?reunion=AAAA-MM` sur toutes les pages (par défaut : mois courant s'il a une publication, sinon la plus récente) ; `SelecteurReunion` ne propose que les mois de `GET /reunions`.
  - `BadgeVariation({ variationPct, alerte })` : ▲ ou ▼ (ou ● si stable), pourcentage `formatPct`, pastille de la couleur de l'échelle, libellé accessible « hausse prévue de 12,3 %, risque de hausse » ; « pas de prévision » si null.
  - `BandeauConfiance({ etat })` : message de l'API, icône et couleur par état (`suivi_insuffisant` et `modele` sous surveillance : neutre indigo ; `reference` : ocre en bordure, texte en couleur de texte ; `donnees_trop_anciennes` : alerte) ; lien « Comprendre la fiabilité » vers `/methode`.
  - Accueil : titre « Réunion de {mois} : prévisions pour {mois cible} », sous-titre « Dernier mois publié : {mois} · horizon de {h} mois » ; bandeau ; chiffres clés (risques de hausse, marchés suivis, variation moyenne par céréale) ; aperçu de la carte (tâche 15) ; « À surveiller » : 8 premières lignes, risque de hausse d'abord puis variation décroissante, lien « Voir les 120 prévisions » ; état `donnees_trop_anciennes` : bandeau seul et invitation à attendre la prochaine publication.
  - Chiffres clés animés à l'apparition (compteur court), animation désactivée si `prefers-reduced-motion`.

- [ ] **Step 1: Écrire les tests qui échouent** : `BadgeVariation` (▲ et « +12,3 % » et classe d'alerte pour `(12.3, true)` ; « pas de prévision » pour `(null, null)` ; libellé accessible) ; `BandeauConfiance` (affiche le message reçu, lien vers `/methode`, rôle `status`).
- [ ] **Step 2:** `npm run test -- --run` ; attendu : FAIL.
- [ ] **Step 3: Implémenter.**
- [ ] **Step 4:** tests, lint, construction ; vérification visuelle avec la pile lancée, en clair et en sombre, à 1440 px et à 360 px (aucun défilement horizontal) ; attendu : PASS.
- [ ] **Step 5: Commit** : `git commit -m "Plateforme web : coquille, sélecteur de réunion, bandeau de confiance et accueil"`.

### Task 15: Carte des marchés

**Files:**
- Create: `plateforme/taches/preparer_carte.py`, `plateforme/web/public/carte/burkina.geojson` (produit, versionné), `src/components/carte/CarteMarches.tsx` (composant client, chargé sans rendu serveur), `src/app/(app)/carte/page.tsx`
- Modify: `src/app/(app)/page.tsx` (aperçu), `plateforme/api/sahelapi/exports/carte_svg.py` (lit ce contour)
- Test: `plateforme/api/tests/test_preparer_carte.py`

**Interfaces:**
- Consumes: `data/raw/limites/bfa_admin0.geojson` (COD-AB, HDX, CC BY-IGO ; non versionné, présent après `src/telecharger_donnees.py`) ; `GET /reunions/{mois}` (lignes) ; `GET /marches`.
- Produces:
  - `preparer_carte.simplifier(entree: Path, sortie: Path, tolerance: float = 0.01) -> int` (taille en octets ; contour du pays seul, coordonnées arrondies à 3 décimales, algorithme de Douglas-Peucker écrit en Python sans dépendance nouvelle) ; fichier de sortie < 60 Ko.
  - `CarteMarches({ lignes, cereale, compacte })` : MapLibre avec un style construit dans le code (fond = couleur `--fond`, contour du pays en `--bordure`, aucune tuile externe), un cercle par marché coloré par `classeVariation` de la céréale choisie, anneau `--donnee-alerte` pour les risques de hausse ; info-bulle au survol et au toucher (marché, céréale, dernier prix, prévision, variation) ; clic → `/marches/{id}?reunion=` ; sélecteur de céréale (mil par défaut) ; légende de l'échelle avec ▲ ▼ ; mention « Région du Sahel non couverte : aucune donnée fiable (prix figés à Dori). » ; attribution « Limites : COD-AB (OCHA), CC BY-IGO · Prix : PAM, CC BY-IGO » ; couleurs relues au changement de thème ; liste textuelle équivalente accessible (« Afficher la liste ») pour les lecteurs d'écran.
  - Les contours des 13 anciennes régions ne sont pas affichés au lot 1 : la source téléchargée (COD-AB) ne contient que les 17 régions de 2025 ; seuls le contour national et les marchés sont dessinés.

- [ ] **Step 1: Écrire le test qui échoue** : `test_simplifier` (sortie GeoJSON valide d'une seule entité de type Polygon ou MultiPolygon, taille < 60 Ko, boîte englobante à 0,05° près de celle de l'entrée : longitudes environ -5,5 à 2,4, latitudes environ 9,4 à 15,1).
- [ ] **Step 2:** `pytest tests/test_preparer_carte.py -v` ; attendu : FAIL.
- [ ] **Step 3: Implémenter** `preparer_carte.py`, lancer `python -m taches.preparer_carte`, puis le composant et la page ; brancher `carte_svg.py` sur ce contour.
- [ ] **Step 4:** `pytest tests -v` ; `npm run build` ; vérification visuelle (clair, sombre, 360 px, clavier) ; attendu : PASS.
- [ ] **Step 5: Commit** : `git commit -m "Plateforme : carte des marchés sans fond externe et contour simplifié du Burkina"`.

### Task 16: Liste des marchés

**Files:**
- Create: `src/app/(app)/marches/page.tsx`, `src/components/liste/TableauPrevisions.tsx`, `src/components/liste/FiltresPrevisions.tsx`, `src/lib/liste.ts`
- Test: `src/lib/liste.test.ts`

**Interfaces:**
- Consumes: `GET /reunions/{mois}` (lignes) ; `PUT`/`DELETE /selections/...` ; `GET /exports/{mois}/liste.xlsx`.
- Produces:
  - `filtrerEtTrier(lignes, { regions: string[], cereales: string[], alertesSeules: boolean, recherche: string, tri: "priorite" | "variation" | "largeur" | "nom", sens: "asc" | "desc" }) => LignePrevision[]` ; `priorite` = risque de hausse d'abord puis variation décroissante ; recherche sans tenir compte de la casse ni des accents ; lignes sans prévision toujours en fin de tri.
  - Tableau : Marché, Région, Céréale, Dernier prix, Prévision, Intervalle à 80 %, Variation (`BadgeVariation`), Référence, Qualité (pictogramme et info-bulle si valeurs figées ou suspectes), case « Ma sélection » ; en-têtes triables (`aria-sort`) ; filtres et tri reflétés dans l'URL ; sous 768 px, une carte par ligne au lieu du tableau ; bouton « Exporter (Excel) ».

- [ ] **Step 1: Écrire les tests qui échouent** : tri `priorite` ; filtre `alertesSeules` ; recherche « dedougou » trouve « Dédougou » s'il est écrit avec accent (et « Dedougou » sinon) ; lignes sans prévision en fin de tri dans les deux sens.
- [ ] **Step 2:** `npm run test -- --run` ; attendu : FAIL.
- [ ] **Step 3: Implémenter.**
- [ ] **Step 4:** tests, lint, construction ; vérification visuelle et au clavier ; attendu : PASS.
- [ ] **Step 5: Commit** : `git commit -m "Plateforme web : liste des prévisions (tri, filtres, recherche, sélection, export)"`.

### Task 17: Fiche d'un marché

**Files:**
- Create: `src/app/(app)/marches/[id]/page.tsx`, `src/components/fiche/GraphiqueSerie.tsx` (client), `CartesCereales.tsx`, `Voisins.tsx`, `QualiteDonnees.tsx`, `PrevisionsPassees.tsx`, `src/lib/serie.ts`
- Test: `src/lib/serie.test.ts`

**Interfaces:**
- Consumes: `GET /marches/{id}?mois_reunion=`, `GET /marches/{id}/series?cereale=`, `GET /marches/{id}/previsions-passees?cereale=`, sélection.
- Produces:
  - `assemblerSerie(points, ligne, fenetre: "24m" | "tout") => PointGraphique[]` (`{ mois, prix, prevision, bas, haut, reference }`) : historique jusqu'au dernier mois publié, puis les mois jusqu'au mois cible avec la prévision et la bande d'intervalle au mois cible seulement, la référence au même mois ; trous laissés vides (pas d'interpolation).
  - `GraphiqueSerie` (Recharts) : courbe des prix en `--marque`, bande d'intervalle en aplat léger, point de prévision en `--ocre` (cohérent avec le logo), point de référence gris ; bascule « 24 derniers mois » / « Depuis 2015 » ; info-bulle en format français ; texte de remplacement résumant la série.
  - Page : en-tête (marché, région, bouton « Ajouter à ma sélection » par céréale), trois cartes côte à côte (une par céréale : dernier prix, prévision, intervalle, variation, référence, aperçu du mois suivant si disponible), graphique de la céréale choisie, voisins avec leur variation, qualité des données, prévisions passées (« Aucune prévision archivée n'a encore été comparée à un prix publié. » si vide).

- [ ] **Step 1: Écrire les tests qui échouent** : `assemblerSerie` (dernier point historique = dernier mois de la série ; point de prévision au mois cible avec `bas` < `prevision` < `haut` ; fenêtre « 24m » = 24 mois d'historique ; mois sans prix → `prix` null).
- [ ] **Step 2:** `npm run test -- --run` ; attendu : FAIL.
- [ ] **Step 3: Implémenter.**
- [ ] **Step 4:** tests, lint, construction ; vérification visuelle de Boromo en clair et en sombre ; attendu : PASS.
- [ ] **Step 5: Commit** : `git commit -m "Plateforme web : fiche marché (graphique, céréales, voisins, qualité)"`.

### Task 18: Ma sélection, synthèse régionale, Méthode, pages légales et Mon compte

**Files:**
- Create: `src/app/(app)/selection/page.tsx`, `src/app/(app)/regions/page.tsx`, `src/app/(app)/methode/page.tsx`, `src/app/(app)/mentions-legales/page.tsx`, `src/app/(app)/confidentialite/page.tsx`, `src/app/(app)/compte/page.tsx`, `src/components/selection/LigneSelection.tsx`
- Test: `src/components/selection/LigneSelection.test.tsx`

**Interfaces:**
- Consumes: `GET /selections`, `GET`/`PUT`/`DELETE /selections/{mois}/...`, `GET /exports/{mois}/note.pdf` et `selection.xlsx`, `GET /regions/synthese`, `GET /methode`, `GET`/`PATCH /moi`, `POST /moi/mot-de-passe`, `POST /moi/demande-suppression`, `POST /auth/deconnexion-partout`.
- Produces:
  - Sélection : lignes du mois avec note modifiable (enregistrement à la sortie du champ, indicateur « Enregistré »), retrait, boutons « Télécharger la note (PDF) » et « Exporter (Excel) », historique des sélections des mois précédents.
  - Régions : tableau région × céréale (risques de hausse, variation moyenne, marchés concernés), adapté au mobile.
  - Méthode : sources, marchés retenus, horizon et calendrier de publication, modèle (Gradient Boosting résiduel combiné à la naïve corrigée), performances (validation, test, lot final d'octobre 2026 avec son résultat négatif), lecture de l'intervalle et de l'alerte, ce que l'outil ne fait pas ; chiffres lus depuis `GET /methode`, texte rédigé en français académique sans tiret cadratin ni demi-cadratin.
  - Mentions légales et confidentialité : éditeur (équipe SahelPredict, U-AUBEN, projet de Master), données traitées (nom, organisation, fonction, courriel, motif, journal des connexions), finalité, durée de conservation, droits (accès, rectification, suppression, portabilité) au titre de la loi n° 037-2026/ALP, autorité de contrôle (ARCOD) ; mention « Démonstration : formalité auprès de l'ARCOD à accomplir avant toute ouverture réelle des comptes. ».
  - Mon compte : informations modifiables, thème, changement de mot de passe, « Se déconnecter de tous les appareils », « Demander la suppression de mon compte » (confirmation dans une boîte de dialogue de l'interface, pas `window.confirm`).

- [ ] **Step 1: Écrire le test qui échoue** : `LigneSelection` appelle la fonction d'enregistrement avec la note à la sortie du champ, puis affiche « Enregistré » ; refuse plus de 500 caractères (compteur visible).
- [ ] **Step 2:** `npm run test -- --run` ; attendu : FAIL.
- [ ] **Step 3: Implémenter.**
- [ ] **Step 4:** tests, lint, construction ; `grep -rlP "\x{2013}|\x{2014}" plateforme docs` vide ; attendu : PASS.
- [ ] **Step 5: Commit** : `git commit -m "Plateforme web : sélection, synthèse régionale, Méthode, pages légales et Mon compte"`.

---

## Partie C : intégration

### Task 19: Pile complète, parcours de bout en bout, accessibilité et performance

**Files:**
- Create: `plateforme/web/Dockerfile` (construction `standalone`, Node 24), `plateforme/web/playwright.config.ts`, `plateforme/web/e2e/parcours-analyste.spec.ts`, `plateforme/web/e2e/accessibilite.spec.ts`, `plateforme/web/e2e/mobile-et-reseau.spec.ts`, `plateforme/web/e2e/preparation.ts`, `plateforme/README.md`
- Modify: `plateforme/docker-compose.yml` (service `web`, `SAHELPREDICT_API_INTERNE=http://api:8000`, port 3000), `README.md` racine (un paragraphe renvoyant à `plateforme/README.md`), `docs/journal_de_bord.md` (entrée du lot 1)

**Interfaces:**
- Consumes: toute la pile.
- Produces: `docker compose -f plateforme/docker-compose.yml up -d --build` lance db, mailpit, api, web ; `preparation.ts` (configuration globale Playwright) exécute `docker compose ... exec -T api python -m taches.initialiser` puis crée le compte `e2e@sahelpredict.local` par `taches.comptes creer` (mot de passe tiré de `SAHELPREDICT_E2E_MDP`).

- [ ] **Step 1: Écrire les tests qui échouent**
  - `parcours-analyste.spec.ts` : connexion ; l'accueil affiche « Réunion de décembre 2026 : prévisions pour janvier 2027 » et le message « Fiabilité récente en cours de mesure » ; ouverture de la carte puis de la fiche de Boromo par la liste ; ajout de Boromo (mil) à la sélection avec une note ; page Ma sélection : la note est là ; le téléchargement de la note PDF produit un fichier `SahelPredict_note_2026-12.pdf` de plus de 10 Ko ; bascule du thème : la classe `dark` est sur `<html>` et persiste après rechargement ; déconnexion → `/connexion`.
  - `accessibilite.spec.ts` : `AxeBuilder` (WCAG 2.2 A et AA) sans violation sur `/connexion`, `/`, `/carte`, `/marches`, `/marches/{id de Boromo}`, `/selection`, `/regions`, `/methode`, `/compte`, en clair et en sombre.
  - `mobile-et-reseau.spec.ts` : à 360 × 740, `document.documentElement.scrollWidth <= 360` sur l'accueil, la liste et la fiche ; avec un réseau limité par CDP (`Network.emulateNetworkConditions` : latence 300 ms, 1,6 Mbit/s descendant, 750 kbit/s montant), le bandeau de confiance de l'accueil est visible moins de 3 000 ms après le début de la navigation (session déjà ouverte).
- [ ] **Step 2:** `npx playwright test` ; attendu : FAIL tant que le service `web` n'est pas dans la pile.
- [ ] **Step 3: Implémenter** le Dockerfile, le service compose, la préparation, puis corriger ce que les tests révèlent.
- [ ] **Step 4:** `npx playwright test` ; attendu : PASS. Puis Lighthouse en mobile sur l'accueil, avec le cookie d'une session ouverte par `curl` : `npx lighthouse http://localhost:3000/ --only-categories=performance,accessibility --extra-headers=entetes.json --output=json` ; attendu : performance ≥ 90, accessibilité ≥ 95 (sinon corriger avant de conclure) ; consigner les deux scores dans `plateforme/README.md`.
- [ ] **Step 5: Vérifications finales** : `cd plateforme/api && pytest` ; `cd plateforme/web && npm run test -- --run && npm run lint && npm run build` ; à la racine, `python -m pytest tests` (13 tests du prototype) ; `grep -rlP "\x{2013}|\x{2014}" plateforme docs README.md` vide ; `git status` sans fichier de Claude Code ni `.env`.
- [ ] **Step 6: Commit** : `git commit -m "Plateforme : pile Docker complète, tests de bout en bout, accessibilité et performance (lot 1)"`. Ne pas pousser sans l'accord de A. A. ZOROM.
