#!/usr/bin/env bash
# Prépare la racine du déploiement sur la cible (une seule fois) :
#   secrets/ et sauvegardes/ (700), versions/, deploiement/, journaux/ ;
#   sahelpredict.env copié de sahelpredict.env.exemple s'il est absent (SAHELPREDICT_SECRETS pointé sur la racine) ;
#   secrets/base.env (600) généré SUR LA CIBLE : mot de passe de 64 caractères hexadécimaux, jamais affiché,
#   jamais passé en argument. Un base.env existant n'est jamais remplacé (refus, code 1).
#
# Usage : preparer_racine.sh [--hote HOTE|local] [--racine CHEMIN]
#   --hote   défaut : $SAHELPREDICT_HOTE (aucune valeur écrite ici) ; « local » pour une répétition.
#   --racine défaut : $SAHELPREDICT_RACINE, par exemple /home/<utilisateur>/sahelpredict.
set -euo pipefail

ici="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
# shellcheck source=commun.sh
source "$ici/commun.sh"

while (( $# )); do
    case "$1" in
        --hote) hote="${2:?--hote attend une valeur}"; shift 2 ;;
        --racine) racine="${2:?--racine attend une valeur}"; shift 2 ;;
        -h|--help) sed -n '2,11p' "$0"; exit 0 ;;
        *) erreur "Option inconnue : $1" ;;
    esac
done
verifier_cible

# --- Fonctions exécutées sur la cible -----------------------------------------------------------------------------

d_refuser_si_prepare() {
    if [[ -e "$SAHELPREDICT_RACINE/secrets/base.env" ]]; then
        echo "secrets/base.env existe déjà : il n'est jamais remplacé (la base en service en dépend). Rien n'a été modifié." >&2
        return 1
    fi
}

d_creer_dossiers() {
    mkdir -p "$SAHELPREDICT_RACINE"/{versions,deploiement,journaux,secrets,sauvegardes}
    chmod 700 "$SAHELPREDICT_RACINE/secrets" "$SAHELPREDICT_RACINE/sauvegardes"
    if [[ -e "$SAHELPREDICT_RACINE/sahelpredict.env" ]]; then
        echo "sahelpredict.env présent : conservé."
    else
        echo "absent"
    fi
}

# Réglages copiés de l'exemple : dossier des secrets sur la racine, droits 644 (aucun secret dans ce fichier).
d_adapter_reglages() {
    chmod 644 "$SAHELPREDICT_RACINE/sahelpredict.env"
    d_fixer_reglage SAHELPREDICT_SECRETS "$SAHELPREDICT_RACINE/secrets"
}

d_generer_base_env() {
    local fichier="$SAHELPREDICT_RACINE/secrets/base.env" mdp
    mdp="$(python3 -c 'import secrets; print(secrets.token_hex(32))')"
    [[ "$mdp" =~ ^[0-9a-f]{64}$ ]] || { echo "Génération du mot de passe impossible (python3)." >&2; return 1; }
    # printf est une commande interne : le mot de passe n'apparaît dans aucun argument de processus.
    # noclobber : la création échoue si le fichier est apparu entre-temps (jamais d'écrasement).
    (
        umask 077
        set -o noclobber
        printf 'POSTGRES_PASSWORD=%s\nSAHELPREDICT_DATABASE_URL=postgresql+psycopg://sahelpredict:%s@db:5432/sahelpredict\n' \
            "$mdp" "$mdp" > "$fichier"
    )
    chmod 600 "$fichier"
    echo "secrets/base.env créé (droits 600) ; le mot de passe n'est pas affiché."
}

# --- Déroulement --------------------------------------------------------------------------------------------------

journal "Préparation de la racine $racine (hôte $hote, projet $projet)."
distant_fn d_refuser_si_prepare
etat_reglages="$(distant_fn d_creer_dossiers)"
if [[ "$etat_reglages" == absent ]]; then
    copier "$ici/sahelpredict.env.exemple" "$racine/sahelpredict.env"
    distant_fn d_adapter_reglages
    journal "sahelpredict.env copié de l'exemple : renseigner SAHELPREDICT_RESEAU (et vérifier le port) avant le premier déploiement."
else
    journal "$etat_reglages"
fi
distant_fn d_generer_base_env
journal "Racine prête : secrets/ et sauvegardes/ en 700, secrets/base.env en 600."
