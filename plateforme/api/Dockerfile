# Image de l'API SahelPredict (plateforme, lot 1). Contexte de construction : racine du dépôt.
#   docker build -f plateforme/api/Dockerfile -t sahelpredict-api .
# Le dépôt garde sa disposition (/app/plateforme/api, /app/src, /app/modeles, /app/data/processed...)
# car les tâches et la configuration la supposent.
FROM python:3.12-slim

# Bibliothèques système de WeasyPrint (les polices sont embarquées dans le dépôt).
RUN apt-get update \
    && apt-get install -y --no-install-recommends libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
# requirements.txt de l'API inclut ../../requirements-prototype.txt : on respecte les chemins relatifs.
COPY requirements-prototype.txt requirements-prototype.txt
COPY plateforme/api/requirements.txt plateforme/api/requirements.txt
RUN pip install --no-cache-dir -r plateforme/api/requirements.txt

COPY src/ src/
COPY modeles/ modeles/
COPY data/processed/ data/processed/
COPY reports/previsions_prospectives/ reports/previsions_prospectives/
COPY plateforme/api/ plateforme/api/
COPY plateforme/taches/ plateforme/taches/
COPY plateforme/donnees/ plateforme/donnees/

# Dossier de travail des préparations (point de montage du volume sahelpredict_travail) : créé avant le chown,
# pour qu'un volume neuf hérite du propriétaire sahel.
RUN mkdir -p plateforme/donnees/travail \
    && useradd --system --create-home --uid 10001 sahel && chown -R sahel /app
USER sahel
WORKDIR /app/plateforme/api
# Git est absent de l'image : le commit des publications calculées vient de cet argument
# (SAHELPREDICT_COMMIT=$(git rev-parse --short HEAD) docker compose ... up -d --build).
ARG SAHELPREDICT_COMMIT=inconnu
ENV SAHELPREDICT_COMMIT=$SAHELPREDICT_COMMIT \
    PYTHONPATH=/app/plateforme/api:/app/plateforme:/app/src \
    PYTHONUNBUFFERED=1

EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=5s --start-period=20s --retries=5 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/v1/sante', timeout=4).status == 200 else 1)"
CMD ["uvicorn", "sahelapi.app:app", "--host", "0.0.0.0", "--port", "8000"]
