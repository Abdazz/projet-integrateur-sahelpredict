#!/usr/bin/env bash
# Installe (ou retire) le bloc de tâches planifiées de SahelPredict dans le crontab de l'utilisateur courant.
#
# Usage : installer_planification.sh [--racine CHEMIN] [--retirer]
#   --racine défaut : $SAHELPREDICT_RACINE (par exemple /home/<utilisateur>/sahelpredict).
#   --retirer : supprime le seul bloc balisé.
#
# Le bloc est délimité par « # >>> sahelpredict » et « # <<< sahelpredict » : remplacé à sa place s'il existe, ajouté
# à la fin sinon ; les autres lignes du crontab sont conservées à l'octet près (installations répétées :
# résultat identique). Heures du serveur : notifications chaque heure à la minute 17, sauvegarde chaque nuit à
# 02:30, purge le 1er du mois à 03:40. Chaque ligne appelle <racine>/courante/plateforme/deploiement/planifie.sh
# (le lien « courante » suit la version déployée). Un crontab illisible ou un bloc incohérent (balise sans sa
# paire) arrête le script sans rien écrire. Aucun fichier de /etc, aucun sudo.
set -euo pipefail

debut="# >>> sahelpredict"
fin="# <<< sahelpredict"
racine="${SAHELPREDICT_RACINE:-}"
retirer=0
while (( $# )); do
    case "$1" in
        --racine) racine="${2:?--racine attend une valeur}"; shift 2 ;;
        --retirer) retirer=1; shift ;;
        -h|--help) sed -n '2,13p' "$0"; exit 0 ;;
        *) echo "Option inconnue : $1" >&2; exit 1 ;;
    esac
done
if (( ! retirer )); then
    [[ -n "$racine" ]] || { echo "Racine manquante : --racine CHEMIN ou SAHELPREDICT_RACINE (par exemple /home/<utilisateur>/sahelpredict)." >&2; exit 1; }
    [[ "$racine" =~ ^/[A-Za-z0-9._/-]+$ ]] || { echo "La racine doit être un chemin absolu fait de lettres, chiffres, « . », « _ », « - » et « / » (valeur refusée : $racine)." >&2; exit 1; }
fi

travail="$(mktemp -d)"
trap 'rm -rf -- "$travail"' EXIT

# Crontab actuel : « no crontab » (aucune table) vaut vide ; toute autre erreur arrête tout.
if LC_ALL=C crontab -l > "$travail/avant" 2> "$travail/erreur"; then
    :
elif grep -q '^no crontab' "$travail/erreur"; then
    : > "$travail/avant"
else
    echo "Lecture du crontab impossible (rien n'a été modifié) : $(cat "$travail/erreur")" >&2
    exit 1
fi

ouvrantes="$(grep -cxF -- "$debut" "$travail/avant" || true)"
fermantes="$(grep -cxF -- "$fin" "$travail/avant" || true)"
if (( ouvrantes != fermantes || ouvrantes > 1 )); then
    echo "Le crontab contient un bloc sahelpredict incohérent ($ouvrantes balise(s) ouvrante(s), $fermantes fermante(s)) : à corriger à la main (crontab -e), rien n'a été modifié." >&2
    exit 1
fi
if (( ouvrantes == 1 )) && [[ "$(grep -nxF -- "$debut" "$travail/avant" | cut -d: -f1)" -gt "$(grep -nxF -- "$fin" "$travail/avant" | cut -d: -f1)" ]]; then
    echo "Les balises du bloc sahelpredict sont dans le mauvais ordre : à corriger à la main (crontab -e), rien n'a été modifié." >&2
    exit 1
fi

if (( retirer )); then
    : > "$travail/bloc"
else
    appel="SAHELPREDICT_RACINE=$racine $racine/courante/plateforme/deploiement/planifie.sh"
    {
        echo "$debut"
        echo "# Bloc géré par installer_planification.sh (heures du serveur) : remplacé à la prochaine installation."
        echo "17 * * * * $appel notifications"
        echo "30 2 * * * $appel sauvegarde"
        echo "40 3 1 * * $appel purge"
        echo "$fin"
    } > "$travail/bloc"
fi

awk -v debut="$debut" -v fin="$fin" -v bloc="$travail/bloc" -v retirer="$retirer" '
    function ecrire_bloc(   l) {
        while ((getline l < bloc) > 0) print l
        close(bloc)
        fait = 1
    }
    $0 == debut { dedans = 1; if (!fait && !retirer) ecrire_bloc(); next }
    dedans && $0 == fin { dedans = 0; next }
    !dedans { print }
    END { if (!fait && !retirer) ecrire_bloc() }
' "$travail/avant" > "$travail/apres"

crontab - < "$travail/apres"
if (( retirer )); then
    echo "Bloc sahelpredict retiré du crontab."
else
    echo "Bloc sahelpredict installé dans le crontab (heures du serveur) :"
    cat "$travail/bloc"
fi
