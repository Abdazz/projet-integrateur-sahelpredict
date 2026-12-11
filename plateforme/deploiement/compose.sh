#!/usr/bin/env bash
# Enveloppe unique des commandes Docker de la production : projet « sahelpredict » seulement.
# SAHELPREDICT_RACINE (obligatoire, sans valeur par défaut) : racine du déploiement sur le serveur,
# par exemple /home/<utilisateur>/sahelpredict ; elle contient sahelpredict.env.
set -euo pipefail

racine="${SAHELPREDICT_RACINE:?SAHELPREDICT_RACINE manquante (racine du déploiement, par exemple /home/<utilisateur>/sahelpredict)}"
projet="${SAHELPREDICT_PROJET:-sahelpredict}"
case "$projet" in
    sahelpredict*) ;;
    *) echo "SAHELPREDICT_PROJET doit commencer par « sahelpredict » (valeur refusée : $projet)" >&2; exit 1 ;;
esac
# pwd -P : chemin réel (le lien « courante » est résolu), pour que les montages pointent vers le dossier de version.
dossier="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"

exec docker compose -p "$projet" \
    --env-file "$racine/sahelpredict.env" \
    -f "$dossier/docker-compose.prod.yml" "$@"
