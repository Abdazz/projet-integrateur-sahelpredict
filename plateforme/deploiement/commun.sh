#!/usr/bin/env bash
# Fonctions communes de preparer_racine.sh, deployer.sh et revenir.sh (fichier sourcé, jamais lancé seul).
#
# Cible : --hote HOTE (destination SSH) ou --hote local (répétition sur cette machine : bash -c et cp au lieu de
# ssh et scp). Aucune valeur par défaut n'est écrite dans le dépôt : l'hôte vient de --hote ou de la variable
# SAHELPREDICT_HOTE de l'opérateur, la racine de --racine ou de SAHELPREDICT_RACINE (par exemple
# /home/<utilisateur>/sahelpredict). Le projet Docker vient de SAHELPREDICT_PROJET (défaut : sahelpredict).
#
# Toute commande exécutée sur la cible passe par la fonction « distant ». Les fonctions d_* s'exécutent sur la
# cible : « distant_fn » y envoie leur définition (declare -f) puis les appelle. Sur la cible, les variables
# SAHELPREDICT_RACINE et SAHELPREDICT_PROJET sont exportées par « distant ». Jamais de set -x : les commandes
# envoyées ne contiennent aucun secret, mais les sorties des outils non plus ne doivent pas être tracées.

hote="${SAHELPREDICT_HOTE:-}"
racine="${SAHELPREDICT_RACINE:-}"
projet="${SAHELPREDICT_PROJET:-sahelpredict}"

erreur() {
    printf '%s\n' "$*" >&2
    exit 1
}

# Ligne horodatée (UTC, nanosecondes) : la sortie du déploiement sert de journal.
journal() {
    printf '[%s] %s\n' "$(date -u +%Y-%m-%dT%H:%M:%S.%NZ)" "$*"
}

verifier_cible() {
    [[ -n "$hote" ]] || erreur "Hôte manquant : --hote HOTE (ou la variable SAHELPREDICT_HOTE), ou --hote local pour une répétition sur cette machine."
    [[ -n "$racine" ]] || erreur "Racine manquante : --racine CHEMIN (ou la variable SAHELPREDICT_RACINE), par exemple /home/<utilisateur>/sahelpredict."
    [[ "$racine" =~ ^/[A-Za-z0-9._/-]+$ ]] || erreur "La racine doit être un chemin absolu fait de lettres, chiffres, « . », « _ », « - » et « / » (valeur refusée : $racine)."
    case "$projet" in
        sahelpredict*) ;;
        *) erreur "SAHELPREDICT_PROJET doit commencer par « sahelpredict » (valeur refusée : $projet)." ;;
    esac
    # Les images sahelpredict-api et sahelpredict-web sont communes à tout l'hôte Docker : un autre projet sur un
    # hôte distant (une répétition sur le serveur de production) en supprimerait les images de retour arrière.
    if [[ "$hote" != local && "$projet" != sahelpredict ]]; then
        erreur "Sur un hôte distant, seul le projet « sahelpredict » est permis (valeur refusée : $projet) ; les répétitions se font avec --hote local."
    fi
}

# Citation POSIX (entre apostrophes) : comprise par tout shell de connexion (bash, dash, sh), contrairement à
# la forme $'...' de printf %q que produisent les scripts sur plusieurs lignes.
citer_posix() {
    local apostrophe="'"
    printf "'%s'" "${1//$apostrophe/$apostrophe\\$apostrophe$apostrophe}"
}

# Seul point d'exécution sur la cible. $1 : script bash (une ou plusieurs lignes).
distant() {
    local commande
    commande="set -euo pipefail; export SAHELPREDICT_RACINE=$(printf '%q' "$racine") SAHELPREDICT_PROJET=$(printf '%q' "$projet"); $1"
    if [[ "$hote" == local ]]; then
        # Environnement réduit, comme une session SSH : aucune variable SAHELPREDICT_* de l'opérateur ne doit
        # l'emporter sur sahelpredict.env (docker compose préfère l'environnement du processus).
        local env_local=(HOME="$HOME" PATH="$PATH" LANG="${LANG:-C.UTF-8}")
        [[ -n "${DOCKER_HOST:-}" ]] && env_local+=(DOCKER_HOST="$DOCKER_HOST")
        [[ -n "${DOCKER_CONTEXT:-}" ]] && env_local+=(DOCKER_CONTEXT="$DOCKER_CONTEXT")
        env -i "${env_local[@]}" bash -c "$commande"
    else
        ssh -o BatchMode=yes -- "$hote" "bash -c $(citer_posix "$commande")"
    fi
}

# Exécute sur la cible la fonction d_* nommée en $1, avec les arguments suivants.
distant_fn() {
    local fonction="$1" arguments=""
    shift
    if (( $# )); then
        arguments="$(printf '%q ' "$@")"
    fi
    # shellcheck disable=SC2046  # liste des fonctions d_* : noms sans espaces
    distant "$(declare -f $(compgen -A function d_)); $fonction $arguments"
}

# Copie d'un fichier local vers la cible.
copier() {
    if [[ "$hote" == local ]]; then
        cp -- "$1" "$2"
    else
        scp -q -o BatchMode=yes -- "$1" "$hote:$2"
    fi
}

# Verrou de la racine (un seul déploiement ou retour à la fois) : mkdir est atomique. Libéré par le piège de
# sortie du script qui l'a pris ; un verrou resté après une coupure se retire à la main (message).
verrou_pris=0
prendre_verrou() {
    distant_fn d_prendre_verrou "$1"
    verrou_pris=1
}
liberer_verrou() {
    if (( verrou_pris )); then
        distant_fn d_liberer_verrou || true
        verrou_pris=0
    fi
}

# Commande de retour à afficher à l'opérateur.
commande_retour() {
    local prefixe=""
    [[ "$projet" != sahelpredict ]] && prefixe="SAHELPREDICT_PROJET=$projet "
    printf '%splateforme/deploiement/revenir.sh --hote %q --racine %q' "$prefixe" "$hote" "$racine"
}

# --- Fonctions exécutées sur la cible -----------------------------------------------------------------------------

d_prendre_verrou() {
    local verrou="$SAHELPREDICT_RACINE/verrou"
    if [[ ! -d "$SAHELPREDICT_RACINE" ]]; then
        echo "Racine $SAHELPREDICT_RACINE absente : lancer d'abord preparer_racine.sh." >&2
        return 1
    fi
    if ! mkdir "$verrou" 2> /dev/null; then
        echo "Un autre déploiement ou retour est en cours ($(cat "$verrou/qui" 2> /dev/null || echo inconnu)). S'il a été interrompu, supprimer le dossier $verrou puis relancer." >&2
        return 1
    fi
    printf '%s, %s, depuis %s\n' "$1" "$(hostname)" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" > "$verrou/qui"
}

d_liberer_verrou() {
    rm -f -- "$SAHELPREDICT_RACINE/verrou/qui"
    rmdir -- "$SAHELPREDICT_RACINE/verrou"
}

# Valeur d'un réglage de sahelpredict.env (dernière occurrence ; vide si absent).
d_reglage() {
    sed -n "s/^$1=//p" "$SAHELPREDICT_RACINE/sahelpredict.env" | tail -n 1
}

# Remplace la ligne NOM=... de sahelpredict.env, ou l'ajoute. Valeurs : commits ou chemins vérifiés.
d_fixer_reglage() {
    local fichier="$SAHELPREDICT_RACINE/sahelpredict.env"
    if grep -q "^$1=" "$fichier"; then
        sed -i "s|^$1=.*|$1=$2|" "$fichier"
    else
        printf '%s=%s\n' "$1" "$2" >> "$fichier"
    fi
}

# Vrai si la version $1 a passé une fois les contrôles de santé (marque posée par deployer.sh ou revenir.sh).
d_version_saine() {
    [[ -n "$1" && -f "$SAHELPREDICT_RACINE/versions/$1/.sain" ]]
}

# Marque une version comme saine (après la réussite de ses contrôles de santé).
d_marquer_saine() {
    touch "$SAHELPREDICT_RACINE/versions/$1/.sain"
}

# compose.sh de la version $1 (dossier versions/<commit>), avec SAHELPREDICT_VERSION=$1.
d_compose() {
    local version="$1"
    shift
    SAHELPREDICT_VERSION="$version" bash "$SAHELPREDICT_RACINE/versions/$version/plateforme/deploiement/compose.sh" "$@"
}

# Identifiant du conteneur en marche du service $1 du projet (lecture seule, filtrée sur le projet).
d_conteneur() {
    docker ps -q --filter "label=com.docker.compose.project=$SAHELPREDICT_PROJET" \
        --filter "label=com.docker.compose.service=$1" --filter status=running
}

# Contrôles de santé de la version $1 en service.
d_sante() {
    local version="$1" port reseau api web caddy conteneur etat image environnement reponse code adresse
    port="$(d_reglage SAHELPREDICT_PORT)"
    reseau="$(d_reglage SAHELPREDICT_RESEAU)"
    api="$(d_conteneur api)"
    web="$(d_conteneur web)"
    caddy="$(d_conteneur caddy)"
    if [[ -z "$api" || -z "$web" || -z "$caddy" ]]; then
        echo "Contrôle de santé : un des conteneurs api, web ou caddy ne tourne pas." >&2
        return 1
    fi
    for conteneur in "$api" "$web"; do
        etat="$(docker inspect -f '{{.State.Health.Status}}' "$conteneur")"
        if [[ "$etat" != healthy ]]; then
            echo "Contrôle de santé : conteneur $conteneur dans l'état « $etat »." >&2
            return 1
        fi
    done
    for conteneur in "api:$api" "web:$web"; do
        image="$(docker inspect -f '{{.Config.Image}}' "${conteneur#*:}")"
        if [[ "$image" != "sahelpredict-${conteneur%%:*}:$version" ]]; then
            echo "Contrôle de santé : ${conteneur%%:*} tourne avec l'image $image au lieu de sahelpredict-${conteneur%%:*}:$version." >&2
            return 1
        fi
    done
    # Tous les contrôles de production de l'API dépendent de cette variable.
    environnement="$(d_compose "$version" exec -T api printenv SAHELPREDICT_ENVIRONNEMENT || true)"
    if [[ "$environnement" != production ]]; then
        echo "Contrôle de santé : SAHELPREDICT_ENVIRONNEMENT vaut « $environnement » dans l'API (production attendue)." >&2
        return 1
    fi
    reponse="$(curl -sS --max-time 15 "http://127.0.0.1:$port/api/v1/sante" || true)"
    if [[ "$reponse" != *'"statut":"ok"'* ]]; then
        echo "Contrôle de santé : /api/v1/sante ne répond pas « ok » (réponse : ${reponse:0:200})." >&2
        return 1
    fi
    code="$(curl -s -o /dev/null -w '%{http_code}' --max-time 15 "http://127.0.0.1:$port/connexion" || true)"
    if [[ "$code" != 200 ]]; then
        echo "Contrôle de santé : /connexion répond $code (200 attendu)." >&2
        return 1
    fi
    adresse="$(docker inspect -f "{{with index .NetworkSettings.Networks \"${SAHELPREDICT_PROJET}_relais\"}}{{.IPAddress}}{{end}}" "$caddy")"
    if [[ "$adresse" != "$reseau.10" ]]; then
        echo "Contrôle de santé : Caddy a l'adresse « $adresse » sur le réseau relais ($reseau.10 attendue)." >&2
        return 1
    fi
    echo "Santé : API en production et « ok », /connexion 200, Caddy en $adresse, version $version (port $port)."
}

# Dernières lignes du journal de l'API (jetons masqués), pour le diagnostic d'un échec.
d_journal_api() {
    local version="$1"
    [[ -n "$version" && -f "$SAHELPREDICT_RACINE/versions/$version/plateforme/deploiement/compose.sh" ]] || return 0
    d_compose "$version" logs --no-color --tail 30 api 2>&1 | sed -E 's/(jeton=)[^ &"]+/\1***/g' || true
}
