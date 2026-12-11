# Exploitation de SahelPredict en production

Ce document décrit l'exploitation de la plateforme sur un serveur partagé : déploiement, retour arrière, sauvegarde avant déploiement, courriels, comptes, journaux et tâches planifiées. Il ne contient ni adresse de serveur, ni nom d'utilisateur, ni secret : ils viennent du shell de l'opérateur (variables `SAHELPREDICT_HOTE` et `SAHELPREDICT_RACINE`) et des fichiers du dossier `secrets/` du serveur. Dans les exemples, `/home/<utilisateur>/sahelpredict` désigne la racine du déploiement.

## 1. Prérequis et disposition

Sur le serveur : Docker avec le plugin Compose (le code arrive par une archive : `git` n'y est pas nécessaire), un Apache déjà en service qui relaie le site vers Caddy (fichier `sahelpredict.<domaine>.conf` de ce dossier), `curl`, `python3` et au moins 8 Gio libres (dossier du déploiement et dossier de Docker). Sur la machine de l'opérateur : `git`, `ssh` (clé, sans mot de passe) et `bash`. Variables à exporter dans le shell de l'opérateur (jamais dans un fichier suivi) :

```bash
export SAHELPREDICT_HOTE=<utilisateur>@<adresse-du-serveur>
export SAHELPREDICT_RACINE=/home/<utilisateur>/sahelpredict
```

Disposition de la racine sur le serveur :

| Élément | Contenu |
|---|---|
| `sahelpredict.env` | réglages non secrets : version déployée, version précédente, port local de Caddy, préfixe du réseau, adresse publique |
| `secrets/` (dossier 700) | `base.env` (mot de passe de la base, 600, généré sur le serveur) ; `smtp.env` (créé plus tard, voir section 5) |
| `versions/<commit>/` | une archive extraite par version (trois gardées) |
| `courante` | lien vers la version en service |
| `deploiement/` | copie du site Apache à installer |
| `sauvegardes/` (dossier 700) | sauvegardes de la base (fichiers 600) |
| `journaux/` | journaux des tâches planifiées (`notifications.log`, `purge.log`) |
| `verrou/` | présent seulement pendant un déploiement ou un retour (section 3) |

Toute commande Docker passe par `compose.sh` (projet `sahelpredict`, fichier `docker-compose.prod.yml`, réglages de `sahelpredict.env`). Seul Caddy publie un port, sur la boucle locale ; la base n'a aucun port. Mémoire maximale : API 2 Go, site 512 Mo, base 1 Go, Caddy 128 Mo ; journaux Docker bornés à 3 fichiers de 10 Mo par service.

Première installation : `plateforme/deploiement/preparer_racine.sh` (crée la racine, génère `secrets/base.env` sur le serveur sans jamais l'afficher ; refuse de s'exécuter si ce fichier existe déjà), puis renseigner `SAHELPREDICT_RESEAU` dans `sahelpredict.env`.

## 2. Déployer

Depuis la racine du dépôt, après avoir commité le travail :

```bash
plateforme/deploiement/deployer.sh            # commit HEAD
plateforme/deploiement/deployer.sh --a-blanc  # affiche les étapes sans rien exécuter sur le serveur
plateforme/deploiement/deployer.sh <commit>
```

Le script archive le commit (`git archive`), le copie sur le serveur et le construit sur place (API puis site, un à la fois), prend la sauvegarde `avant-deploiement-<commit>` (une seule par commit), migre la base **avant** de démarrer la nouvelle API, démarre, contrôle la santé (API en production, `/api/v1/sante`, `/connexion`, adresse de Caddy) et garde les deux dernières versions d'images. Il est idempotent : relancé sur la version en service, il ne recrée aucun conteneur. En cas d'échec après l'inscription de la version, il affiche les dernières lignes du journal de l'API et la commande de retour exacte.

Ne jamais lancer les tests de bout en bout (`plateforme/web/e2e`) ni une répétition de déploiement sur le serveur de production : les premiers restaurent la base par `pg_restore --clean` et y publient des données fabriquées ; les secondes partagent les noms d'images `sahelpredict-api` et `sahelpredict-web` avec la production (leur ménage supprimerait les images de retour arrière). Les répétitions se font avec `--hote local` et un projet `sahelpredict-repetition`, sur une autre machine.

## 3. Revenir en arrière

```bash
plateforme/deploiement/revenir.sh
```

Remet la version précédente (dossier et images gardés) sans reconstruire. Si la version retirée a appliqué une migration, le retour est refusé tant que la base est à une révision inconnue de la version précédente : il faut alors restaurer à la main la sauvegarde prise avant le déploiement (section 4, procédure non répétée). Un second retour consécutif est refusé (la version précédente est vidée après un retour).

**Dossier de verrou resté après une coupure.** `deployer.sh` et `revenir.sh` prennent le verrou `<racine>/verrou` (un seul à la fois). Une coupure brutale (`kill -9`, perte de connexion, arrêt du serveur) peut le laisser en place : le script suivant s'arrête alors avec « Un autre déploiement ou retour est en cours (…) ». Retrait en sécurité, sur le serveur :

1. lire quel script a posé le verrou et quand : `cat <racine>/verrou/qui` (le nom d'hôte indiqué est celui du serveur, pas celui de l'opérateur) ;
2. vérifier qu'aucun déploiement ne tourne. `deployer.sh` et `revenir.sh` s'exécutent sur la machine de l'opérateur ; sur le serveur, seules leurs commandes distantes apparaissent, et chacune exporte `SAHELPREDICT_RACINE` dans sa ligne de commande : `pgrep -af SAHELPREDICT_RACINE` et `pgrep -af 'docker compose|docker-compose|buildx'` (une construction de plusieurs minutes y figure). Demander aussi à l'équipe (groupe WhatsApp) si quelqu'un déploie, et tenir compte de l'heure inscrite dans `qui` ;
3. seulement si rien ne tourne : `rm -f <racine>/verrou/qui && rmdir <racine>/verrou` ;
4. relancer la même commande : `deployer.sh <commit>` reprend sans refaire la sauvegarde `avant-deploiement-<commit>` d'origine (celle d'avant la première migration), ou `revenir.sh`.

## 4. Sauvegarde avant déploiement et restauration manuelle

**État (décision du 11/12/2026).** Les sauvegardes **nocturnes ne sont pas encore en place** : aucune ligne de crontab ne les lance, et aucune copie n'est faite hors du serveur. Seule existe la sauvegarde prise par `deployer.sh` avant chaque déploiement.

**Sauvegarde avant déploiement.** `sauvegarder.sh [--etiquette NOM]` (lancée par `deployer.sh` avec l'étiquette `avant-deploiement-<commit>`, une seule fois par commit) écrit `sauvegardes/sahelpredict-<AAAAMMJJ-HHMMSS>-avant-deploiement-<commit>.dump` (heure du serveur, fichier 600 dans un dossier 700) par `pg_dump -Fc`, le relit par `pg_restore --list`, puis le renomme : un fichier `.dump` est toujours lisible. Un fichier existant n'est jamais remplacé ; un échec ne supprime rien. Après un succès, les `sahelpredict-*.dump` de plus de 14 jours et les `.dump.partiel` de plus d'une heure sont supprimés ; aucun autre fichier n'est touché. Comme elles sont gardées sur le serveur seulement, la perte du serveur entraînerait celle de la base et de ses sauvegardes (section 10).

**Restauration manuelle d'une sauvegarde avant déploiement (procédure non répétée : à ne pas lancer en production sans l'avoir essayée sur une copie).** À faire sur le serveur, avec `compose.sh` de `courante/plateforme/deploiement` :

1. choisir le fichier `…-avant-deploiement-<commit retiré>.dump` et vérifier qu'il est lisible : `compose.sh exec -T db pg_restore --list < FICHIER > /dev/null` ;
2. prendre d'abord une sauvegarde du présent état : `sauvegarder.sh --etiquette avant-restauration` ;
3. arrêter l'API et le site : `compose.sh stop web api` ;
4. restaurer en une seule transaction : `compose.sh exec -T db pg_restore -U sahelpredict -d sahelpredict --clean --if-exists --single-transaction --no-owner < FICHIER` (tout ou rien : en cas d'erreur la base reste inchangée) ;
5. lancer `revenir.sh` (version précédente) ; il démarre l'API de la version précédente et contrôle la santé. Les données saisies depuis la sauvegarde sont perdues.

## 5. Activer l'envoi de courriels (SMTP)

Tant que `secrets/smtp.env` n'existe pas, les courriels sont **désactivés** : c'est l'état normal de la mise en ligne. Aucun envoi n'est tenté, aucune notification de publication n'est préparée, « Mot de passe oublié » ne crée aucun jeton (le lien remis par l'administrateur reste valable) et `python -m taches.envoyer_notifications` écrit « envoi désactivé » et se termine par 0. `GET /api/v1/configuration` indique `courriels_actifs: false`.

Pour l'activer, sur le serveur :

1. créer `secrets/smtp.env` en 600 (écrit directement par une commande locale au serveur, jamais passé en argument ni affiché) avec **six** variables obligatoires : `SAHELPREDICT_SMTP_HOTE`, `SAHELPREDICT_SMTP_PORT`, `SAHELPREDICT_SMTP_SECURITE` (`starttls` ou `tls`), `SAHELPREDICT_SMTP_UTILISATEUR`, `SAHELPREDICT_SMTP_MOT_DE_PASSE` et `SAHELPREDICT_COURRIEL_EXPEDITEUR` (par exemple `SahelPredict <ne-pas-repondre@<domaine>>`, adresse d'un domaine dont SPF et DKIM sont configurés, ce que l'étape 5 contrôle). L'expéditeur par défaut (`ne-pas-repondre@sahelpredict.local`) est refusé en production dès qu'un serveur SMTP est fourni : sans cette sixième variable, l'API ne démarre pas et le site répond 502 ;
   valider les réglages avant de recréer l'API : `compose.sh run --rm --no-deps -T api python -c "from sahelapi.config import reglages; reglages()"` (n'affiche que les noms des variables fautives) ;
2. recréer l'API : `compose.sh up -d --force-recreate api` (et **non** `restart`, qui ne relit pas `env_file`) ; un réglage incomplet ou sans chiffrement empêche l'API de démarrer, avec un message qui nomme la variable ;
3. contrôler `GET /api/v1/configuration` (`courriels_actifs: true`) ;
4. envoyer un courriel d'essai : `compose.sh exec -T api python -m taches.essai_courriel <adresse>` (code 0 si le serveur SMTP l'a accepté, 1 sinon, avec le seul type de l'erreur) ;
5. contrôler dans les en-têtes du courriel reçu les résultats SPF et DKIM (`Authentication-Results`) ;
6. retour arrière : renommer `smtp.env` (par exemple en `smtp.env.arret`) puis `compose.sh up -d --force-recreate api`.

Le garde-fou des liens analyse les adresses (hôte exact) : si le serveur SMTP n'est pas local (`localhost`, `127.0.0.1`, `::1`, `mailpit`) alors que l'adresse web publique désigne la machine locale, rien n'est envoyé.

## 6. Créer un compte

L'accès est réservé à l'équipe et à l'enseignant ; la demande d'accès publique est fermée tant que la formalité auprès de l'ARCOD n'est pas faite.

**Depuis le site (à privilégier).** Un administrateur connecté ouvre « Administration », puis « Comptes » : « Créer un compte » (courriel, nom, organisation, fonction, rôle) crée un compte actif et affiche une seule fois son lien d'accès personnel (usage unique, valable 72 heures), avec un bouton « Copier le lien » ; si les courriels sont actifs, le même lien part aussi par courriel. Sur un compte actif, « Nouveau lien d'accès » (après confirmation) en crée un nouveau et rend les précédents inutilisables, par exemple si la personne a laissé expirer le sien ou a oublié son mot de passe pendant que les courriels sont désactivés. L'administrateur transmet le lien par ses propres moyens ; il n'est ni journalisé (actions « Compte créé sur invitation » et « Lien d'accès créé », avec l'administrateur et sans le jeton), ni réaffiché, ni mis en cache (en-tête `Cache-Control: no-store`). Fermer le panneau perd le lien : en créer un nouveau au besoin.

**En ligne de commande (toujours disponible, par exemple pour le premier administrateur).** Depuis le serveur (`compose.sh` du dossier `courante/plateforme/deploiement`) :

```bash
compose.sh exec -T api python -m taches.comptes inviter COURRIEL --nom "..." --organisation "..." --fonction "..." [--admin]
compose.sh exec -T api python -m taches.comptes lien COURRIEL      # nouveau lien pour un compte actif (les précédents deviennent invalides)
compose.sh exec api python -m taches.comptes creer COURRIEL --nom "..." --organisation "..." --fonction "..."   # mot de passe en saisie masquée (terminal requis)
```

`inviter` et `lien` impriment un lien à usage unique, valable 72 heures. **Ce lien est affiché seulement dans le terminal de l'opérateur**, qui le transmet par ses propres moyens : ne jamais rediriger cette sortie (ni vers `journaux/`, ni vers un fichier, ni par `tee`), ne jamais l'exécuter par une tâche planifiée, ne pas le coller dans un ticket. Le journal d'audit enregistre l'action sans le jeton. Pour `creer`, ne pas utiliser `--mot-de-passe` (visible dans la liste des processus et l'historique du shell).

## 7. Journaux

- Services : `compose.sh logs --tail 100 api` (ou `web`, `caddy`, `db`) ; les journaux Docker sont bornés à 3 fichiers de 10 Mo par service.
- Tâches planifiées : `journaux/notifications.log`, `journaux/purge.log`, 2 000 dernières lignes de chacun, chaque ligne horodatée. Une exécution en échec se termine par `ERREUR (code N)` : `grep -h ERREUR <racine>/journaux/*.log | tail`.
- Apache : journaux du site `sahelpredict_access.log` et `sahelpredict_error.log` dans le dossier des journaux d'Apache. Un jeton (`jeton=`) n'y figure jamais (règles du site).
- Santé : `curl -s http://127.0.0.1:<port>/api/v1/sante` sur le serveur.

## 8. Mise à jour mensuelle des données

La publication mensuelle n'est pas planifiée : elle exige la relecture d'un administrateur. Chaque mois, après la mise en ligne du nouveau mois sur HDX (environ cinq semaines après le relevé), un administrateur ouvre `/admin/publications`, « Préparer une publication » (téléchargement des fichiers du PAM sur HDX, nettoyage, contrôles, calcul des prévisions), relit les contrôles puis publie. Si HDX est injoignable depuis le serveur, il dépose le fichier du PAM (CSV, 50 Mo au plus). En ligne de commande : `compose.sh exec -T api python -m taches.preparer_publication [--fichier CHEMIN]`.

## 9. Tâches planifiées (scripts prêts, non installés)

Décision du 11/12/2026 : les scripts ci-dessous sont écrits et testés (contre un faux `crontab`), mais **aucun bloc n'est installé** dans le crontab du serveur à la mise en ligne (voir la section 11).

`installer_planification.sh` installe dans le crontab de l'utilisateur un bloc balisé (`# >>> sahelpredict` à `# <<< sahelpredict`), remplacé à sa place à chaque installation, les autres lignes étant conservées à l'octet près ; `installer_planification.sh --retirer` supprime ce seul bloc. Heures du serveur :

| Tâche | Horaire | Commande |
|---|---|---|
| Relance des courriels de publication | chaque heure, à la minute 17 | `planifie.sh notifications` |
| Purge des données anciennes | le 1er du mois à 03:40 | `planifie.sh purge` |

`planifie.sh` appelle `courante/plateforme/deploiement/planifie.sh` (le lien suit la version déployée), horodate la sortie dans `journaux/<tâche>.log` et se termine avec le code de la tâche. Codes de sortie :

| Tâche | 0 | 1 | 2 |
|---|---|---|---|
| `envoyer_notifications` | rien à faire, tout est parti, ou courriels désactivés | au moins un échec pendant le passage (la ligne sera retentée, trois fois au plus) | envoi refusé par le garde-fou (serveur SMTP non local et adresse web locale) : rien n'est envoyé, les lignes restent en attente |
| `purger` | purge terminée | au moins une demande refusée ancienne n'a pas pu être supprimée | (sans objet) |

Cron ne journalise que ce que `planifie.sh` écrit : un code non nul se lit par la ligne `ERREUR (code N)` du journal, pas par un courriel.

## 10. Risque accepté et ce qui reste à faire

- **Confiance de Caddy envers la passerelle Docker.** Caddy ne croit `X-Forwarded-For` que lorsque la requête vient de la passerelle du réseau `relais` (`trusted_proxies static <passerelle>/32`). Sur un serveur partagé, seul un processus local du serveur (qui atteint le port de Caddy sur la boucle locale par cette passerelle) pourrait fabriquer cet en-tête. L'effet est limité à la limitation des tentatives par adresse ; la limitation par compte et le verrouillage de compte restent en vigueur. Risque accepté.
- **Formalité ARCOD** (loi n° 037-2026/ALP) à accomplir avant d'ouvrir la demande d'accès publique.
- **Copie des sauvegardes hors du serveur** : non faite, par décision de l'équipe (section 4).
- **Surveillance de disponibilité** : aucune sonde externe ; la santé se contrôle à la main (`/api/v1/sante`) ou par les contrôles du déploiement.

## 11. À faire après la mise en ligne

- **Purge mensuelle** : installer le bloc par `installer_planification.sh` (purge le 1er du mois à 03:40).
- **Relance horaire des courriels** : à n'installer qu'une fois le SMTP activé (section 5) ; tant que les courriels sont désactivés, la tâche n'a rien à envoyer.
- **Sauvegardes nocturnes** avec rotation de 14 jours : ajouter la tâche au bloc (`sauvegarder.sh` est prêt).
- **Répétition réelle de la restauration** : essayer la procédure de la section 4 sur une copie (base temporaire), puis la documenter comme répétée.
