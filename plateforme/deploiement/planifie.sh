#!/usr/bin/env bash
# Tâche planifiée (appelée par cron, voir installer_planification.sh) : exécute une tâche, horodate sa sortie dans
# $SAHELPREDICT_RACINE/journaux/<tâche>.log (2 000 dernières lignes gardées) et se termine avec le code de la tâche.
#
# Usage : planifie.sh notifications | sauvegarde | purge
#   notifications : compose.sh exec -T api python -m taches.envoyer_notifications   (journaux/notifications.log)
#   sauvegarde    : sauvegarder.sh                                                  (journaux/sauvegarde.log)
#   purge         : compose.sh exec -T api python -m taches.purger                  (journaux/purge.log)
# Si la commande se termine par un code N non nul, la ligne horodatée « ERREUR (code N) » est ajoutée après sa
# sortie et planifie.sh se termine avec N. Rien n'est écrit sur la sortie standard (cron n'envoie pas de courriel).
# SAHELPREDICT_RACINE : obligatoire (la ligne de crontab la fixe). Les sorties des tâches ne contiennent ni
# secret ni lien d'accès : ne jamais rediriger ici `taches.comptes inviter|lien`.
set -uo pipefail

ici="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
racine="${SAHELPREDICT_RACINE:?SAHELPREDICT_RACINE manquante (racine du déploiement, par exemple /home/<utilisateur>/sahelpredict)}"
# cron lance les commandes avec un PATH minimal.
export PATH="/usr/local/bin:/usr/bin:/bin:${PATH:-}"

tache="${1:-}"
case "$tache" in
    notifications) commande=("$ici/compose.sh" exec -T api python -m taches.envoyer_notifications) ;;
    sauvegarde) commande=("$ici/sauvegarder.sh") ;;
    purge) commande=("$ici/compose.sh" exec -T api python -m taches.purger) ;;
    *) echo "Usage : planifie.sh notifications|sauvegarde|purge" >&2; exit 64 ;;
esac

umask 077
mkdir -p -- "$racine/journaux" || exit 1
log="$racine/journaux/$tache.log"
sortie="$(mktemp "$racine/journaux/.$tache.XXXXXX")" || exit 1
trap 'rm -f -- "$sortie" "$log.tmp"' EXIT

"${commande[@]}" < /dev/null > "$sortie" 2>&1
code=$?

horodatage() { date +%Y-%m-%dT%H:%M:%S%z; }
{
    if [[ -s "$sortie" ]]; then
        while IFS= read -r ligne || [[ -n "$ligne" ]]; do
            printf '[%s] %s\n' "$(horodatage)" "$ligne"
        done < "$sortie"
    else
        printf '[%s] (aucune sortie)\n' "$(horodatage)"
    fi
    if (( code != 0 )); then
        printf '[%s] ERREUR (code %d)\n' "$(horodatage)" "$code"
    fi
} >> "$log"
if tail -n 2000 -- "$log" > "$log.tmp"; then
    mv -f -- "$log.tmp" "$log"
fi
exit "$code"
