# Image du prototype SahelPredict : API (port 8000) ou tableau de bord (port 8501).
# Préalable sur la machine hôte : données préparées et modèles (voir README, section 3).
FROM python:3.12-slim
WORKDIR /app
COPY requirements-prototype.txt .
RUN pip install --no-cache-dir -r requirements-prototype.txt
COPY src/ src/
COPY app/ app/
COPY modeles/ modeles/
COPY data/processed/prix_cereales_mensuels.csv data/processed/marches_retenus.csv data/processed/
EXPOSE 8000 8501
# API par défaut (docker run -p 8000:8000 -e SAHELPREDICT_CLE_API=... sahelpredict) ; tableau de bord :
#   docker run -p 8501:8501 -e SAHELPREDICT_MOT_DE_PASSE=... sahelpredict streamlit run app/interface.py --server.address 0.0.0.0
CMD ["uvicorn", "src.api:app", "--host", "0.0.0.0", "--port", "8000"]
