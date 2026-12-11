#!/usr/bin/env bash
# Sauvegarde de la base (pg_dump au format personnalisé) dans $SAHELPREDICT_RACINE/sauvegardes/.
#
# Usage : sauvegarder.sh [--etiquette NOM]      (sur le serveur, ou par planifie.sh sauvegarde)
#   SAHELPREDICT_RACINE : racine du déploiement (obligatoire, par exemple /home/<utilisateur>/sahelpredict).
#   Usage prévu : la sauvegarde avant-deploiement-<commit> prise par deployer.sh (pas de sauvegarde nocturne
#   pour l'instant : décision du 11/12/2026).
#   --etiquette NOM : insérée dans le nom du fichier (lettres, chiffres, « . », « _ », « - »), par exemple
#                     avant-deploiement-<commit> ; deployer.sh retrouve ainsi la sauvegarde d'avant migration.
#
# Fichier : sahelpredict-<AAAAMMJJ-HHMMSS>[-NOM].dump (heure du serveur), droits 600 dans un dossier 700. Le
# dump est écrit sous le nom .dump.partiel, relu par pg_restore --list (dans le conteneur, par l'entrée
# standard), puis renommé : un fichier .dump est donc toujours lisible. Un fichier existant n'est JAMAIS
# remplacé (deux sauvegardes dans la même seconde : la seconde est refusée, code 1).
# Après une sauvegarde réussie seulement : suppression des sahelpredict-*.dump de plus de 14 jours et des
# sahelpredict-*.dump.partiel de plus d'une heure (restes d'un arrêt brutal ; un partiel plus récent peut
# appartenir à une sauvegarde en cours). Aucun autre fichier du dossier n'est touché. Une sauvegarde en échec
# ne supprime rien : les anciennes restent. Code 1 si le dump ou son contrôle échoue.
# Aucune copie hors du serveur (décision de l'équipe) ; jamais de set -x (aucune sortie ne contient de secret).
set -euo pipefail

ici="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
racine="${SAHELPREDICT_RACINE:?SAHELPREDICT_RACINE manquante (racine du déploiement, par exemple /home/<utilisateur>/sahelpredict)}"
etiquette=""
while (( $# )); do
    case "$1" in
        --etiquette) etiquette="${2:?--etiquette attend une valeur}"; shift 2 ;;
        -h|--help) sed -n '2,17p' "$0"; exit 0 ;;
        *) echo "Option inconnue : $1" >&2; exit 1 ;;
    esac
done
if [[ -n "$etiquette" && ! "$etiquette" =~ ^[A-Za-z0-9._-]+$ ]]; then
    echo "Étiquette refusée (lettres, chiffres, « . », « _ » et « - » seulement) : $etiquette" >&2
    exit 1
fi

umask 077
dossier="$racine/sauvegardes"
mkdir -p -- "$dossier"
chmod 700 -- "$dossier"
nom="sahelpredict-$(date +%Y%m%d-%H%M%S)${etiquette:+-$etiquette}.dump"
final="$dossier/$nom"
partiel="$final.partiel"
if [[ -e "$final" || -e "$partiel" ]]; then
    echo "$nom existe déjà : une sauvegarde n'en remplace jamais une autre. Réessayer dans une seconde." >&2
    exit 1
fi

# Le partiel de cette exécution est supprimé en cas d'échec ou d'interruption (jamais celui d'une autre).
reussi=0
nettoyer() {
    (( reussi )) || rm -f -- "$partiel"
}
trap nettoyer EXIT

# Entrée standard fermée : docker compose exec la relaierait au conteneur.
set -o noclobber
if ! "$ici/compose.sh" exec -T db pg_dump -U sahelpredict -d sahelpredict -Fc < /dev/null > "$partiel"; then
    echo "Échec de pg_dump : aucune sauvegarde créée, les anciennes sont conservées." >&2
    exit 1
fi
set +o noclobber
if [[ ! -s "$partiel" ]] || ! "$ici/compose.sh" exec -T db pg_restore --list < "$partiel" > /dev/null; then
    echo "Le contrôle de la sauvegarde (pg_restore --list) a échoué : fichier supprimé, les anciennes sont conservées." >&2
    exit 1
fi
mv -n -- "$partiel" "$final"
if [[ -e "$partiel" || ! -s "$final" ]]; then
    echo "Renommage de $nom impossible : fichier existant non remplacé." >&2
    exit 1
fi
reussi=1
echo "Sauvegarde : $final ($(wc -c < "$final") octets, contrôlée par pg_restore --list)."

# Rotation (après le succès seulement).
supprimes="$(find "$dossier" -maxdepth 1 -type f -name 'sahelpredict-*.dump' -mtime +14 -print -delete | wc -l)"
find "$dossier" -maxdepth 1 -type f -name 'sahelpredict-*.dump.partiel' -mmin +60 -delete
echo "Rotation : $supprimes sauvegarde(s) de plus de 14 jours supprimée(s)."
