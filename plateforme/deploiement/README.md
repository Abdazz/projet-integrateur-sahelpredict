# Exploitation de SahelPredict en production

Ce document décrit l'exploitation de la plateforme sur un serveur partagé : déploiement, retour arrière, sauvegardes, courriels, comptes, journaux et tâches planifiées. Il ne contient ni adresse de serveur, ni nom d'utilisateur, ni secret : ils viennent du shell de l'opérateur (variables `SAHELPREDICT_HOTE` et `SAHELPREDICT_RACINE`) et des fichiers du dossier `secrets/` du serveur. Dans les exemples, `/home/<utilisateur>/sahelpredict` désigne la racine du déploiement.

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
| `journaux/` | journaux des tâches planifiées (`notifications.log`, `sauvegarde.log`, `purge.log`) |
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

Remet la version précédente (dossier et images gardés) sans reconstruire. Si la version retirée a appliqué une migration, le retour est refusé tant que la base est à une révision inconnue de la version précédente ; il faut alors restaurer la sauvegarde prise avant le déploiement :

```bash
ls -l "$SAHELPREDICT_RACINE/sauvegardes" | grep avant-deploiement   # via ssh
plateforme/deploiement/revenir.sh --avec-restauration <racine>/sauvegardes/sahelpredict-<date>-avant-deploiement-<commit retiré>.dump
```

`restaurer.sh` demande de taper `RESTAURER` (la ligne est lue sur l'entrée standard, que `revenir.sh` transmet au serveur) ; il prend d'abord une sauvegarde `avant-restauration`, arrête l'API et le site, restaure en une seule transaction, puis `revenir.sh` démarre la version précédente. Si la restauration échoue, la base reste inchangée, le script dit quel est l'état des services et quelle commande relancer. Un second retour consécutif est refusé (la version précédente est vidée après un retour).

**Dossier de verrou resté après une coupure.** `deployer.sh` et `revenir.sh` prennent le verrou `<racine>/verrou` (un seul à la fois). Une coupure brutale (`kill -9`, perte de connexion, arrêt du serveur) peut le laisser en place : le script suivant s'arrête alors avec « Un autre déploiement ou retour est en cours (…) ». Retrait en sécurité, sur le serveur :

1. lire qui l'a posé et quand : `cat <racine>/verrou/qui` ;
2. vérifier qu'aucun déploiement ne tourne : `pgrep -af 'deployer.sh|revenir.sh'` et `docker ps` (aucune construction ou migration du projet en cours) ;
3. seulement si rien ne tourne : `rm -f <racine>/verrou/qui && rmdir <racine>/verrou` ;
4. relancer la même commande : `deployer.sh <commit>` reprend sans refaire la sauvegarde `avant-deploiement-<commit>` d'origine (celle d'avant la première migration), ou `revenir.sh`.

## 4. Sauvegarder et restaurer

**Sauvegarde.** `sauvegarder.sh [--etiquette NOM]` (sur le serveur, avec `SAHELPREDICT_RACINE`) écrit `sauvegardes/sahelpredict-<AAAAMMJJ-HHMMSS>[-NOM].dump` (heure du serveur, fichier 600) par `pg_dump -Fc`, le relit par `pg_restore --list`, puis le renomme : un fichier `.dump` est toujours lisible. L'étiquette fait partie du nom (`avant-deploiement-<commit>`, `avant-restauration`) ; un fichier existant n'est jamais remplacé. Après un succès, les `sahelpredict-*.dump` de plus de 14 jours et les `.dump.partiel` de plus d'une heure sont supprimés ; aucun autre fichier n'est touché, et un échec ne supprime rien. Une sauvegarde est lancée chaque nuit (section 9) et à chaque déploiement.

Décision de l'équipe : les sauvegardes restent **sur le serveur seulement**, quatorze jours, sans copie hors du serveur. Conséquence : la perte du serveur ou de son disque entraînerait celle de la base et de ses sauvegardes (voir section 10).

**Restauration d'essai** (aucun effet sur la base en service ; à faire après le premier déploiement, puis de temps en temps) :

```bash
ssh -t "$SAHELPREDICT_HOTE" "SAHELPREDICT_RACINE=$SAHELPREDICT_RACINE bash $SAHELPREDICT_RACINE/courante/plateforme/deploiement/restaurer.sh --essai $SAHELPREDICT_RACINE/sauvegardes/<fichier>.dump"
```

Elle crée la base `sahelpredict_restauration` dans le conteneur de la base, y restaure le fichier, compare le nombre de lignes de `comptes`, `publications`, `previsions`, `prix` et `journal_audit` avec la base en service, supprime la base temporaire et affiche « Restauration d'essai réussie. ». Pour une sauvegarde plus ancienne que l'état courant, des écarts sont normaux : ils sont signalés sans faire échouer l'essai.

**Restauration de production** (remplace la base en service) : `restaurer.sh --production FICHIER`, mêmes précautions que ci-dessus (confirmation `RESTAURER`, sauvegarde `avant-restauration`, transaction unique, redémarrage et contrôles de santé). Les données saisies depuis la sauvegarde sont perdues.

## 5. Activer l'envoi de courriels (SMTP)

Tant que `secrets/smtp.env` n'existe pas, les courriels sont **désactivés** : c'est l'état normal de la mise en ligne. Aucun envoi n'est tenté, aucune notification de publication n'est préparée, « Mot de passe oublié » ne crée aucun jeton (le lien remis par l'administrateur reste valable) et `python -m taches.envoyer_notifications` écrit « envoi désactivé » et se termine par 0. `GET /api/v1/configuration` indique `courriels_actifs: false`.

Pour l'activer, sur le serveur :

1. créer `secrets/smtp.env` en 600 (écrit directement par une commande locale au serveur, jamais passé en argument ni affiché) avec cinq variables : `SAHELPREDICT_SMTP_HOTE`, `SAHELPREDICT_SMTP_PORT`, `SAHELPREDICT_SMTP_SECURITE` (`starttls` ou `tls`), `SAHELPREDICT_SMTP_UTILISATEUR`, `SAHELPREDICT_SMTP_MOT_DE_PASSE` ; ajouter `SAHELPREDICT_COURRIEL_EXPEDITEUR` si l'expéditeur par défaut ne convient pas (domaine réel, pas `.local`) ;
2. recréer l'API : `compose.sh up -d --force-recreate api` (et **non** `restart`, qui ne relit pas `env_file`) ; un réglage incomplet ou sans chiffrement empêche l'API de démarrer, avec un message qui nomme la variable ;
3. contrôler `GET /api/v1/configuration` (`courriels_actifs: true`) ;
4. envoyer un courriel d'essai : `compose.sh exec -T api python -m taches.essai_courriel <adresse>` (code 0 si le serveur SMTP l'a accepté, 1 sinon, avec le seul type de l'erreur) ;
5. contrôler dans les en-têtes du courriel reçu les résultats SPF et DKIM (`Authentication-Results`) ;
6. retour arrière : renommer `smtp.env` (par exemple en `smtp.env.arret`) puis `compose.sh up -d --force-recreate api`.

Le garde-fou des liens analyse les adresses (hôte exact) : si le serveur SMTP n'est pas local (`localhost`, `127.0.0.1`, `::1`, `mailpit`) alors que l'adresse web publique désigne la machine locale, rien n'est envoyé.

## 6. Créer un compte

L'accès est réservé à l'équipe et à l'enseignant ; la demande d'accès publique est fermée tant que la formalité auprès de l'ARCOD n'est pas faite. Depuis le serveur (`compose.sh` du dossier `courante/plateforme/deploiement`) :

```bash
compose.sh exec -T api python -m taches.comptes inviter COURRIEL --nom "..." --organisation "..." --fonction "..." [--admin]
compose.sh exec -T api python -m taches.comptes lien COURRIEL      # nouveau lien pour un compte actif (les précédents deviennent invalides)
compose.sh exec api python -m taches.comptes creer COURRIEL --nom "..." --organisation "..." --fonction "..."   # mot de passe en saisie masquée (terminal requis)
```

`inviter` et `lien` impriment un lien à usage unique, valable 72 heures. **Ce lien est affiché seulement dans le terminal de l'opérateur**, qui le transmet par ses propres moyens : ne jamais rediriger cette sortie (ni vers `journaux/`, ni vers un fichier, ni par `tee`), ne jamais l'exécuter par une tâche planifiée, ne pas le coller dans un ticket. Le journal d'audit enregistre l'action sans le jeton. Pour `creer`, ne pas utiliser `--mot-de-passe` (visible dans la liste des processus et l'historique du shell).

## 7. Journaux

- Services : `compose.sh logs --tail 100 api` (ou `web`, `caddy`, `db`) ; les journaux Docker sont bornés à 3 fichiers de 10 Mo par service.
- Tâches planifiées : `journaux/notifications.log`, `journaux/sauvegarde.log`, `journaux/purge.log`, 2 000 dernières lignes de chacun, chaque ligne horodatée. Une exécution en échec se termine par `ERREUR (code N)` : `grep -h ERREUR <racine>/journaux/*.log | tail`.
- Apache : journaux du site `sahelpredict_access.log` et `sahelpredict_error.log` dans le dossier des journaux d'Apache. Un jeton (`jeton=`) n'y figure jamais (règles du site).
- Santé : `curl -s http://127.0.0.1:<port>/api/v1/sante` sur le serveur.

## 8. Mise à jour mensuelle des données

La publication mensuelle n'est pas planifiée : elle exige la relecture d'un administrateur. Chaque mois, après la mise en ligne du nouveau mois sur HDX (environ cinq semaines après le relevé), un administrateur ouvre `/admin/publications`, « Préparer une publication » (téléchargement des fichiers du PAM sur HDX, nettoyage, contrôles, calcul des prévisions), relit les contrôles puis publie. Si HDX est injoignable depuis le serveur, il dépose le fichier du PAM (CSV, 50 Mo au plus). En ligne de commande : `compose.sh exec -T api python -m taches.preparer_publication [--fichier CHEMIN]`.

## 9. Tâches planifiées

`installer_planification.sh` installe dans le crontab de l'utilisateur un bloc balisé (`# >>> sahelpredict` à `# <<< sahelpredict`), remplacé à sa place à chaque installation, les autres lignes étant conservées à l'octet près ; `installer_planification.sh --retirer` supprime ce seul bloc. Heures du serveur :

| Tâche | Horaire | Commande |
|---|---|---|
| Relance des courriels de publication | chaque heure, à la minute 17 | `planifie.sh notifications` |
| Sauvegarde de la base | chaque nuit à 02:30 | `planifie.sh sauvegarde` |
| Purge des données anciennes | le 1er du mois à 03:40 | `planifie.sh purge` |

`planifie.sh` appelle `courante/plateforme/deploiement/planifie.sh` (le lien suit la version déployée), horodate la sortie dans `journaux/<tâche>.log` et se termine avec le code de la tâche. Codes de sortie :

| Tâche | 0 | 1 | 2 |
|---|---|---|---|
| `envoyer_notifications` | rien à faire, tout est parti, ou courriels désactivés | au moins un échec pendant le passage (la ligne sera retentée, trois fois au plus) | envoi refusé par le garde-fou (serveur SMTP non local et adresse web locale) : rien n'est envoyé, les lignes restent en attente |
| `purger` | purge terminée | au moins une demande refusée ancienne n'a pas pu être supprimée | (sans objet) |
| `sauvegarder` | sauvegarde contrôlée | dump ou contrôle en échec | |

Cron ne journalise que ce que `planifie.sh` écrit : un code non nul se lit par la ligne `ERREUR (code N)` du journal, pas par un courriel.

## 10. Risque accepté et ce qui reste à faire

- **Confiance de Caddy envers la passerelle Docker.** Caddy ne croit `X-Forwarded-For` que lorsque la requête vient de la passerelle du réseau `relais` (`trusted_proxies static <passerelle>/32`). Sur un serveur partagé, seul un processus local du serveur (qui atteint le port de Caddy sur la boucle locale par cette passerelle) pourrait fabriquer cet en-tête. L'effet est limité à la limitation des tentatives par adresse ; la limitation par compte et le verrouillage de compte restent en vigueur. Risque accepté.
- **Formalité ARCOD** (loi n° 037-2026/ALP) à accomplir avant d'ouvrir la demande d'accès publique.
- **Copie des sauvegardes hors du serveur** : non faite, par décision de l'équipe (section 4).
- **Surveillance de disponibilité** : aucune sonde externe ; la santé se contrôle à la main (`/api/v1/sante`) ou par les contrôles du déploiement.
