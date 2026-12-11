#!/usr/bin/env bash
# Retour à la version précédente (SAHELPREDICT_VERSION_PRECEDENTE), sans reconstruire : ses images et son dossier
# versions/<commit>/ sont gardés par deployer.sh.
#
# Usage : revenir.sh [--hote HOTE|local] [--racine CHEMIN] [--avec-restauration FICHIER]
#   --hote   défaut : $SAHELPREDICT_HOTE (aucune valeur écrite ici) ; « local » pour une répétition.
#   --racine défaut : $SAHELPREDICT_RACINE, par exemple /home/<utilisateur>/sahelpredict.
#   --avec-restauration FICHIER : arrête api et web, restaure FICHIER (restaurer.sh --production, sur la cible)
#            avant le démarrage de l'API de la version précédente. À utiliser quand la version retirée a migré
#            la base : FICHIER est alors la sauvegarde avant-deploiement-<commit retiré>. restaurer.sh demande de
#            taper RESTAURER (entrée standard : avec ssh, utiliser ssh -t ou envoyer la ligne par l'entrée standard).
# Sans --avec-restauration, le retour est refusé (code 1) si la révision Alembic de la base est inconnue des
# migrations de la version précédente (alembic current lancé avec l'ancienne image).
# Après le retour, SAHELPREDICT_VERSION_PRECEDENTE est vidée : un second retour est refusé.
# Restauration : le script et le fichier sont vérifiés avant tout arrêt. Si la restauration échoue, la version
# retirée est redémarrée seulement si la base est encore à la tête de ses migrations ; sinon api et web restent
# arrêtés. Dans les deux cas, le script dit l'état et les commandes à lancer (aucun secret affiché).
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

# La base doit tourner (sinon elle est démarrée par la composition de la version en service, jamais par celle de
# la version visée : une différence de définition recréerait la base pendant un simple contrôle).
d_base_en_marche() {
    if [[ -z "$(d_conteneur db)" ]]; then
        d_compose "$1" up -d --no-build --pull never --wait --wait-timeout 120 db
    fi
}

# Révision de la base lue par l'image de la version $2 (code non nul si la révision lui est inconnue).
d_revision_connue() {
    d_base_en_marche "$1"
    d_compose "$2" run --rm --no-deps --pull never -T api alembic current 2>&1
}

# Script de restauration (version visée, sinon version retirée) ; vérifié AVANT tout arrêt de service.
d_script_restauration() {
    local retiree="$1" version="$2" fichier="$3" script
    for script in "$SAHELPREDICT_RACINE/versions/$version/plateforme/deploiement/restaurer.sh" \
                  "$SAHELPREDICT_RACINE/versions/$retiree/plateforme/deploiement/restaurer.sh"; do
        if [[ -f "$script" ]]; then
            if [[ ! -f "$fichier" ]]; then
                echo "Sauvegarde introuvable sur la cible : $fichier (rien n'a été arrêté)." >&2
                return 1
            fi
            printf '%s\n' "$script"
            return 0
        fi
    done
    echo "restaurer.sh absent des versions $version et $retiree : restauration impossible (rien n'a été arrêté)." >&2
    return 1
}

d_restaurer() {
    local retiree="$1" script="$2" fichier="$3"
    d_compose "$retiree" stop web api
    # Sans redémarrage : revenir.sh démarre ensuite la version précédente (l'image retirée ne doit pas tourner
    # sur le schéma restauré). La confirmation « RESTAURER » est lue sur l'entrée standard (ssh -t en direct).
    bash "$script" --production "$fichier" --sans-redemarrage
}

# Après un échec de restauration : la version retirée ne redémarre que si la base est encore à la tête de ses
# migrations (sinon son image tournerait sur un schéma qui n'est pas le sien).
d_redemarrer_si_sur() {
    local retiree="$1" courant
    d_base_en_marche "$retiree" || return 1
    courant="$(d_compose "$retiree" run --rm --no-deps --pull never -T api alembic current 2> /dev/null)" || return 1
    [[ "$courant" == *"(head)"* ]] || return 1
    d_compose "$retiree" up -d --no-build --pull never --remove-orphans --wait --wait-timeout 180
    d_sante "$retiree"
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

# Phase en cours, pour le piège de sortie : avant (rien n'est changé), restauration, demarrage.
phase=avant
retiree=""
version=""

consignes_restauration() {
    echo "Sauvegardes disponibles sur la cible : ls -l $racine/sauvegardes"
    echo "La sauvegarde d'avant la migration de $retiree porte l'étiquette avant-deploiement-$retiree."
    echo "Pour réessayer avec une autre sauvegarde :"
    echo "  $(commande_retour) --avec-restauration $racine/sauvegardes/FICHIER"
}

sortie_revenir() {
    local code=$?
    if (( code != 0 )); then
        case "$phase" in
            restauration)
                {
                    journal "La restauration de $restauration a échoué : api et web de la version $retiree ont été arrêtés ; sahelpredict.env désigne toujours $retiree ; la base a pu être partiellement restaurée."
                    if distant_fn d_redemarrer_si_sur "$retiree"; then
                        journal "La base est encore à la tête des migrations de $retiree : version $retiree redémarrée et saine (aucun retour effectué)."
                    else
                        journal "La base n'est pas à la tête des migrations de $retiree : api et web restent arrêtés (le site répond 502), pour qu'aucune image ne tourne sur un schéma qui n'est pas le sien."
                    fi
                    consignes_restauration
                } >&2
                ;;
            demarrage)
                {
                    journal "Échec du contrôle de santé après le retour à $version."
                    echo "Dernières lignes du journal du service api en cours :"
                    distant_fn d_journal_api "$version" || true
                } >&2
                ;;
        esac
    fi
    liberer_verrou
    (( code == 0 )) || exit 1
}
trap sortie_revenir EXIT

prendre_verrou "revenir.sh"
retiree="$(distant_fn d_reglage SAHELPREDICT_VERSION)"
version="$(distant_fn d_reglage SAHELPREDICT_VERSION_PRECEDENTE)"
[[ -n "$version" ]] || erreur "Aucune version précédente dans sahelpredict.env (SAHELPREDICT_VERSION_PRECEDENTE vide) : retour impossible."
[[ "$version" =~ ^[0-9a-f]{12}$ ]] || erreur "SAHELPREDICT_VERSION_PRECEDENTE invalide : $version"
journal "Retour de la version $retiree à la version $version (hôte $hote, racine $racine, projet $projet)."
distant_fn d_verifier_version "$version"

if [[ -z "$restauration" ]]; then
    if ! sortie="$(distant_fn d_revision_connue "$retiree" "$version")"; then
        if [[ "$sortie" == *"Can't locate revision"* ]]; then
            erreur "La base est à une révision que la version $version ne connaît pas (migration appliquée par $retiree) : retour refusé. Relancer avec --avec-restauration FICHIER, FICHIER étant la sauvegarde avant-deploiement-$retiree (dossier sauvegardes/ de la racine)."
        fi
        printf '%s\n' "$sortie" >&2
        erreur "Lecture de la révision de la base impossible avec l'image de la version $version : retour refusé."
    fi
    journal "Révision de la base connue de la version $version : ${sortie##*$'\n'}"
else
    script_restauration="$(distant_fn d_script_restauration "$retiree" "$version" "$restauration")"
    journal "Restauration de $restauration avant le démarrage de l'API (api et web de $retiree arrêtés)."
    phase=restauration
    distant_fn d_restaurer "$retiree" "$script_restauration" "$restauration"
fi

phase=demarrage
distant_fn d_basculer "$version"
journal "sahelpredict.env : SAHELPREDICT_VERSION=$version ; lien courante remis."
journal "Démarrage de la version $version sans construction."
distant_fn d_demarrer_sans_construction "$version"
journal "Contrôles de santé."
distant_fn d_sante "$version"
distant_fn d_marquer_saine "$version"
journal "Retour à la version $version réussi."
