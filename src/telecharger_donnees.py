"""Télécharge les fichiers sources (HDX) dans data/raw et affiche leur empreinte SHA-256 :
prix du PAM (jalons J1 à J5), pluie CHIRPS par province et limites administratives (jalon J6).

Usage : python src/telecharger_donnees.py
Les fichiers de data/raw ne doivent jamais être modifiés à la main.
"""
import datetime
import hashlib
import pathlib
import urllib.request
import zipfile

BASE = "https://data.humdata.org/dataset/bfd82e1f-0296-48a8-ac28-c11e028be5ed/resource"
FICHIERS = {
    "wfp_food_prices_bfa.csv": f"{BASE}/0eca67d6-e297-4f5e-9132-7dc42891b749/download/wfp_food_prices_bfa.csv",
    "wfp_markets_bfa.csv": f"{BASE}/1a7c613a-acf6-4c8d-a8ce-af5fdec82d13/download/wfp_markets_bfa.csv",
    # Jalon J6 : pluie par décade et par province (CHIRPS, Climate Hazards Center et PAM, CC BY)
    "pluie/bfa-rainfall-subnat-full.csv": "https://data.humdata.org/dataset/9bef48d0-a29f-4ce8-9b9d-e6ddaa5a7ad1/resource/"
                                          "3550ab16-5acf-460a-9853-f58e5b8ab12b/download/bfa-rainfall-subnat-full.csv",
    # Limites des provinces (OCHA, COD-AB), pour rattacher chaque marché à sa province
    "limites/bfa_admin_boundaries.geojson.zip": "https://data.humdata.org/dataset/2940ed80-4b69-4b98-abaf-af79088852c5/resource/"
                                                "612520fc-1223-4dc2-bf60-a1e9a0e8c42c/download/bfa_admin_boundaries.geojson.zip",
}
DOSSIER = pathlib.Path(__file__).resolve().parents[1] / "data" / "raw"


def main():
    DOSSIER.mkdir(parents=True, exist_ok=True)
    for nom, url in FICHIERS.items():
        cible = DOSSIER / nom
        with urllib.request.urlopen(url, timeout=120) as r:
            contenu = r.read()
        cible.parent.mkdir(parents=True, exist_ok=True)
        cible.write_bytes(contenu)
        if nom.endswith(".zip"):
            with zipfile.ZipFile(cible) as z:
                z.extract("bfa_admin2.geojson", cible.parent)
        print(f"{nom} : {len(contenu)} octets, sha256 {hashlib.sha256(contenu).hexdigest()}, "
              f"téléchargé le {datetime.date.today().isoformat()}")


if __name__ == "__main__":
    main()
