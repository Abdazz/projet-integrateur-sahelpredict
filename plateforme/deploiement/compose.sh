#!/usr/bin/env bash
# Enveloppe unique des commandes Docker de la production : projet « sahelpredict » seulement.
set -euo pipefail

racine="${SAHELPREDICT_RACINE:-/home/<utilisateur>/sahelpredict}"
dossier="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

exec docker compose -p "${SAHELPREDICT_PROJET:-sahelpredict}" \
    --env-file "$racine/sahelpredict.env" \
    -f "$dossier/docker-compose.prod.yml" "$@"
