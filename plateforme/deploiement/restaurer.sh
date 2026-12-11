#!/usr/bin/env bash
# Restauration d'une sauvegarde de sauvegarder.sh (sur le serveur ; SAHELPREDICT_RACINE obligatoire).
#
# Usage : restaurer.sh --essai FICHIER
#         restaurer.sh --production FICHIER [--sans-redemarrage]
#
# --essai : crée la base temporaire sahelpredict_restauration dans le conteneur de la base, y restaure FICHIER,
#   compare le nombre de lignes de comptes, publications, previsions, prix et journal_audit avec la base en
#   service, affiche le tableau, supprime la base temporaire (même en cas d'échec) et dit « Restauration
#   d'essai réussie. ». Réussite = restauration sans erreur et cinq tables présentes ; un écart de nombres est
#   normal pour une sauvegarde plus ancienne que l'état courant (il est signalé, il ne fait pas échouer). La base
#   en service n'est ni modifiée ni arrêtée (elle fournit seulement les nombres).
# --production : REMPLACE la base en service. Demande de taper RESTAURER sur l'entrée standard (par ssh, utiliser
#   « ssh -t »), prend d'abord une sauvegarde « avant-restauration », arrête api et web, lance pg_restore
#   --clean --if-exists --single-transaction (tout ou rien : en cas d'erreur la base reste inchangée), redémarre
#   api et web de la version en service et contrôle leur santé. --sans-redemarrage : s'arrête après la
#   restauration (utilisé par revenir.sh, qui démarre ensuite la version précédente).
# Jamais de set -x ; aucune sortie ne contient de secret.
set -euo pipefail

ici="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
# shellcheck source=commun.sh
source "$ici/commun.sh"

mode=""
fichier=""
redemarrage=1
while (( $# )); do
    case "$1" in
        --essai|--production) mode="$1"; fichier="${2:?$1 attend un fichier}"; shift 2 ;;
        --sans-redemarrage) redemarrage=0; shift ;;
        -h|--help) sed -n '2,20p' "$0"; exit 0 ;;
        *) erreur "Option inconnue : $1" ;;
    esac
done
[[ -n "$mode" ]] || erreur "Usage : restaurer.sh --essai FICHIER | --production FICHIER [--sans-redemarrage]"
[[ -n "$racine" ]] || erreur "SAHELPREDICT_RACINE manquante (racine du déploiement, par exemple /home/<utilisateur>/sahelpredict)."
[[ -f "$fichier" && -r "$fichier" ]] || erreur "Sauvegarde introuvable ou illisible : $fichier"
export SAHELPREDICT_RACINE="$racine" SAHELPREDICT_PROJET="$projet"
compose="$ici/compose.sh"
TEMPORAIRE=sahelpredict_restauration
TABLES=(comptes publications previsions prix journal_audit)

# psql dans le conteneur de la base ; entrée standard fermée (compose exec la relaierait au conteneur).
sql() {
    local base="$1"
    shift
    "$compose" exec -T db psql -U sahelpredict -d "$base" -X -q -A -t -v ON_ERROR_STOP=1 "$@" < /dev/null
}

controler_fichier() {
    if ! "$compose" exec -T db pg_restore --list < "$fichier" > /dev/null; then
        erreur "Le fichier $fichier n'est pas une sauvegarde lisible (pg_restore --list a échoué)."
    fi
}

supprimer_temporaire() {
    sql postgres -c "DROP DATABASE IF EXISTS $TEMPORAIRE" > /dev/null 2>&1 || true
}

essai() {
    controler_fichier
    trap supprimer_temporaire EXIT
    journal "Base temporaire $TEMPORAIRE : création (la base en service n'est pas modifiée)."
    sql postgres -c "SET client_min_messages = warning" -c "DROP DATABASE IF EXISTS $TEMPORAIRE" -c "CREATE DATABASE $TEMPORAIRE" > /dev/null
    journal "Restauration de $fichier."
    "$compose" exec -T db pg_restore -U sahelpredict -d "$TEMPORAIRE" --no-owner --exit-on-error < "$fichier"
    local table service restauree ecarts=0
    printf '%-15s %12s %12s\n' "Table" "En service" "Restaurée"
    for table in "${TABLES[@]}"; do
        service="$(sql sahelpredict -c "SELECT count(*) FROM $table")"
        restauree="$(sql "$TEMPORAIRE" -c "SELECT count(*) FROM $table")" \
            || erreur "La table $table est absente de la sauvegarde restaurée."
        if [[ "$service" == "$restauree" ]]; then
            printf '%-15s %12s %12s  identique\n' "$table" "$service" "$restauree"
        else
            printf '%-15s %12s %12s  écart\n' "$table" "$service" "$restauree"
            ecarts=1
        fi
    done
    if (( ecarts )); then
        echo "Des écarts sont normaux si la sauvegarde est plus ancienne que la base en service."
    fi
    sql postgres -c "DROP DATABASE IF EXISTS $TEMPORAIRE" > /dev/null
    trap - EXIT
    echo "Restauration d'essai réussie."
}

production() {
    local reponse version
    controler_fichier
    echo "ATTENTION : la base en service sera REMPLACÉE par le contenu de $fichier."
    echo "Les données saisies depuis cette sauvegarde seront perdues (une sauvegarde « avant-restauration » est prise d'abord)."
    printf 'Taper RESTAURER pour confirmer : '
    reponse=""
    read -r reponse || true
    [[ "$reponse" == RESTAURER ]] || erreur "Restauration annulée (confirmation absente) : rien n'a été modifié."
    journal "Sauvegarde avant restauration."
    "$ici/sauvegarder.sh" --etiquette avant-restauration
    journal "Arrêt de api et web."
    "$compose" stop web api
    journal "Restauration de $fichier (une seule transaction)."
    if ! "$compose" exec -T db pg_restore -U sahelpredict -d sahelpredict --clean --if-exists --single-transaction \
            --no-owner < "$fichier"; then
        {
            journal "pg_restore a échoué : la transaction est annulée, la base est inchangée."
            if (( redemarrage )); then
                journal "Redémarrage de api et web."
                "$compose" up -d --no-build --pull never --wait --wait-timeout 180 api web || true
            else
                journal "api et web restent arrêtés (--sans-redemarrage)."
            fi
        } >&2
        exit 1
    fi
    journal "Base restaurée."
    (( redemarrage )) || return 0
    version="$(d_reglage SAHELPREDICT_VERSION)"
    journal "Redémarrage de api et web (version $version)."
    d_compose "$version" up -d --no-build --pull never --wait --wait-timeout 180 api web
    d_sante "$version"
    echo "Restauration réussie."
}

case "$mode" in
    --essai) essai ;;
    --production) production ;;
esac
