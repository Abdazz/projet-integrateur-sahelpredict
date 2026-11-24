"""Télécharge les fichiers du PAM (HDX) dans data/raw et affiche leur empreinte SHA-256.

Usage : python src/telecharger_donnees.py
Les fichiers de data/raw ne doivent jamais être modifiés à la main.
"""
import datetime
import hashlib
import pathlib
import urllib.request

BASE = "https://data.humdata.org/dataset/bfd82e1f-0296-48a8-ac28-c11e028be5ed/resource"
FICHIERS = {
    "wfp_food_prices_bfa.csv": f"{BASE}/0eca67d6-e297-4f5e-9132-7dc42891b749/download/wfp_food_prices_bfa.csv",
    "wfp_markets_bfa.csv": f"{BASE}/1a7c613a-acf6-4c8d-a8ce-af5fdec82d13/download/wfp_markets_bfa.csv",
}
DOSSIER = pathlib.Path(__file__).resolve().parents[1] / "data" / "raw"


def main():
    DOSSIER.mkdir(parents=True, exist_ok=True)
    for nom, url in FICHIERS.items():
        cible = DOSSIER / nom
        with urllib.request.urlopen(url, timeout=120) as r:
            contenu = r.read()
        cible.write_bytes(contenu)
        print(f"{nom} : {len(contenu)} octets, sha256 {hashlib.sha256(contenu).hexdigest()}, "
              f"téléchargé le {datetime.date.today().isoformat()}")


if __name__ == "__main__":
    main()
