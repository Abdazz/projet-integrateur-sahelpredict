#!/usr/bin/env bash
# Retour à la version précédente (SAHELPREDICT_VERSION_PRECEDENTE), sans reconstruire : ses images et son dossier
# versions/<commit>/ sont gardés par deployer.sh.
#
# Usage : revenir.sh [--hote HOTE|local] [--racine CHEMIN] [--avec-restauration FICHIER]
#   --hote   défaut : $SAHELPREDICT_HOTE (aucune valeur écrite ici) ; « local » pour une répétition.
#   --racine défaut : $SAHELPREDICT_RACINE, par exemple /home/<utilisateur>/sahelpredict.
#   --avec-restauration FICHIER : arrête api et web, restaure FICHIER (restaurer.sh --production, sur la cible)
#            avant le démarrage de l'API de la version précédente. À utiliser quand la version retirée a migré
#            la base : FICHIER est alors la sauvegarde avant-deploiement-<commit retiré>.
# Sans --avec-restauration, le retour est refusé (code 1) si la révision Alembic de la base est inconnue des
# migrations de la version précédente (alembic current lancé avec l'ancienne image).
# Après le retour, SAHELPREDICT_VERSION_PRECEDENTE est vidée : un second retour est refusé.
set -euo pipefail

ici="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
# shellcheck source=commun.sh
source "$ici/commun.sh"

restauration=""
while (( $# )); do
    case "$1" in
        --hote) hote="${2:?--hote attend une valeur}"; shift 2 ;;
        --racine) racine="${2:?--racine attend une valeur}"; shift 2 ;;
        --avec-restauration) restauration="${2:?--avec-restauration attend un fichier}"; shift 2 ;;
        -h|--help) sed -n '2,15p' "$0"; exit 0 ;;
        *) erreur "Option inconnue : $1" ;;
    esac
done
verifier_cible

# --- Fonctions exécutées sur la cible -----------------------------------------------------------------------------

# La version $1 doit être extraite et ses deux images présentes (aucune construction, aucun téléchargement).
d_verifier_version() {
    local version="$1" image
    if [[ ! -f "$SAHELPREDICT_RACINE/versions/$version/.complet" ]]; then
        echo "Dossier versions/$version absent ou incomplet : retour impossible sans redéploiement." >&2
        return 1
    fi
    for image in sahelpredict-api sahelpredict-web; do
        if ! docker image inspect "$image:$version" > /dev/null 2>&1; then
            echo "Image $image:$version absente : retour impossible sans redéploiement (deployer.sh $version)." >&2
            return 1
        fi
    done
}

# Révision de la base lue par l'image de la version $1 (code non nul si la révision lui est inconnue).
d_revision_connue() {
    d_compose "$1" up -d --no-build --pull never --wait --wait-timeout 120 db
    d_compose "$1" run --rm --no-deps --pull never -T api alembic current 2>&1
}

d_restaurer() {
    local retiree="$1" version="$2" fichier="$3" script=""
    for script in "$SAHELPREDICT_RACINE/versions/$version/plateforme/deploiement/restaurer.sh" \
                  "$SAHELPREDICT_RACINE/versions/$retiree/plateforme/deploiement/restaurer.sh"; do
        [[ -f "$script" ]] && break
        script=""
    done
    if [[ -z "$script" ]]; then
        echo "restaurer.sh absent des versions $version et $retiree : restauration impossible." >&2
        return 1
    fi
    if [[ ! -f "$fichier" ]]; then
        echo "Sauvegarde introuvable sur la cible : $fichier" >&2
        return 1
    fi
    d_compose "$retiree" stop web api
    bash "$script" --production "$fichier"
}

d_basculer() {
    local version="$1"
    d_fixer_reglage SAHELPREDICT_VERSION "$version"
    d_fixer_reglage SAHELPREDICT_VERSION_PRECEDENTE ""
    ln -sfn "versions/$version" "$SAHELPREDICT_RACINE/courante"
}

d_demarrer_sans_construction() {
    d_compose "$1" up -d --no-build --pull never --remove-orphans --wait --wait-timeout 180
}

# --- Déroulement --------------------------------------------------------------------------------------------------

retiree="$(distant_fn d_reglage SAHELPREDICT_VERSION)"
version="$(distant_fn d_reglage SAHELPREDICT_VERSION_PRECEDENTE)"
[[ -n "$version" ]] || erreur "Aucune version précédente dans sahelpredict.env (SAHELPREDICT_VERSION_PRECEDENTE vide) : retour impossible."
[[ "$version" =~ ^[0-9a-f]{12}$ ]] || erreur "SAHELPREDICT_VERSION_PRECEDENTE invalide : $version"
journal "Retour de la version $retiree à la version $version (hôte $hote, racine $racine, projet $projet)."
distant_fn d_verifier_version "$version"

if [[ -z "$restauration" ]]; then
    if ! sortie="$(distant_fn d_revision_connue "$version")"; then
        if [[ "$sortie" == *"Can't locate revision"* ]]; then
            erreur "La base est à une révision que la version $version ne connaît pas (migration appliquée par $retiree) : retour refusé. Relancer avec --avec-restauration FICHIER, FICHIER étant la sauvegarde avant-deploiement-$retiree (dossier sauvegardes/ de la racine)."
        fi
        printf '%s\n' "$sortie" >&2
        erreur "Lecture de la révision de la base impossible avec l'image de la version $version : retour refusé."
    fi
    journal "Révision de la base connue de la version $version : ${sortie##*$'\n'}"
else
    journal "Restauration de $restauration avant le démarrage de l'API."
    distant_fn d_restaurer "$retiree" "$version" "$restauration"
fi

distant_fn d_basculer "$version"
journal "sahelpredict.env : SAHELPREDICT_VERSION=$version ; lien courante remis."

echec() {
    local code=$?
    if (( code != 0 )); then
        journal "Échec du contrôle de santé après le retour à $version." >&2
        distant_fn d_journal_api "$version" >&2 || true
        exit 1
    fi
}
trap echec EXIT

journal "Démarrage de la version $version sans construction."
distant_fn d_demarrer_sans_construction "$version"
journal "Contrôles de santé."
distant_fn d_sante "$version"
journal "Retour à la version $version réussi."
