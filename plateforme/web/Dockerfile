# Image du site SahelPredict (plateforme, lot 1). Contexte de construction : racine du dépôt.
#   docker build -f plateforme/web/Dockerfile -t sahelpredict-web .
# Le dépôt garde sa disposition (/app/plateforme/web, /app/plateforme/donnees) car le script
# scripts/copier-contour.mjs lit le contour dans ../../donnees.
FROM node:24-alpine AS dependances
WORKDIR /app/plateforme/web
COPY plateforme/web/package.json plateforme/web/package-lock.json plateforme/web/.npmrc ./
RUN npm ci

FROM node:24-alpine AS construction
WORKDIR /app/plateforme/web
COPY --from=dependances /app/plateforme/web/node_modules ./node_modules
COPY plateforme/donnees/burkina.geojson /app/plateforme/donnees/burkina.geojson
COPY plateforme/web/ ./
# Les réécritures (/api/* vers l'API) sont figées à la construction : adresse interne du réseau Docker.
ENV NEXT_TELEMETRY_DISABLED=1 \
    SAHELPREDICT_API_INTERNE=http://api:8000
# « prebuild » copie le contour et le worker de MapLibre dans public/carte/, puis « next build » (standalone).
RUN npm run build

FROM node:24-alpine AS execution
WORKDIR /app
ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    HOSTNAME=0.0.0.0 \
    PORT=3000
RUN addgroup -S -g 10001 sahel && adduser -S -u 10001 -G sahel sahel
# Le mode standalone ne copie ni les ressources statiques ni public/ : on les ajoute.
COPY --from=construction --chown=sahel:sahel /app/plateforme/web/.next/standalone ./
COPY --from=construction --chown=sahel:sahel /app/plateforme/web/.next/static ./.next/static
COPY --from=construction --chown=sahel:sahel /app/plateforme/web/public ./public
USER sahel
EXPOSE 3000
HEALTHCHECK --interval=15s --timeout=5s --start-period=15s --retries=5 \
    CMD node -e "fetch('http://127.0.0.1:3000/connexion').then(r=>process.exit(r.status===200?0:1)).catch(()=>process.exit(1))"
CMD ["node", "server.js"]
