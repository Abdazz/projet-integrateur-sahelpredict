#!/usr/bin/env bash
# Déploiement idempotent d'un commit sur la cible, par archive Git construite sur place.
#
# Usage : deployer.sh [--hote HOTE|local] [--racine CHEMIN] [--a-blanc] [--archive-seulement FICHIER] [COMMIT]
#   COMMIT               défaut HEAD, abrégé à 12 caractères (étiquette des images, dossier versions/<commit>).
#   --hote               défaut : $SAHELPREDICT_HOTE (aucune valeur écrite ici) ; « local » pour une répétition.
#   --racine             défaut : $SAHELPREDICT_RACINE, par exemple /home/<utilisateur>/sahelpredict.
#   --a-blanc            affiche les étapes sans rien exécuter sur la cible.
#   --archive-seulement  écrit l'archive du commit dans FICHIER et s'arrête (aucune cible).
#   SAHELPREDICT_PROJET  projet Docker (défaut sahelpredict ; sahelpredict-repetition pour la répétition locale).
#
# Étapes : (1) archive ; (2) contrôles (base.env en 600, réseau renseigné, 8 Gio libres, port libre ou tenu par
# le Caddy du projet) ; (3) copie et extraction dans versions/<commit>/ ; (4) sauvegarde avant-deploiement-<commit>
# si la base tourne, une seule fois par commit (jamais refaite quand la version est déjà inscrite ni quand une
# sauvegarde de ce nom existe) ; (5) construction de l'API puis du site ; (6) version et lien « courante » ; (7) migration
# par la nouvelle image AVANT tout démarrage d'api et web ; (8) démarrage ; (9) contrôles de santé ; (10) ménage
# (trois dossiers de version, images des deux dernières versions). La version précédente inscrite est toujours la
# dernière version saine (marque .sain posée après l'étape 9). Un verrou (racine/verrou) empêche deux exécutions
# simultanées. Tout échec après (6) : code 1, « Échec du
# contrôle de santé » et la commande revenir.sh à lancer.
set -euo pipefail

ici="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
# shellcheck source=commun.sh
source "$ici/commun.sh"

# Chemins archivés (décision 1) : ceux des Dockerfile.dockerignore, plus le déploiement.
CHEMINS_ARCHIVE=(src modeles data/processed reports/previsions_prospectives requirements-prototype.txt
    plateforme/api plateforme/taches plateforme/donnees plateforme/web plateforme/caddy plateforme/deploiement)
EXCLUS_ARCHIVE=(plateforme/web/e2e plateforme/api/tests plateforme/deploiement/tests)

a_blanc=0
archive_seulement=""
commit_demande="HEAD"
while (( $# )); do
    case "$1" in
        --hote) hote="${2:?--hote attend une valeur}"; shift 2 ;;
        --racine) racine="${2:?--racine attend une valeur}"; shift 2 ;;
        --a-blanc) a_blanc=1; shift ;;
        --archive-seulement) archive_seulement="${2:?--archive-seulement attend un fichier}"; shift 2 ;;
        -h|--help) sed -n '2,20p' "$0"; exit 0 ;;
        -*) erreur "Option inconnue : $1" ;;
        *) commit_demande="$1"; shift ;;
    esac
done

depot="$(git -C "$ici" rev-parse --show-toplevel)"
complet="$(git -C "$depot" rev-parse --verify --quiet "${commit_demande}^{commit}")" \
    || erreur "Commit introuvable : $commit_demande"
commit="${complet:0:12}"

creer_archive() {
    local exclusions=() chemin
    for chemin in "${EXCLUS_ARCHIVE[@]}"; do
        exclusions+=(":(exclude)$chemin")
    done
    git -C "$depot" archive --format=tar.gz -o "$1" "$complet" -- "${CHEMINS_ARCHIVE[@]}" "${exclusions[@]}"
}

if [[ -n "$archive_seulement" ]]; then
    creer_archive "$archive_seulement"
    journal "Archive du commit $commit écrite dans $archive_seulement ($(du -h "$archive_seulement" | cut -f1))."
    exit 0
fi

verifier_cible

if (( a_blanc )); then
    cat <<FIN
Déploiement à blanc du commit $commit : aucune commande n'est exécutée sur la cible.
  Cible : hôte $hote, racine $racine, projet $projet.
  (1) Archive git du commit $commit : ${CHEMINS_ARCHIVE[*]} (sauf ${EXCLUS_ARCHIVE[*]}).
  (2) Contrôles : secrets/base.env en 600, SAHELPREDICT_RESEAU renseigné, 8 Gio libres (racine et Docker),
      port SAHELPREDICT_PORT libre ou tenu par le Caddy du projet.
  (3) Copie vers $racine/versions/.archive-$commit.tar.gz, extraction dans $racine/versions/$commit/.
  (4) Si la base du projet tourne : sauvegarder.sh --etiquette avant-deploiement-$commit (version courante),
      sauf si $commit est déjà inscrite ou si une sauvegarde avant-deploiement-$commit existe déjà.
  (5) compose.sh build api, puis compose.sh build web (SAHELPREDICT_VERSION=$commit).
  (6) SAHELPREDICT_VERSION=$commit et SAHELPREDICT_VERSION_PRECEDENTE (dernière version saine) ; lien courante.
  (7) compose.sh up -d --no-build --wait db ; run --rm --no-deps api python -m taches.initialiser ;
      run --rm --no-deps api alembic current doit contenir « (head) », sinon arrêt avant api et web.
  (8) compose.sh up -d --no-build --remove-orphans --wait (api et web « healthy », 180 s).
  (9) Santé : /api/v1/sante « ok », /connexion 200, Caddy en <réseau>.10, API en production, images $commit.
  (10) Ménage : trois dossiers de version, images sahelpredict-api et sahelpredict-web des deux dernières versions.
FIN
    exit 0
fi

# --- Fonctions exécutées sur la cible -----------------------------------------------------------------------------

d_controles() {
    local base="$SAHELPREDICT_RACINE/secrets/base.env" reseau port chemin libre caddy
    if [[ ! -f "$SAHELPREDICT_RACINE/sahelpredict.env" ]]; then
        echo "sahelpredict.env absent de la racine : lancer d'abord preparer_racine.sh." >&2
        return 1
    fi
    if [[ ! -f "$base" ]]; then
        echo "secrets/base.env absent : lancer d'abord preparer_racine.sh." >&2
        return 1
    fi
    if [[ "$(stat -c %a "$SAHELPREDICT_RACINE/secrets")" != 700 ]]; then
        echo "Le dossier secrets/ doit avoir les droits 700 (droits actuels : $(stat -c %a "$SAHELPREDICT_RACINE/secrets"))." >&2
        return 1
    fi
    if [[ "$(stat -c %a "$base")" != 600 ]]; then
        echo "secrets/base.env doit avoir les droits 600 (droits actuels : $(stat -c %a "$base"))." >&2
        return 1
    fi
    reseau="$(d_reglage SAHELPREDICT_RESEAU)"
    if [[ ! "$reseau" =~ ^[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}$ ]]; then
        echo "SAHELPREDICT_RESEAU n'est pas renseigné dans sahelpredict.env (préfixe /24, par exemple 172.30.41)." >&2
        return 1
    fi
    port="$(d_reglage SAHELPREDICT_PORT)"
    if [[ ! "$port" =~ ^[0-9]+$ ]]; then
        echo "SAHELPREDICT_PORT n'est pas un numéro de port dans sahelpredict.env." >&2
        return 1
    fi
    for chemin in "$SAHELPREDICT_RACINE" "$(docker info --format '{{.DockerRootDir}}')"; do
        libre="$(df -Pk "$chemin" | awk 'NR == 2 {print $4}')"
        if (( libre < 8 * 1024 * 1024 )); then
            echo "Espace insuffisant sous $chemin : $((libre / 1024 / 1024)) Gio libres, 8 Gio exigés." >&2
            return 1
        fi
    done
    # Port libre si une écoute sur 127.0.0.1 est possible ; sinon il doit être publié par le Caddy du projet.
    if ! python3 -c 'import socket, sys
s = socket.socket()
s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
s.bind(("127.0.0.1", int(sys.argv[1])))' "$port" 2> /dev/null; then
        caddy="$(d_conteneur caddy)"
        if [[ -z "$caddy" ]] || ! docker port "$caddy" 3000/tcp | grep -qx "127.0.0.1:$port"; then
            echo "Port $port déjà utilisé par un autre service." >&2
            return 1
        fi
    fi
    echo "Contrôles réussis : secrets/ en 700, base.env en 600, réseau $reseau.0/24, port $port, au moins 8 Gio libres."
}

d_extraire() {
    local version="$1" dossier="$SAHELPREDICT_RACINE/versions/$1" archive="$SAHELPREDICT_RACINE/versions/.archive-$1.tar.gz"
    if [[ -f "$dossier/.complet" ]]; then
        echo "Version $version déjà extraite : dossier conservé."
    else
        rm -rf "$dossier.tmp" "$dossier"
        mkdir -p "$dossier.tmp"
        if ! tar -xzf "$archive" -C "$dossier.tmp"; then
            rm -rf -- "$dossier.tmp" "$archive"
            echo "Extraction de l'archive de $version impossible : archive et dossier partiel supprimés." >&2
            return 1
        fi
        touch "$dossier.tmp/.complet"
        mv "$dossier.tmp" "$dossier"
        echo "Version $version extraite dans versions/$version/."
    fi
    rm -f "$archive"
}

# Sauvegarde avant-deploiement-<c> : une seule par commit, celle d'avant sa première migration. Si la version est
# déjà inscrite (déploiement relancé après un échec), la base a pu être migrée par elle : on ne la sauvegarde pas
# sous ce nom ; si une sauvegarde de ce nom existe déjà, elle est conservée.
d_sauvegarder() {
    local script="$SAHELPREDICT_RACINE/courante/plateforme/deploiement/sauvegarder.sh"
    if [[ "$(d_reglage SAHELPREDICT_VERSION)" == "$1" ]]; then
        echo "Version $1 déjà inscrite (déploiement relancé) : la base a pu être migrée par elle, aucune nouvelle sauvegarde ; la sauvegarde avant-deploiement-$1 d'origine reste celle à restaurer."
    elif compgen -G "$SAHELPREDICT_RACINE/sauvegardes/*avant-deploiement-$1*" > /dev/null; then
        echo "Une sauvegarde avant-deploiement-$1 existe déjà : conservée, aucune nouvelle sauvegarde."
    elif [[ -z "$(d_conteneur db)" ]]; then
        echo "Base du projet arrêtée : aucune sauvegarde avant déploiement."
    elif [[ ! -f "$script" ]]; then
        echo "Avertissement : sauvegarder.sh absent de la version courante : sauvegarde avant-deploiement-$1 ignorée." >&2
    else
        bash "$script" --etiquette "avant-deploiement-$1"
    fi
}

d_construire() {
    d_compose "$1" build api
    d_compose "$1" build web
}

# Écrit la version et la précédente, place le lien « courante ». Affiche la version précédente, qui est toujours
# une version saine (marque .sain posée après ses contrôles de santé) : jamais une version dont le déploiement a
# échoué, pour que le retour et le ménage des images protègent la dernière version qui a fonctionné.
d_ecrire_version() {
    local version="$1" ancienne ancienne_precedente precedente="" marque nom
    ancienne="$(d_reglage SAHELPREDICT_VERSION)"
    ancienne_precedente="$(d_reglage SAHELPREDICT_VERSION_PRECEDENTE)"
    if [[ "$ancienne" != "$version" ]] && d_version_saine "$ancienne"; then
        precedente="$ancienne"
    elif [[ "$ancienne_precedente" != "$version" ]] && d_version_saine "$ancienne_precedente"; then
        precedente="$ancienne_precedente"
    else
        while read -r marque; do
            nom="$(basename "$(dirname "$marque")")"
            if [[ "$nom" != "$version" ]]; then
                precedente="$nom"
                break
            fi
        done < <(ls -1t "$SAHELPREDICT_RACINE"/versions/*/.sain 2> /dev/null || true)
    fi
    d_fixer_reglage SAHELPREDICT_VERSION "$version"
    d_fixer_reglage SAHELPREDICT_VERSION_PRECEDENTE "$precedente"
    ln -sfn "versions/$version" "$SAHELPREDICT_RACINE/courante"
    touch "$SAHELPREDICT_RACINE/versions/$version/.deploiement"
    printf '%s\n' "$precedente"
}

# Migration par la nouvelle image, api et web non démarrés : la base atteint la tête de cette image.
d_migrer() {
    local version="$1" courant
    d_compose "$version" up -d --no-build --wait --wait-timeout 120 db
    d_compose "$version" run --rm --no-deps -T api python -m taches.initialiser
    courant="$(d_compose "$version" run --rm --no-deps -T api alembic current)"
    echo "Révision de la base : $courant"
    if [[ "$courant" != *"(head)"* ]]; then
        echo "La base n'est pas à la tête des migrations de la version $version : api et web ne sont pas démarrés." >&2
        return 1
    fi
}

d_demarrer() {
    d_compose "$1" up -d --no-build --remove-orphans --wait --wait-timeout 180
}

# Garde la version courante, la précédente et la plus récemment saine des autres (trois dossiers) ;
# garde les images sahelpredict-api et sahelpredict-web des seules versions courante et précédente.
d_menage() {
    local version="$1" precedente="$2" garder marque nom dossier image etiquette
    garder=" $version $precedente "
    local -i nombre=1
    [[ -n "$precedente" ]] && nombre=2
    while read -r marque; do
        (( nombre >= 3 )) && break
        nom="$(basename "$(dirname "$marque")")"
        if [[ "$garder" != *" $nom "* ]]; then
            garder+="$nom "
            nombre+=1
        fi
    done < <(ls -1t "$SAHELPREDICT_RACINE"/versions/*/.sain 2> /dev/null || true)
    for dossier in "$SAHELPREDICT_RACINE"/versions/*/; do
        nom="$(basename "$dossier")"
        if [[ "$nom" =~ ^[0-9a-f]{12}(\.tmp)?$ && "$garder" != *" $nom "* ]]; then
            rm -rf -- "${dossier%/}"
            echo "Dossier de version supprimé : versions/$nom"
        fi
    done
    rm -f -- "$SAHELPREDICT_RACINE"/versions/.archive-*.tar.gz
    for image in sahelpredict-api sahelpredict-web; do
        for etiquette in $(docker image ls "$image" --format '{{.Tag}}'); do
            if [[ "$etiquette" =~ ^[0-9a-f]{12}$ && "$etiquette" != "$version" && "$etiquette" != "$precedente" ]]; then
                if docker rmi "$image:$etiquette" > /dev/null; then
                    echo "Image supprimée : $image:$etiquette"
                else
                    echo "Avertissement : $image:$etiquette n'a pas pu être supprimée." >&2
                fi
            fi
        done
    done
    echo "Conservés : versions${garder% } ; images $version${precedente:+ et $precedente}."
}

# --- Déroulement --------------------------------------------------------------------------------------------------

temporaire="$(mktemp -d)"
apres_6=0
precedente=""

fin() {
    local code=$?
    rm -rf "$temporaire"
    if (( code != 0 && apres_6 )); then
        {
            journal "Échec du contrôle de santé : le déploiement de $commit n'a pas abouti."
            echo "Dernières lignes du journal du service api en cours (la sortie de la commande fautive est plus haut) :"
            distant_fn d_journal_api "$commit" || true
            echo "Pour revenir à la version précédente (${precedente:-aucune}) :"
            echo "  $(commande_retour)"
            echo "Si la migration a modifié la base : ajouter --avec-restauration FICHIER (sauvegarde avant-deploiement-$commit)."
        } >&2
    fi
    liberer_verrou
    (( code == 0 )) || exit 1
}
trap fin EXIT

journal "Déploiement du commit $commit (hôte $hote, racine $racine, projet $projet)."
prendre_verrou "deployer.sh $commit"
archive="$temporaire/sahelpredict-$commit.tar.gz"
creer_archive "$archive"
journal "Étape 1 : archive créée ($(du -h "$archive" | cut -f1))."

journal "Étape 2 : contrôles."
distant_fn d_controles

journal "Étape 3 : copie et extraction."
copier "$archive" "$racine/versions/.archive-$commit.tar.gz"
distant_fn d_extraire "$commit"

journal "Étape 4 : sauvegarde avant déploiement."
distant_fn d_sauvegarder "$commit"

journal "Étape 5 : construction de l'API puis du site (version $commit)."
distant_fn d_construire "$commit"

journal "Étape 6 : version $commit inscrite dans sahelpredict.env, lien courante."
apres_6=1
precedente="$(distant_fn d_ecrire_version "$commit")"
journal "Version précédente : ${precedente:-aucune}."

journal "Étape 7 : migration par la nouvelle image (api et web non démarrés)."
distant_fn d_migrer "$commit"
journal "Migration terminée : base à la tête de la version $commit."

journal "Étape 8 : démarrage (attente de l'état healthy d'api et web)."
distant_fn d_demarrer "$commit"

journal "Étape 9 : contrôles de santé."
distant_fn d_sante "$commit"
distant_fn d_marquer_saine "$commit"

journal "Étape 10 : ménage."
distant_fn d_menage "$commit" "$precedente"
journal "Déploiement de $commit réussi."
